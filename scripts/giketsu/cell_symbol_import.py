"""罫線のある文字PDFの「議員が列・議案が行」の賛否表を、セルで読んで giketsu-v0-draft にする（汎用）。

対象の型（愛知・三重の調査で最も多かった型）：見出しの行に「議案番号／案件／結果」と議員の列、その下の行に縦書きの氏名、
以降は議案ごとの行（番号・件名・結果・議員ごとの記号）。松阪市・安城市・瀬戸市・東海市などが同じ型。
教訓（docs/giketsu-extraction-lessons.md）：罫線があればセルで読む／議員の列を先に決めて列で読む／空欄は空のまま残す／
取り込んだらすぐ点検をかける。推定で埋めない（D-25）。

使い方（リポジトリ直下）:
  set "PYTHONUTF8=1" && python -I scripts\\giketsu\\cell_symbol_import.py <設定JSON>

設定JSON:
  area_code, council, pref_dir(例 "24"), manifest(manifest.tsv のパス), pdf_dir, out(出力JSON),
  legend: {"×": "反対" | null, ...}  ← 凡例が「反対」と言っていない記号は null（std を付けない。原文の記号は保持）
  legend_note: 凡例の原文
  report: 点検の結果を書き出すファイル（_ai-out の下）
  fetched_at
標準出力: 取り込みの点検（docs/giketsu-extraction-lessons.md §1）。PDFごとの失敗は止めず、一覧にして出す。
"""
import html
import json
import os
import re
import sys

import pdfplumber

SYM = {'○': '賛成', '〇': '賛成', '◯': '賛成', '欠': '欠席', '除': '除斥', '退': '退席', '棄': '棄権'}
DASH = {'-', '－', '―', 'ー', '—', '−', '／', '/', '‐'}
RES_HEAD = ('全会一致', '賛成多数', '賛成少数', '可否同数')
NUM_TAIL = re.compile(r'[0-9０-９]+号$')


def era_year(label):
    m = re.search(r'(令和|平成)(元|\d+)年', label)
    if not m:
        return None
    n = 1 if m.group(2) == '元' else int(m.group(2))
    return (2018 if m.group(1) == '令和' else 1988) + n


def month_of(label):
    m = re.search(r'(\d+)月', label)
    if m:
        return int(m.group(1))
    m = re.search(r'第(\d+)回', label)                # 月が無い会期名（令和2年第1回定例会）は回の番号で並べる
    return int(m.group(1)) if m else 0


def cell(c):
    return '' if c is None else re.sub(r'\s+', '', c.replace('\n', ''))


def cell_text(c):
    return '' if c is None else c.replace('\n', '').strip()


def norm_result(raw):
    """結果欄の語の途中の空白（「可 決」）を詰める。先頭の区分（全会一致 等）とのあいだの空白は残す。"""
    toks = re.sub(r'\s+', ' ', (raw or '').replace('\n', ' ')).strip().split(' ')
    if toks and toks[0] in RES_HEAD:
        return (toks[0] + ' ' + ''.join(toks[1:])).strip()
    return ''.join(toks)


def sym_cell(o, legend):
    if o == '':
        return {'orig': None, 'std': None}
    o2 = '×' if o == '☓' else o          # 字形の違い（☓）は × と同じ記号として扱う。原文の記号は orig に残す
    if o2 in SYM:
        return {'orig': o, 'std': SYM[o2]}
    if o2 in legend:
        return {'orig': o, 'std': legend[o2]}
    if o2 in DASH:
        return {'orig': o, 'std': 'DASH'}
    for k, v in legend.items():                      # 文の形の記号：「議長に*」＝その語で始まる、「@chars:議長表決」＝その字をすべて含む
        if k.endswith('*') and len(k) > 2 and o2.startswith(k[:-1]):
            return {'orig': o, 'std': v}
        if k.startswith('@chars:') and len(o2) > 3 and all(c in o2 for c in k[7:]):
            return {'orig': o, 'std': v}
    return {'orig': o, 'std': None}


def parse_note(text):
    """表の下の注記から議長の氏名を取る（「議長 沖 和哉 は採決に加わりません」）。"""
    m = re.search(r'議長\s*([^。\n]{1,14}?)\s*は[、,]?採決に加わ', text or '')
    return re.sub(r'\s+', '', m.group(1)) if m else None


RES_WORDS = ['可決', '否決', '同意', '承認', '認定', '採択', '不採択', '選任', '許可', '賛成', '推薦', '継続審査', '一部採択']
RES_OK = re.compile(r'^((全会一致|賛成多数|賛成少数|可否同数) \S+|議案撤回|)$')


def repair_result(res):
    """結果欄に件名の文字がはみ出して混ざったとき（「全て会一致可決」）、結果の語を取り出し、残りの字を返す。
    戻り値: (結果, はみ出した字)。補正できなければ (res, '')。"""
    if RES_OK.match(res):
        return res, ''
    for head in RES_HEAD:
        for w in RES_WORDS:
            cand = head + w
            j, rest = 0, []
            for ch in res:
                if j < len(cand) and ch == cand[j]:
                    j += 1
                else:
                    rest.append(ch)
            if j == len(cand) and len(rest) <= 8:
                return head + ' ' + w, ''.join(rest)
    return res, ''


def expand_cells(raw):
    """記号のマスを読む。2つの崩れを直す（直した行は fixes に書き、印字の人数との照合で確かめる）。
    ① 「○ ○」＋次のマスが空（None）：結合セルに2人ぶんが入っている → 2人に分ける
    ② 同じ記号の繰り返し（「××」）：文字が二重に印字されている → 1つにする"""
    cells, fixes = [], []
    i = 0
    raw = list(raw)
    while i < len(raw):
        x = raw[i]
        toks = (x or '').split()
        if len(toks) > 1 and all(len(t) == 1 for t in toks) and all(raw[i + k] is None for k in range(1, len(toks)) if i + k < len(raw)) and i + len(toks) <= len(raw):
            cells.extend(toks)
            fixes.append(f'結合セルの記号{len(toks)}つを分けた')
            i += len(toks)
            continue
        o = cell(x)
        if len(o) > 1 and len(set(o)) == 1:
            cells.append(o[0])
            fixes.append(f'二重の記号「{o}」を1つにした')
        else:
            cells.append(o)
        i += 1
    return cells, fixes


def number_from_text(lines, title):
    """番号の欄が空の行（ページをまたぐ結合セル）の番号を、同じページの文字から、件名が一致する行の先頭の番号で補う。"""
    key = re.sub(r'\s+', '', title)[:12]
    if len(key) < 6:
        return ''
    hits = []
    for l in lines:
        m = re.match(r'^((?:議案|請願|発議|報告|陳情|認定|諮問|承認|同意)第[0-9０-９]+号)\s+(.*)$', l.strip())
        if m and re.sub(r'\s+', '', m.group(2)).startswith(key):
            hits.append(m.group(1))
    return hits[0] if len(hits) == 1 else ''


def parse_pdf(path, cfg):
    """戻り値: (members, items, chair, problems)。members が None なら表を読めなかった。"""
    legend = cfg['legend']
    members, items, problems = [], [], []
    by_name = {}
    chair = None
    notes = []             # 表の下の脚注（「※1の議員は…」）
    prev_names = None      # 直前のページの列の氏名（見出し行の無い続きのページ用）
    with pdfplumber.open(path) as pdf:
        for pi, page in enumerate(pdf.pages):
            tables = page.extract_tables()
            if not tables:
                problems.append(f'p{pi + 1}: 表なし')
                continue
            ptext = page.extract_text() or ''
            plines = ptext.split('\n')
            chair = chair or parse_note(ptext)
            for l in plines:
                if re.match(r'^※[0-9０-９]', l.strip()) and len(l.strip()) > 4 and l.strip() not in notes:
                    notes.append(l.strip())
            for t in tables:
                hi = next((i for i, r in enumerate(t) if r and cell(r[0]) in cfg.get('head_markers', ['議案番号'])), None)
                lead = cfg.get('lead', 3)
                if hi is None:
                    if prev_names is None:
                        problems.append(f'p{pi + 1}: 見出し行なし')
                        continue
                    names, start = prev_names, 0          # 続きのページ：前のページの列をそのまま使う
                else:
                    head = t[hi]
                    if len(head) == lead:                  # 結果だけの表（議員の列なし）
                        names, start = [], hi + 1
                        prev_names = names
                    else:
                        nr = t[hi + 1] if hi + 1 < len(t) else None
                        if nr is None or any(cell(x) for x in nr[:3]):
                            problems.append(f'p{pi + 1}: 氏名の行が資料に無い')
                            return None, [], chair, problems, notes
                        names = []
                        for i, x in enumerate(nr[lead:]):
                            hv = head[lead + i] or ''
                            n = cell(x) or (cell(hv) if '\n' in hv else '')
                            n = re.sub('[\U000e0100-\U000e01ef︀-️]', '', n)   # 異体字選択子は取り除いて名簿を合わせる（辻など）
                            names.append(n or None)
                        grp, g = [], None
                        for x in head[lead:]:
                            if cell(x):
                                g = cell(x)
                            grp.append(g)
                        marks = [None] * len(names)
                        for i, n in enumerate(names):
                            if n:
                                mk = re.search(r'※[0-9０-９]*', n)
                                if mk:
                                    marks[i] = mk.group(0)
                                    names[i] = n = re.sub(r'※[0-9０-９]*', '', n)
                        for i, n in enumerate(names):
                            if n and n not in by_name:
                                m = {'seat': len(members) + 1, 'name': n, 'group': grp[i], 'vacant': False}
                                if marks[i]:
                                    m['mark'] = marks[i]
                                members.append(m)
                                by_name[n] = m['seat']
                        start = hi + 2
                        prev_names = names
                for r in t[start:]:
                    if not r or all(cell(x) == '' for x in r):
                        continue
                    if len(r) != lead + len(names):
                        problems.append(f'p{pi + 1}: 列の数 {len(r)} != {lead + len(names)} ({cell(r[0])[:12]})')
                        continue
                    no, title, res = cell(r[0]), cell_text(r[1]), norm_result(r[cfg.get('result_col', 2)])
                    res, spill = repair_result(res)
                    if spill:
                        title += spill
                    cells, fixes = expand_cells(r[lead:])
                    has_sym = any(cells)
                    if no.startswith('議長') and not title:
                        continue                          # 表の中の注記の行（議長の氏名）
                    if no in ('議案番号', '請願番号', '発議番号', '議案等番号') or title in ('件名', '件 名'):
                        continue                          # 表の途中に見出しの行がもう一度入っている
                    if not no and not has_sym and names:
                        if items and (title or res):      # 件名が次の行に続く
                            items[-1]['title'] += title
                            if res and not items[-1]['result_orig']:
                                items[-1]['result_orig'] = res
                        continue
                    if no and not title and not NUM_TAIL.search(no):
                        no, title = '', no               # 番号の無い議案（件名が最初の欄に入っている）
                    if not no and title:
                        no = number_from_text(plines, title)   # 番号の欄が空（ページをまたぐ結合セル）なら、同じ行の文字から補う
                    votes = {}
                    for i, o in enumerate(cells):
                        if names[i] is None:
                            if o:
                                problems.append(f'p{pi + 1}: 氏名の無い列に記号 ({no})')
                            continue
                        votes[str(by_name[names[i]])] = sym_cell(o, legend)
                    it = {'no': no, 'title': title, 'result_orig': res or None, 'page': pi + 1}
                    if 'date_col' in cfg:                 # 議決月日（例 12/20）。年は会期名から補う（finish で ISO に）
                        it['date_orig'] = cell(r[cfg['date_col']]) or None
                    if 'yes_col' in cfg:                  # 資料に印字された賛成・反対の人数（検算用）
                        it['printed'] = {'賛成': cell(r[cfg['yes_col']]), '反対': cell(r[cfg['no_col']])}
                    if spill:
                        it['check'] = f'結果欄に件名の文字「{spill}」がはみ出していたため、件名の末尾に戻した（資料の文字の位置が重なっていた）'
                    if fixes:
                        it['check'] = (it['check'] + '／' if it.get('check') else '') + '・'.join(fixes)
                    multi = [o for o in cells if len(o) > 1]
                    if multi:
                        it['check'] = (it['check'] + '／' if it.get('check') else '') + f'1マスに複数の記号が入っている（{"・".join(multi)}）。統一語は付けず資料のまま'
                    if names:
                        it['votes'] = votes
                    items.append(it)
    return (members if members else None), items, chair, problems, notes


RESULT_HEADS = ('議決結果', '審議結果', '結果', '賛成', '反対', '計', '議決日')
SKIP_HEADS = ('議案のポイント', '議案の内容', '議案の概要', '議案の内容等')


def parse_note3(text):
    """「髙島 淳議員は議長職のため、採決には加わりません」（瀬戸市）。"""
    m = re.search(r'([^\s。、（）]{1,6}\s*[^\s。、（）]{1,6})議員は議長職のため', text or '')
    return re.sub(r'\s+', '', m.group(1)) if m else None


def parse_note4(text):
    """「※議長（須藤智子議員）は、採決に加わらない」（岩倉市）。"""
    m = re.search(r'議長[（(]\s*([^）)]{1,10}?)\s*議員[）)]は[、,]?採決に加わ', text or '')
    return re.sub(r'\s+', '', m.group(1)) if m else None


def parse_note5(text):
    """「※梅村 均議員は議長なので採決に加わらない」（岩倉市の古い資料）。"""
    m = re.search(r'([^\s。、（）※]{1,6}\s*[^\s。、（）※]{1,6})議員は議長なので', text or '')
    return re.sub(r'\s+', '', m.group(1)) if m else None


def parse_note6(text):
    """「議長は採決に加わらないため、「－」と表示しています。（会派 氏名）」（桑名市）。"""
    m = re.search(r'議長は採決に加わらないため[、,]?[「『]?[－-][」』]?と表示しています。[（(]\s*(?:[^\s）)]+\s+)?([^\s）)]+)\s*[）)]', text or '')
    return re.sub('[\U000e0100-\U000e01ef\ufe00-\ufe0f]', '', m.group(1)) if m else None


def parse_note7(text):
    """「なお、岡本公秀議長は採決に加わっていません」（亀山市）。氏名＋議長。"""
    m = re.search(r'なお[、,]\s*([^\s。、（）]{2,8})議長は採決に加わ', text or '')
    return re.sub(r'\s+', '', m.group(1)) if m else None


def parse_note2(text):
    """「渡辺 一弘議長は採決に加わらない」（氏名が議長の前にある書き方）。"""
    m = re.search(r'([^\s。、]{1,6}\s*[^\s。、]{1,6})\s*議長は[、,]?採決に加わ', text or '')
    return re.sub(r'\s+', '', m.group(1)) if m else None


def parse_pdf_flex(path, cfg):
    """見出しの形が松阪市型と違う表（件名の右に議員の列が並び、右端に結果・議決日・賛否の人数が付く）。
    見出しの行の位置から、番号・件名・議員の列・結果の列を自分で決める。"""
    legend = cfg['legend']
    markers = cfg.get('head_markers', ['議案番号'])
    members, items, problems, notes = [], [], [], []
    by_name = {}
    chair = None
    prev = None
    with pdfplumber.open(path) as pdf:
        for pi, page in enumerate(pdf.pages):
            tables = page.extract_tables()
            if not tables:
                problems.append(f'p{pi + 1}: 表なし')
                continue
            ptext = page.extract_text() or ''
            plines = ptext.split('\n')
            chair = chair or parse_note7(ptext) or parse_note6(ptext) or parse_note4(ptext) or parse_note(ptext) or parse_note2(ptext) or parse_note3(ptext) or parse_note5(ptext) or parse_note6(ptext)
            for t in tables:
                if cfg.get('layouts') and (not t or len(t[0]) < 4):
                    continue                              # 氏名の1字ずつの断片の表など、賛否の表でないもの
                if cfg.get('layouts'):                   # 見出しの行を「縦書きの氏名が並ぶ行」で決める（伊賀市）
                    if cfg.get('hi_head'):                    # 氏名が横書きの1行の見出しの表（志摩市）：先頭の語で見出しの行を決める
                        hi = next((i for i, r in enumerate(t) if r and cell(r[0]) in cfg['hi_head']), None)
                    else:
                        hi = next((i for i, r in enumerate(t) if r and sum(1 for x in r[3:] if chr(10) in (x or '')) >= max(6, 0.6 * len(r[3:]))), None)
                else:
                    hi = next((i for i, r in enumerate(t) if r and any(cell(x) in markers for x in r)), None)
                if hi is None:
                    if prev is None:
                        problems.append(f'p{pi + 1}: 見出し行なし')
                        continue
                    lay, start = prev, 0
                else:
                    head = t[hi]
                    mc = next((i for i, x in enumerate(head) if cell(x) in markers), 0)
                    tc = next((i for i, x in enumerate(head) if re.search('件名|議案名', cell(x))), mc + 1)
                    j = tc + 1
                    while j < len(head) and cell(head[j]) in SKIP_HEADS:
                        j += 1
                    k = next((i for i in range(j, len(head)) if cell(head[i]) in RESULT_HEADS), len(head))
                    fixed = 'member_start' in cfg or bool(cfg.get('layouts'))   # 議員の列が結果・議決日の列より右にある型（鳥羽市・名張市・伊賀市）
                    lres, ldate = cfg.get('result_col'), cfg.get('date_col')
                    if cfg.get('layouts'):
                        L = next((x for x in cfg['layouts'] if (cell(head[0]) in x.get('col0', []) or any(cell(head[0]).startswith(pf) for pf in x.get('col0_prefix', []))) and all(len(head) > int(i) and cell(head[int(i)]) in vs for i, vs in x.get('when', {}).items())), None)
                        if L is None:
                            problems.append(f'p{pi + 1}: 見出しの形が設定に無い（先頭 {cell(head[0])!r}）')
                            continue
                        mc, tc, j, k = L['no_col'], L['title_col'], L['member_start'], len(head)
                        lres, ldate = L.get('result_col'), L.get('date_col')
                        tail_re = cfg.get('tail_regex')
                        th = t[hi + L['tail_row']] if 'tail_row' in L else head   # 右端の見出し（結果・月日）が氏名の行と別の行にある表（江南市の一部の会期）
                        kt = next((i for i in range(j, len(th)) if tail_re and re.search(tail_re, cell(th[i]))), None)
                        if kt is not None:                 # 右端に「賛成：反対」「議案結果」の列がある会期（伊賀市）
                            k = kt
                        tally = next((i for i in range(k, len(th)) if '賛成' in cell(th[i]) and '反対' in cell(th[i])), None)
                        rtail = next((i for i in range(k, len(th)) if re.search('結果|議決(?![月年])', cell(th[i])) and not ('賛成' in cell(th[i]))), None)
                        if L.get('tally_col') is not None:
                            tally = L['tally_col']
                        ytail = next((i for i in range(k, len(th)) if '賛成' in cell(th[i]) and '反対' not in cell(th[i])), None) if cfg.get('yes_tail') else None
                        ntail = next((i for i in range(k, len(th)) if '反対' in cell(th[i]) and '賛成' not in cell(th[i])), None) if cfg.get('yes_tail') else None
                        dtail = next((i for i in range(k, len(th)) if re.search('月日', cell(th[i]))), None)   # 右端の「議決月日」の列（江南市）
                    elif fixed:
                        j, k = cfg['member_start'], len(head)
                    two = cfg.get('name_rows', 1) == 2
                    nrow = t[hi + 1] if two and hi + 1 < len(t) else None
                    counts_tail = bool(nrow) and k < len(nrow) and cell(nrow[k]) == '賛成'
                    names = []
                    Lx = L if cfg.get('layouts') else {}
                    name_offs = Lx.get('names_rows', [0, 1] if nrow else [0])
                    for i in range(j, k):
                        n = ''.join(cell(t[hi + o][i]) if 0 <= hi + o < len(t) and i < len(t[hi + o]) else '' for o in name_offs)
                        n = re.sub('[\U000e0100-\U000e01ef︀-️]', '', n)
                        names.append(n or None)
                    grp, g = [], None
                    gr = Lx.get('group_row')
                    if gr is not None and 0 <= hi + gr < len(t):
                        for i in range(j, k):
                            x = t[hi + gr][i] if i < len(t[hi + gr]) else None
                            if cell(x):
                                g = cell(x)
                            grp.append(g)
                    elif cfg.get('groups_above') and hi > 0:
                        for i in range(j, k):
                            x = t[hi - 1][i] if i < len(t[hi - 1]) else None
                            if cell(x):
                                g = cell(x)
                            grp.append(g)
                    else:
                        grp = [None] * len(names)
                    if sum(1 for n in names if n and '(cid:' in n) >= max(3, len(names) // 3):
                        problems.append(f'p{pi + 1}: 氏名の文字が読めない（フォントの文字化け）')
                        return None, [], chair, problems, notes
                    for i, n in enumerate(names):
                        if n and n not in by_name:
                            m = {'seat': len(members) + 1, 'name': n, 'group': grp[i], 'vacant': False}
                            members.append(m)
                            by_name[n] = m['seat']
                    date_col = k + 1 if (not counts_tail and k + 1 < len(head) and cell(head[k + 1]) == '議決日') else None
                    lay = {'mc': mc, 'tc': tc, 'j': j, 'k': k, 'names': names, 'counts': counts_tail, 'date_col': date_col, 'fixed': fixed, 'res': lres, 'datec': ldate, 'tally': locals().get('tally'), 'rtail': locals().get('rtail'), 'dtail': locals().get('dtail') if cfg.get('layouts') else None, 'ytail': locals().get('ytail') if cfg.get('layouts') else None, 'ntail': locals().get('ntail') if cfg.get('layouts') else None}
                    start = hi + Lx.get('data_start', 2 if two else 1)
                    lay['no_cols'] = Lx.get('no_cols')
                    lay['yes_no'] = (Lx.get('yes_col'), Lx.get('neg_col'))      # 賛成・反対の人数が別々の列に印字されている表（東海市）
                    lay['no_last'] = Lx.get('no_last')          # 番号が欄の最後の行（前の行は区分）。件名の欄は無い（瀬戸市）
                    lay['split0'] = Lx.get('split0')            # 番号と件名が同じ欄に入っている表（知立市）：先頭の行が番号
                    prev = lay
                section = None
                merged_prev = {}
                for r in t[start:]:
                    if not r or all(cell(x) == '' for x in r):
                        continue
                    if sum(1 for x in r if cell(x)) <= 1 and cell(r[0]) and lay['mc'] != 0 or (sum(1 for x in r if cell(x)) == 1 and cell(r[0]) and lay['mc'] == 0):
                        if cell(r[0]) in cfg.get('skip_sections', []):
                            continue
                        section = cell(r[0])
                        continue
                    if len(r) < lay['k']:
                        problems.append(f'p{pi + 1}: 列の数 {len(r)} < {lay["k"]}')
                        continue
                    if lay['mc'] > 0 and cell(r[0]):
                        section = cell(r[0])
                    no = ''.join(cell(r[c]) for c in (lay.get('no_cols') or [lay['mc']])).translate(str.maketrans('０１２３４５６７８９', '0123456789'))
                    title = cell_text(r[lay['tc']])
                    if no in cfg.get('skip_numbers', []):
                        continue                              # 見出しの行が表の途中に入った（議席番号の行）
                    if lay.get('no_last'):
                        parts = [x.strip() for x in (r[lay['mc']] or '').split(chr(10)) if x.strip()]
                        if parts:
                            no = cell(parts[-1]).translate(str.maketrans('０１２３４５６７８９', '0123456789'))
                            if len(parts) > 1:
                                section = ''.join(parts[:-1])
                        title = ''
                    if lay.get('split0'):
                        parts = (r[lay['mc']] or '').split(chr(10))
                        no = cell(parts[0]).translate(str.maketrans('０１２３４５６７８９', '0123456789'))
                        title = ''.join(x.strip() for x in parts[1:])
                    raw_m = list(r[lay['j']:lay['k']])
                    if cfg.get('shift_fix') and not no and not title and items and sum(1 for x in raw_m if x is not None) == 1 and len(raw_m) == len(lay['names']):
                        ci = next(i for i, x in enumerate(raw_m) if x is not None)   # 罫線のずれで、1人ぶんの記号だけが次の行に落ちた（知立市）
                        nm = lay['names'][ci]
                        pv = items[-1]
                        if nm and cell(raw_m[ci]) and pv.get('votes', {}).get(str(by_name[nm]), {}).get('orig') == '' or (nm and cell(raw_m[ci]) and pv.get('votes', {}).get(str(by_name[nm]), {}).get('orig') is None):
                            pv['votes'][str(by_name[nm])] = sym_cell(cell(raw_m[ci]), legend)
                            pv['check'] = (pv['check'] + '／' if pv.get('check') else '') + '表の罫線のずれで次の行に落ちていた記号を、同じ列の議員に戻した'
                            continue
                    if cfg.get('merge_down'):                  # 結合セルで、上の行の長い注記（議長のため採決不参加）が下の行では空になる表（知立市）
                        for ci, x in enumerate(raw_m):
                            if x is None and merged_prev.get(ci):
                                raw_m[ci] = merged_prev[ci]
                            elif x is not None:
                                merged_prev[ci] = x if any(cell(x).startswith(w) for w in cfg['merge_down']) else None
                    cells, fixes = expand_cells(raw_m)
                    if cfg.get('ditto') and items and 'votes' in items[-1]:     # 「〃」（同上）：直前の行の同じ列の記号と同じ（東海市）
                        for ci, o in enumerate(cells):
                            if o == cfg['ditto'] and lay['names'][ci] is not None:
                                pv = items[-1]['votes'].get(str(by_name[lay['names'][ci]]))
                                if pv and pv['orig']:
                                    cells[ci] = pv['orig']
                                    fixes.append(f'「{cfg["ditto"]}」（同上）を直前の行の記号「{pv["orig"]}」として読んだ')
                    if len(cells) != len(lay['names']):
                        problems.append(f'p{pi + 1}: 議員の列の数が違う ({no})')
                        continue
                    if not no and not any(cells):
                        if items and title:
                            items[-1]['title'] += title
                        continue
                    if sum(1 for o in cells if len(o) >= 3 and not o.startswith('議長')) >= max(3, len(cells) // 2):
                        continue                          # 表の途中に議員の氏名の行がもう一度入っている（名張市）
                    votes = {}
                    for i, o in enumerate(cells):
                        if lay['names'][i] is None:
                            if o:
                                problems.append(f'p{pi + 1}: 氏名の無い列に記号 ({no})')
                            continue
                        votes[str(by_name[lay['names'][i]])] = sym_cell(o, legend)
                    it = {'no': no, 'title': title, 'result_orig': None, 'page': pi + 1, 'votes': votes}
                    if section:
                        it['section'] = section
                    if lay['fixed']:
                        if lay.get('rtail') is not None:
                            it['result_orig'] = norm_result(r[lay['rtail']]) or None
                        if lay.get('tally') is not None:
                            tl = cell(r[lay['tally']]).translate(str.maketrans('０１２３４５６７８９：', '0123456789:')).split(':')
                            if len(tl) == 2 and all(x.isdigit() for x in tl):
                                it['printed'] = {'賛成': tl[0], '反対': tl[1]}
                        if lay['res'] is not None:
                            it['result_orig'] = norm_result(r[lay['res']]) or None
                        if lay['datec'] is not None:
                            it['date_orig'] = cell(r[lay['datec']]) or None
                        if lay.get('yes_no') and lay['yes_no'][0] is not None:
                            yv = cell(r[lay['yes_no'][0]]).translate(str.maketrans('０１２３４５６７８９', '0123456789'))
                            nv = cell(r[lay['yes_no'][1]]).translate(str.maketrans('０１２３４５６７８９', '0123456789'))
                            if yv.isdigit() and nv.isdigit():
                                it['printed'] = {'賛成': yv, '反対': nv}
                        if lay.get('ytail') is not None:
                            yv = cell(r[lay['ytail']]).translate(str.maketrans('０１２３４５６７８９', '0123456789'))
                            nv = cell(r[lay['ntail']]).translate(str.maketrans('０１２３４５６７８９', '0123456789')) if lay.get('ntail') is not None else ''
                            if yv.isdigit():
                                it['printed'] = {'賛成': yv, '反対': nv if nv.isdigit() else ''}
                        if lay.get('dtail') is not None and lay['datec'] is None:
                            it['date_orig'] = cell(r[lay['dtail']]) or None
                    elif lay['counts']:
                        it['printed'] = {'賛成': cell(r[lay['k']]), '反対': cell(r[lay['k'] + 1])}
                    elif lay['k'] < len(r):
                        it['result_orig'] = norm_result(r[lay['k']]) or None
                        if lay['date_col'] and lay['date_col'] < len(r):
                            it['date_orig'] = cell(r[lay['date_col']]) or None
                    if cfg.get('ditto_result') and items:
                        for fld in ('result_orig', 'date_orig'):
                            if it.get(fld) == '〃' and items[-1].get(fld):
                                it[fld] = items[-1][fld]
                    if fixes:
                        it['check'] = '・'.join(fixes)
                    items.append(it)
    return (members if members else None), items, chair, problems, notes


FW = str.maketrans('０１２３４５６７８９', '0123456789')
TK_KIND = '(?:議員提出議案|発議案|意見書案|承認案|同意案|認定案|議案|報告|諮問|請願|陳情)?'
TK_NO = re.compile('^' + TK_KIND + r'第[0-9]+号$')
TK_LINE = re.compile('^(' + TK_KIND + r'第\s*[０-９0-9]+\s*号)\s+(.+)$')
TK_SYM = set('○〇◯×✕☓欠退除棄―ー‐－-')
TK_WORD = {'除斥', '欠席', '退席', '棄権'}


def tk_key(text):
    return re.sub(r'\s+', '', text or '').translate(FW)


_TK_KNOWN = {}


def tk_known_names(cfg):
    """表の罫線から読めた氏名の集合（文字の位置から読んだ氏名の点検に使う）。"""
    key = cfg['pdf_dir']
    if key in _TK_KNOWN:
        return _TK_KNOWN[key]
    known = set()
    for fn in sorted(os.listdir(cfg['pdf_dir'])):
        if not fn.lower().endswith('.pdf'):
            continue
        try:
            with pdfplumber.open(os.path.join(cfg['pdf_dir'], fn)) as pdf:
                for page in pdf.pages:
                    for t in page.extract_tables():
                        for r in t:
                            if r and cell(r[0]).startswith('議員名'):
                                known.update(cell(x) for x in r[1:] if cell(x))
        except Exception:
            pass
    _TK_KNOWN[key] = known
    return known


def parse_pdf_tokoname(path, cfg):
    """常滑市型：議決結果の表（番号・件名・付託委員会・審議結果）と、議員別の賛否の表（議員が列）が別々の表。
    結果の行は文字の位置で読み（番号の行の高さに最も近い件名・結果の文字を集める）、賛否の行は文字の行で読み、議案番号で突き合わせる。
    議員の氏名は賛否の表の見出し（縦書き）から取る。氏名の数と記号の数が合わない行は取り込まない。"""
    legend = cfg['legend']
    members, items, problems, notes = [], [], [], []
    chair = None
    bounds = None
    vote_rows = {}
    names = None
    groups = None
    last = {'res': None}
    with pdfplumber.open(path) as pdf:
        for pi, page in enumerate(pdf.pages):
            text = page.extract_text() or ''
            chair = chair or parse_note(text) or parse_note2(text)
            words = page.extract_words(x_tolerance=2)
            for t in page.extract_tables():
                for ri, r in enumerate(t):
                    if r and cell(r[0]).startswith('議員名') and names is None:
                        names = [cell(x) for x in r[1:]]
                        gi = next((j for j in range(ri - 1, max(ri - 4, -1), -1) if cell(t[j][0]).startswith('会派名')), None)
                        groups = []
                        g = None
                        for i in range(1, len(r)):
                            x = cell(t[gi][i]) if gi is not None and i < len(t[gi]) else ''
                            g = x or g
                            groups.append(g)
            wn = next((w for w in words if w['text'].startswith('議員名')), None)
            wa = next((w for w in words if w['text'].startswith('議案名')), None)
            if names is None and wn and wa:
                y0, y1 = wn['top'] - 10, wa['bottom'] + 2
                sym = [w for w in words if len(w['text']) == 1 and w['text'] in TK_SYM and w['top'] > y1]
                if sym:
                    t0 = min(w['top'] for w in sym)
                    row = sorted([w for w in sym if abs(w['top'] - t0) < 3], key=lambda w: w['x0'])
                    chs = [c for c in page.chars if y0 <= c['top'] <= y1 and c['x0'] > wn['x1'] + 5 and c['text'].strip()]
                    nm = []
                    for w in row:
                        cx = (w['x0'] + w['x1']) / 2
                        cs = sorted([c for c in chs if abs((c['x0'] + c['x1']) / 2 - cx) <= 9], key=lambda c: c['top'])
                        nm.append(''.join(c['text'] for c in cs))
                    known = tk_known_names(cfg)
                    if nm and all(n in known for n in nm):                  # 表で読めた他の会期の氏名と一字も違わないときだけ採用する
                        names, groups = nm, None
                        notes.append('氏名は表の罫線ではなく、見出しの縦書きの文字を記号の列の位置で拾って読んだ（他の会期の氏名と一致）')
                    else:
                        problems.append('氏名を文字の位置から読んだが、他の会期の氏名と一致しない：' + '・'.join(nm)[:60])
            hdr = {w['text']: w for w in words if w['text'] in ('議案番号等', '審議結果')}
            hcm = next((w for w in words if w['text'].startswith('付託') and w['top'] < 200), None)   # 「付託委員」「会」と分かれる会期がある
            if hcm and '審議結果' in hdr and '議案番号等' in hdr:
                bounds = (hdr['議案番号等']['x1'] + 2, hcm['x0'] - 8, hdr['審議結果']['x0'] - 8)
            for ln in text.split(chr(10)):
                m = TK_LINE.match(ln)
                if not m:
                    continue
                toks = m.group(2).split()
                if len(toks) >= 5 and all((len(x) == 1 and x in TK_SYM) or x in TK_WORD for x in toks):
                    vote_rows[tk_key(m.group(1))] = toks
            if bounds:
                hdr_top = hdr['議案番号等']['top'] + 5 if '議案番号等' in hdr else 0
                num_ws = [w for w in words if w['x0'] < bounds[0] and w['top'] > hdr_top]
                num_ws.sort(key=lambda w: (round(w['top']), w['x0']))
                anchors = []
                cur = []
                for w in num_ws:
                    if cur and abs(w['top'] - cur[0]['top']) > 3:
                        anchors.append(cur)
                        cur = []
                    cur.append(w)
                if cur:
                    anchors.append(cur)
                rows = []
                keys = [tk_key(''.join(w['text'] for w in sorted(a, key=lambda w: w['x0']))) for a in anchors]
                i = 0
                while i < len(anchors):
                    a, k = anchors[i], keys[i]
                    if not TK_NO.match(k) and i + 1 < len(anchors) and TK_NO.match(k + keys[i + 1]) and abs(anchors[i + 1][0]['top'] - a[0]['top']) < 16:
                        k, a, i = k + keys[i + 1], a + anchors[i + 1], i + 1      # 番号が2行に折れている
                    if TK_NO.match(k):
                        rows.append({'no': k, 'top': sum(w['top'] for w in a) / len(a), 'title': [], 'res': []})
                    i += 1
                if rows:
                    ys = sorted({round(e['top']) for e in page.edges if e['orientation'] == 'h' and e['x1'] - e['x0'] > 300})   # 表の横罫線＝行の境
                    def band(y):
                        return sum(1 for v in ys if v <= y)
                    by_band = {}
                    if len(ys) >= 3:
                        for r in rows:
                            by_band.setdefault(band(r['top'] + 4), []).append(r)
                    for w in words:
                        if w['top'] < max(hdr_top, rows[0]['top'] - 20) or w['x0'] < bounds[0]:
                            continue
                        if (len(w['text']) == 1 and w['text'] in TK_SYM) or w['text'] in TK_WORD:
                            continue                       # 賛否の表の記号は、結果の表の文字ではない
                        if by_band:                       # 罫線があれば、同じ罫線の枠の中の番号の行に入れる
                            cand = by_band.get(band(w['top'] + 4))
                            if not cand or len(cand) != 1:
                                continue
                            near = cand[0]
                        else:
                            near = min(rows, key=lambda r: abs(r['top'] - w['top']))
                            if abs(near['top'] - w['top']) > 16:
                                continue
                        if w['x0'] < bounds[1]:
                            near['title'].append(w)
                        elif w['x0'] >= bounds[2] or re.search('[0-9０-９]|月|日|撤回', w['text']):
                            near['res'].append(w)
                    rows = [r for r in rows if r['title']]             # 件名の無い行＝賛否の表の行（結果の表の行ではない）
                    for r in rows:
                        title = ''.join(w['text'] for w in sorted(r['title'], key=lambda w: (round(w['top'] / 4), w['x0'])))
                        res = ' '.join(w['text'] for w in sorted(r['res'], key=lambda w: (round(w['top'] / 4), w['x0'])))
                        if '撤回' in res:
                            res = res.replace(' ', '')
                        if res == '〃':
                            res = last['res'] or ''
                        elif res:
                            last['res'] = res
                        items.append({'no': r['no'], 'title': title, 'result_orig': res or None, 'page': pi + 1})
    if not names:
        problems.append('議員名の見出しの表が読めない')
        return None, [], chair, problems, notes
    keep = [i for i, n in enumerate(names) if n]
    for i in keep:
        members.append({'seat': len(members) + 1, 'name': names[i], 'group': groups[i] if groups else None, 'vacant': False})
    by_item = {it['no']: it for it in items}
    chair_idx = next((i for i, m in enumerate(members) if chair and m['name'] == chair), None)
    for k, toks in vote_rows.items():
        blank_chair = False
        if len(toks) == len(members) - 1 and chair_idx is not None:    # 議長の欄が空欄の会期：文字の行では空欄が消えるので、注記の議長の列に空欄を戻す
            toks = toks[:chair_idx] + [''] + toks[chair_idx:]
            blank_chair = True
        if len(toks) != len(members):
            problems.append(f'{k}: 記号の数{len(toks)}と氏名の数{len(members)}が違う')
            continue
        votes = {str(m['seat']): sym_cell(toks[i], legend) for i, m in enumerate(members)}
        if k in by_item:
            by_item[k]['votes'] = votes
            if blank_chair:
                by_item[k]['check'] = '議長の欄が空欄（注記：議長は採決に加わらない）'
        else:
            items.append({'no': k, 'title': '', 'result_orig': None, 'page': 0, 'votes': votes})
            problems.append(f'{k}: 賛否の行はあるが結果の表に行が無い')
    for it in items:
        if not it['title']:
            problems.append(f'{it["no"]}: 件名が読めない')
            it['check'] = '件名・結果が読めない（結果の表の行がページの境で折れている）'
    return members, items, chair, problems, notes


OW_NO = re.compile(r'^(?:議員提出議案|発議|意見書案|承認|同意|認定|議案|報告|諮問|請願|陳情|決議案|議員派遣)?第[0-9]+号$')
OW_KIND = {'◎': '全会一致', '○': '賛成多数', '〇': '賛成多数', '△': '可否同数', '×': ''}


def parse_pdf_owase(path, cfg):
    """尾鷲市型：1ページ目以降の「議案 採決結果」（全議案の結果。◎全会一致 ○賛成多数 △可否同数 ×否決）と、
    続く「全会一致以外の結果について賛否を掲載」の表（賛否が分かれた議案だけの議員別賛否。氏名は縦書き）を、議案番号で突き合わせる。"""
    legend = dict(cfg['legend'])
    members, items, problems, notes = [], [], [], []
    names = None
    by_no = {}
    chair = None
    with pdfplumber.open(path) as pdf:
        for pi, page in enumerate(pdf.pages):
            text = page.extract_text() or ''
            if re.search(r'[―ー]”?\s*議長', text):
                legend['―'] = '議長'
                legend['ー'] = '議長'
            for t in page.extract_tables():
                if not t or len(t[0]) < 2:
                    continue
                c0 = cell(t[0][0])
                if len(t[0]) == 5 and (c0 == '採決結果' or any(OW_NO.match(tk_key(r[2])) for r in t[:3] if len(r) > 2)):               # 結果の表（次のページの続きは見出しが無い）
                    for r in (t[1:] if c0 == '採決結果' else t):
                        no = tk_key(r[2])
                        if not OW_NO.match(no):
                            continue
                        word = cell(r[1])
                        kind = OW_KIND.get(cell(r[0]), None)
                        res = (kind + ' ' + word).strip() if kind else word
                        it = {'no': no, 'title': cell_text(r[3]), 'result_orig': res or None, 'page': pi + 1}
                        items.append(it)
                        by_no[no] = it
                elif c0.startswith('議員名'):                           # 賛否の表の見出し（氏名は縦書き）
                    nm = [cell(x) for x in t[0][1:]]
                    if names is None:
                        names = nm
                        for n in nm:
                            members.append({'seat': len(members) + 1, 'name': n, 'group': None, 'vacant': False})
                    elif nm != names:
                        problems.append(f'p{pi + 1}: 氏名の並びが前の表と違う')
                        continue
                    rows = t[1:]
                    for r in rows:
                        add_votes(r, names, members, by_no, items, legend, problems, pi)
                elif names is not None and len(t[0]) == len(names) + 1:  # 見出しの無い続きの表
                    for r in t:
                        add_votes(r, names, members, by_no, items, legend, problems, pi)
    if names is None:
        if items:
            return [], items, None, problems, notes                      # 賛否の表が無い会期：結果だけ
        problems.append('結果の表も賛否の表も読めない')
        return None, [], None, problems, notes
    return members, items, chair, problems, notes


def add_votes(r, names, members, by_no, items, legend, problems, pi):
    no = tk_key(r[0])
    if not OW_NO.match(no):
        return
    cells = [cell(x) for x in r[1:]]
    if len(cells) != len(members):
        problems.append(f'p{pi + 1}: {no} 記号の数が違う')
        return
    votes = {str(m['seat']): sym_cell(cells[i], legend) for i, m in enumerate(members)}
    it = by_no.get(no)
    if it is None:
        it = {'no': no, 'title': '', 'result_orig': None, 'page': pi + 1}
        items.append(it)
        by_no[no] = it
        problems.append(f'{no}: 賛否の行はあるが結果の表に行が無い')
    it['votes'] = votes


IS_NO = re.compile(r'(議案|請願|発議|報告|陳情|決議|同意|諮問|認定)?第\s*([0-9０-９]+)\s*号')
IS_RES = re.compile(r'((?:賛成多数|賛成少数|可否同数)\s*)?(原案可決|修正可決|可決及び認定|可決|否決|不採択|採択|認定|継続審査|同意|承認|不同意|撤回)\s*$')


def ise_number(r):
    """表の行の先頭の3欄から議案番号を読む。「議案第」「117」「号」と欄が分かれる／番号の前の欄に会期名が縦書きで入る／「議案第 2 号」が1欄、のどれも。
    戻り値: (一致, 番号より後ろの欄の位置)。"""
    fw = str.maketrans('０１２３４５６７８９', '0123456789')
    n = min(3, len(r))
    for k in range(n):
        for j in range(k, n):
            txt = ''.join(cell(r[x]) for x in range(k, j + 1)).translate(fw)
            m = IS_NO.fullmatch(txt)
            if m:
                return m, j + 1
    for k in range(n):
        txt = cell(r[k]).translate(fw)
        if len(txt) <= 14:
            m = IS_NO.search(txt)
            if m:
                return m, k + 1
    return None, 1


def parse_pdf_ise(path, cfg):
    """伊勢市型：「賛否の分かれた案件」だけに議員別の賛否がある。議案ごとに2行（件名・結果の行／議員ごとの記号の行）の表。
    議員の氏名は表の見出し（縦書き）から。議長の欄は空欄（「議長は通常採決に加わりません」）。記号の行は右端から議員の数だけ読む。
    「全会一致の案件」の一覧は議員別が無いので読まない。"""
    legend = cfg['legend']
    members, items, problems, notes = [], [], [], []
    names = None
    pending = None
    with pdfplumber.open(path) as pdf:
        for pi, page in enumerate(pdf.pages):
            ptext = page.extract_text() or ''
            for t in page.extract_tables():
                for r in t:
                    c0 = cell(r[0]) if r else ''
                    if c0.startswith('議員名') and names is None:
                        names = [cell(x) for x in r[1:] if cell(x)]
                        for n in names:
                            members.append({'seat': len(members) + 1, 'name': n, 'group': None, 'vacant': False})
                        continue
                    if not names:
                        continue
                    nn = len(names)
                    body = [cell(x) for x in r[1:]]
                    m, bstart = ise_number(r)
                    if m:
                        body = [cell(x) for x in r[bstart:]]
                    if m and any(body):
                        txt = ' '.join(cell_text(x) for x in r[bstart:] if cell_text(x))
                        mr = IS_RES.search(re.sub(r'\s+', ' ', txt).strip())
                        res = re.sub(r'\s+', ' ', mr.group(0)).strip() if mr else None
                        title = re.sub(r'\s+', ' ', txt).strip()
                        if mr:
                            title = title[:mr.start()].strip()
                        kind = (m.group(1) or '')
                        no = (kind + '第' + m.group(2) + '号')
                        pending = {'no': no, 'title': title, 'result_orig': res, 'page': pi + 1}
                        continue
                    if pending is not None and len(r) >= nn and sum(1 for x in r if cell(x) in ('○', '〇', '◯', '×', '欠', '退', '除')) >= max(3, nn // 3):
                        cs = [cell(x) for x in r[-nn:]]
                        pending['votes'] = {str(mm['seat']): sym_cell(cs[i], legend) for i, mm in enumerate(members)}
                        if pending['result_orig'] and '継続審査' in pending['result_orig']:
                            pending['check'] = '継続審査とすることに対する賛否（請願の内容への賛否ではない。資料の注記）'
                        items.append(pending)
                        pending = None
    if names is None:
        problems.append('賛否の分かれた案件が無い会期（議員別の表が無い）')
        return None, [], None, problems, notes
    if pending is not None:
        problems.append(f'{pending["no"]}: 記号の行が読めない')
    return members, items, None, problems, notes


def parse_pdf_hekinan(path, cfg):
    """碧南市の議会だより型：議会だよりの1つの表（1つの定例会・臨時会の全議案の議員別賛否）を読む。
    path は「ファイル名#ページ番号#表の番号」（同じ号に2つの会期の表があるため）。議員名は表の見出しのとおり姓のみ。
    見出しのセルに複数の氏名が入る・セルに記号が2つ入る表は読まない（氏名を取り違えるおそれがある）。"""
    legend = cfg['legend']
    members, items, problems, notes = [], [], [], []
    fn, pg_no, tb_no = path.split('#')
    with pdfplumber.open(fn) as pdf:
        page = pdf.pages[int(pg_no)]
        t = page.extract_tables()[int(tb_no)]
    if len(t) < 3 or len(t[1]) < 8:
        problems.append('表の形が違う')
        return None, [], None, problems, notes
    names, groups = [], []
    g = None
    for i in range(3, len(t[1])):
        raw = t[1][i]
        x0 = t[0][i] if i < len(t[0]) else None
        if cell(x0):
            g = cell(x0)
        if raw and re.search(r'\S[ 　]+\S', raw.replace(chr(10), '')):
            problems.append('見出しのセルに複数の氏名が入っている（氏名を決められない）')
            return None, [], None, problems, notes
        names.append(cell(raw))
        groups.append(g)
    if sum(1 for n in names if n) < 6:
        problems.append('議員の見出しが読めない')
        return None, [], None, problems, notes
    for i, n in enumerate(names):
        members.append({'seat': len(members) + 1, 'name': n, 'group': groups[i], 'vacant': False})
    cat = None
    prev_syms = None
    for r in t[2:]:
        if len(r) < 3 + len(names):
            continue
        cs = r[3:3 + len(names)]
        raw_syms = [(x or '') for x in cs]
        if any(len(y.split()) > 1 and all(len(z) == 1 for z in y.split()) for y in raw_syms):
            problems.append('セルに記号が2つ入る行がある（議員の対応を決められない）')
            return None, [], None, problems, notes
        syms = [cell(x) for x in cs]
        for ci in range(len(syms)):                          # 議長の欄は結合セルで、最初の行にだけ「※」があり下の行は空（None）
            if cs[ci] is None and prev_syms and prev_syms[ci].startswith('※'):
                syms[ci] = '※'
        prev_syms = syms[:]
        title = cell_text(r[1])
        res = norm_result(r[2]) if r[2] else ''
        if cell(r[0]):
            cat = cell(r[0])
        if not any(syms):
            if items and title and not res:
                items[-1]['title'] += title                # 件名の続きの行
            continue
        votes = {str(m['seat']): sym_cell(syms[i], legend) for i, m in enumerate(members)}
        it = {'no': str(len(items) + 1), 'title': title, 'result_orig': res or None, 'page': int(pg_no) + 1, 'votes': votes}
        if sum(1 for v in votes.values() if v['orig'] is None) >= len(votes) / 2:       # 継続審査などで議員別の記号が無い行
            it.pop('votes')
            it['check'] = '議員別の賛否の記載が無い行（資料の欄に「' + '・'.join(x for x in syms if x)[:20] + '」とだけある）'
        if cat:
            it['section'] = cat
        items.append(it)
    if not items:
        problems.append('議案の行が読めない')
        return None, [], None, problems, notes
    return members, items, None, problems, notes


def parse_pdf_dayori(path, cfg):
    """議会だよりの賛否の表（愛知の議会だより型）：path は「ファイル名#ページ#表の番号」。
    見出しは「会派の行」＋「縦書きの氏名の行」。氏名の行の左に件名・結果（弥富・津島は議案番号も）の欄がある。
    表の中の氏名が複数・セルに記号が2つ入る場合は読まない。件名の続きの行は前の件名につなぐ。"""
    legend = cfg['legend']
    members, items, problems, notes = [], [], [], []
    fn, pg_no, tb_no = path.split('#')
    with pdfplumber.open(fn) as pdf:
        page = pdf.pages[int(pg_no)]
        if cfg.get('dedupe'):
            page = page.dedupe_chars(tolerance=1)      # 同じ文字が2〜4重に重ねて印字されている誌面（東郷町）
        t = page.find_tables()[int(tb_no)].extract()
    hi = None
    for i, r in enumerate(t[:4]):                      # 氏名の行は、会派の行の下（最後に条件に合う行）
        cs = [x for x in r[2:] if x]
        if len(cs) >= 5 and sum(1 for x in cs if chr(10) in x) >= 0.6 * len(cs):
            hi = i
    if hi is None:
        problems.append('氏名の行が見つからない')
        return None, [], None, problems, notes
    nr = t[hi]
    j = next(i for i in range(len(nr)) if i >= 2 and nr[i] and chr(10) in nr[i] and not re.search('結果|審議|議決|採決', cell(nr[i])))      # 最初の氏名の列（「議決結果」の見出しは除く）
    gr = t[hi - 1] if hi > 0 else None
    g = None
    for i in range(j, len(nr)):
        raw = nr[i]
        if gr and i < len(gr) and cell(gr[i]):
            g = cell(gr[i])
        if raw and re.search(r'\S[ 　]+\S', raw.replace(chr(10), '')):
            problems.append('見出しのセルに複数の氏名が入っている')
            return None, [], None, problems, notes
        members.append({'seat': len(members) + 1, 'name': cell(raw), 'group': None if cfg.get('group_none') else g, 'vacant': False})
    keep_cols = [j + i for i, m in enumerate(members) if m['name']]          # 氏名の無い列は議員の列ではない（表の右端の空の列）
    members = [m for m in members if m['name']]
    for i, m in enumerate(members):
        m['seat'] = i + 1
    res_col = j - 1
    title_col = j - 2
    no_col = 0 if title_col >= 1 else None
    tally_col = None
    oc = cfg.get('cols')                                        # 列の並びが違う誌面（四日市市：番号・結果・賛成：反対の人数）
    if oc:
        res_col = oc.get('result', res_col)
        title_col = oc['title'] if 'title' in oc else title_col
        no_col = oc.get('no', no_col)
        tally_col = oc.get('tally')
    cat = None
    prev = None
    for r in t[hi + 1:]:
        if len(r) <= keep_cols[-1]:
            continue
        cs = [r[c] for c in keep_cols]
        raw = [(x or '') for x in cs]
        if any(len(y.split()) > 1 and all(z in ('○', '〇', '◯', '×', '●', '△', '欠', '退', '除', '-', '－', '※') for z in y.split()) for y in raw):
            problems.append('セルに記号が2つ入る行がある')
            return None, [], None, problems, notes
        syms = [cell(x) for x in cs]
        if prev is not None:                                    # 議長などの結合セル：上の行の「議長」「※」が下の行では空（None）
            for ci in range(len(syms)):
                if cs[ci] is None and (any(prev[ci].startswith(w) for w in cfg.get('merge_down', []) if w) or (prev[ci] and sym_cell(prev[ci], legend)['std'] == '議長')):
                    syms[ci] = prev[ci]
        title = cell_text(r[title_col]) if (title_col is not None and title_col >= 0) else ''
        if cfg.get('merge_title') and title_col is not None and title_col >= 0 and r[title_col] is None and items and any(syms):   # 件名の欄が複数の行にまたがる結合セル（東郷町）
            title = items[-1]['title']
        res = norm_result(r[res_col]) if r[res_col] else ''
        no = cell(r[0]) if no_col is not None else ''
        head_txt = cell(r[0]) if re.search('会期.*開催されました', cell(r[0])) else title
        if head_txt and not res and re.search('会期.*開催されました', head_txt):
            cat = head_txt                                             # 表の途中に入った別の会期の見出し
            continue
        if not any(syms):
            if items and title and not res and 'votes' in items[-1]:
                items[-1]['title'] += title                      # 件名の続きの行
            if no_col is None and title and not res and not items:
                cat = title
            continue
        prev = syms[:]
        votes = {str(m['seat']): sym_cell(syms[i], legend) for i, m in enumerate(members)}
        blank = sum(1 for v in votes.values() if v['orig'] is None)
        it = {'no': no or str(len(items) + 1), 'title': title, 'result_orig': res or None, 'page': int(pg_no) + 1, 'votes': votes}
        if tally_col is not None and tally_col < len(r) and r[tally_col]:
            tl = re.split('[：:]', cell(r[tally_col]).translate(str.maketrans('０１２３４５６７８９', '0123456789')))
            if len(tl) == 2 and all(x.isdigit() for x in tl):
                it['printed'] = {'賛成': tl[0], '反対': tl[1]}
        if blank >= len(votes) / 2:
            it.pop('votes')
            it['check'] = '議員別の賛否の記載が無い行'
        if cat and no_col is not None:
            it['section'] = cat
        items.append(it)
    if not items:
        problems.append('議案の行が読めない')
        return None, [], None, problems, notes
    if not any('votes' in it for it in items):
        problems.append('議員別の記号が文字として読めない（図や画像の可能性）')
        return None, [], None, problems, notes
    return members, items, None, problems, notes


def mw_norm(c):
    """明和町の誌面：セルの途中に制御文字（\\x07）や読めない字（全角の英字）が混ざる。番号は取り除く。"""
    return re.sub('[\\s\\x07Ａ-Ｚａ-ｚA-Za-z]+', '', (c or '').replace(chr(10), '')).translate(str.maketrans('０１２３４５６７８９', '0123456789'))


def mw_name(c):
    t = re.sub(r'\s+', '', (c or '').replace(chr(10), ''))
    return t.replace(chr(7), '')                                 # 姓と名の間などに入る制御文字（字ではない）は取り除く


def parse_pdf_meiwa(path, cfg):
    """明和町の議会だより：議決結果の一覧表（議案番号・件名・結果）と、賛否が分かれた議案だけの議員別の表（議案番号と記号）を、議案番号で突き合わせる。
    path は「ファイル名#ページ#見出しの縦位置#次の見出しの縦位置」（同じページに臨時会と定例会の表が並ぶ号がある）。"""
    legend = cfg['legend']
    members, items, problems, notes = [], [], [], []
    fn, pg_no, top0, top1 = path.split('#')
    top0, top1 = float(top0), float(top1)
    res = {}
    order = []
    votes_rows = []
    names = None
    with pdfplumber.open(fn) as pdf:
        page = pdf.pages[int(pg_no)]
        for tb in page.find_tables():
            if not (top0 <= tb.bbox[1] < top1):
                continue
            t = tb.extract()
            if not t or len(t[0]) < 3:
                continue
            c0 = mw_norm(t[0][0])
            if len(t[0]) == 3 and (c0 in ('', '議案番号') or c0.endswith('番号')) and mw_norm(t[0][1]) == '件名':
                for r in t[1:]:
                    k = mw_norm(r[0])
                    if k:
                        res[k] = (cell_text((r[1] or '').replace(chr(7), '')), norm_result(r[2]))
                        order.append(k)
            elif '議員名' in c0 and len(t[0]) >= 8:
                nm = [mw_name(x) for x in t[0][1:]]
                if names is None:
                    names = nm
                    for n in nm:
                        members.append({'seat': len(members) + 1, 'name': n, 'group': None, 'vacant': False})
                elif nm != names:
                    problems.append('同じ会期の氏名の並びが表ごとに違う')
                    continue
                for r in t[1:]:
                    k = mw_norm(r[0])
                    if k and len(r) - 1 == len(names):
                        votes_rows.append((k, [cell(x) for x in r[1:]]))
    if names is None and not res:
        problems.append('結果の表も議員別の表も読めない')
        return None, [], None, problems, notes
    by = {}
    for k in order:
        it = {'no': k, 'title': res[k][0], 'result_orig': res[k][1] or None, 'page': int(pg_no) + 1}
        items.append(it)
        by[k] = it
    for k, syms in votes_rows:
        v = {str(m['seat']): sym_cell(syms[i], legend) for i, m in enumerate(members)}
        if k in by:
            by[k]['votes'] = v
        else:
            it = {'no': k, 'title': '', 'result_orig': None, 'page': int(pg_no) + 1, 'votes': v, 'check': '議員別の表にあるが、結果の一覧表に行が無い'}
            items.append(it)
            by[k] = it
    return members, items, None, problems, notes


def parse_pdf_toin(path, cfg):
    """東員町の議会だより：「各議案の賛否」の表。議案ごとに2行（議案の行：件名・議員ごとの記号・審議結果／概要の行）。
    path は「ファイル名#ページ#表の番号」。同じ文字が重ねて印字されるページがあるので、重なりを1つにして読む。"""
    legend = cfg['legend']
    members, items, problems, notes = [], [], [], []
    fn, pg_no, tb_no = path.split('#')
    with pdfplumber.open(fn) as pdf:
        page = pdf.pages[int(pg_no)].dedupe_chars(tolerance=1)
        t = page.find_tables()[int(tb_no)].extract()
    names_row = t[0]
    cols = [i for i in range(1, len(names_row) - 1) if cell(names_row[i])]
    if len(cols) < 8:
        problems.append('議員の見出しが読めない')
        return None, [], None, problems, notes
    for i in cols:
        members.append({'seat': len(members) + 1, 'name': cell(names_row[i]), 'group': None, 'vacant': False})
    for r in t[1:]:
        if len(r) != len(names_row):
            continue
        c0 = cell(r[0])
        if not c0 or c0.startswith('概要'):
            continue
        syms = [cell(r[i]) for i in cols]
        if sum(1 for x in syms if x) < len(syms) * 0.6:
            continue
        votes = {str(m['seat']): sym_cell(syms[k], legend) for k, m in enumerate(members)}
        items.append({'no': str(len(items) + 1), 'title': cell_text(r[0]), 'result_orig': norm_result(r[-1]) or None, 'page': int(pg_no) + 1, 'votes': votes})
    if not items:
        problems.append('議案の行が読めない')
        return None, [], None, problems, notes
    return members, items, None, problems, notes


def parse_pdf_toin(path, cfg):
    """東員町の議会だより：「各議案の賛否」の表。議案ごとに2行（議案の行：件名・議員ごとの記号・審議結果／概要の行）。
    path は「ファイル名#ページ#表の番号」。同じ文字が重ねて印字されるページがあるので、重なりを1つにして読む。"""
    legend = cfg['legend']
    members, items, problems, notes = [], [], [], []
    fn, pg_no, tb_no = path.split('#')
    with pdfplumber.open(fn) as pdf:
        page = pdf.pages[int(pg_no)].dedupe_chars(tolerance=1)
        t = page.find_tables()[int(tb_no)].extract()
    names_row = t[0]
    cols = [i for i in range(1, len(names_row) - 1) if cell(names_row[i])]
    if len(cols) < 8:
        problems.append('議員の見出しが読めない')
        return None, [], None, problems, notes
    for i in cols:
        members.append({'seat': len(members) + 1, 'name': cell(names_row[i]), 'group': None, 'vacant': False})
    for r in t[1:]:
        if len(r) != len(names_row):
            continue
        c0 = cell(r[0])
        if not c0 or c0.startswith('概要'):
            continue
        syms = [cell(r[i]) for i in cols]
        if sum(1 for x in syms if x) < len(syms) * 0.6:
            continue
        votes = {str(m['seat']): sym_cell(syms[k], legend) for k, m in enumerate(members)}
        items.append({'no': str(len(items) + 1), 'title': cell_text(r[0]), 'result_orig': norm_result(r[-1]) or None, 'page': int(pg_no) + 1, 'votes': votes})
    if not items:
        problems.append('議案の行が読めない')
        return None, [], None, problems, notes
    return members, items, None, problems, notes


TK_NAME = re.compile('^[一-龥々ぁ-んァ-ヶ𠀀-𪛟]{2,7}$')   # 𠮷（U+20BB7）などの拡張漢字を含む氏名


def nm_clean(c, fix):
    """氏名の見出しのセルを氏名にする（設定 nm_clean のとき）。読めない字（cid）・空白・※・（※１）を除き、「（議長）」は印として外す。
    戻り値：(氏名, 議長の印があったか)。fix は字の置き換え（同じ字が二重に取れる「𠮷𠮷」など）。"""
    v = re.sub(r'\(cid:\d+\)', '', c or '')
    v = re.sub(r'\s+', '', v)
    v = re.sub(r'[（(]※?[0-9０-９]+[）)]', '', v).replace('※', '')
    chair = '議長' in v
    v = v.replace('議長', '').replace('（', '').replace('）', '').replace('(', '').replace(')', '')
    for a, b in (fix or {}).items():
        v = v.replace(a, b)
    return v, chair


def tk_vertical(c):
    """縦書きのセル（1字ずつ改行）＝区分の見出し（「第２回臨時会」「令和４年度予算」）。"""
    parts = [x for x in (c or '').split(chr(10)) if x.strip()]
    return len(parts) >= 3 and all(len(x.strip()) <= 2 for x in parts)


def tkt_key(no):
    """議案番号を突き合わせの鍵（種別, 番号）にする。種別の無い「第68号」は None（種別の分からない番号は引かない）。"""
    z = (no or '').translate(str.maketrans('０１２３４５６７８９', '0123456789'))
    m = re.fullmatch(r'(議案|認定|請願|陳情|発議|議員発議|意見書)第(\d+)号', re.sub(r'\s+', '', z))
    if not m:
        return None
    kind = '発議' if m.group(1) in ('発議', '議員発議') else m.group(1)
    return (kind, int(m.group(2)))


def tk_titles(fn):
    """号の全ページの「番号・件名」の表から {鍵: 件名} を作る（左の列の種別は下の行へ引き継ぐ）。"""
    out = {}
    with pdfplumber.open(fn) as pdf:
        for p in pdf.pages:
            for tb in p.find_tables():
                t = tb.extract()
                if len(t) < 2 or len(t[0]) < 3:
                    continue
                head = [cell(c) for c in t[0]]
                tc = next((i for i, h in enumerate(head) if h in ('件名', '議案名')), None)
                if tc is None:
                    continue
                kind = None
                for r in t[1:]:
                    c0 = cell(r[0])
                    if c0 and not re.search(r'[0-9０-９]', c0):
                        kind = c0
                    numtxt = cell(r[1]) if tc >= 2 else ''
                    if numtxt.startswith('第'):
                        full = (kind or '') + numtxt
                    elif c0.startswith(('議案', '認定', '請願')):
                        full = c0
                    else:
                        full = ''
                    k = tkt_key(full)
                    if k and cell_text(r[tc]):
                        out.setdefault(k, cell_text(r[tc]))
    return out


def parse_pdf_taketoyo(path, cfg):
    """武豊町の議会だより「議会たけとよ」の「採決結果で意見が分かれた議案」の表。
    見出しは「会派名の行」＋「氏名の行」。氏名の行の左に議案番号・件名（号によって列の数が違う）、右端に採決結果。
    path は「ファイル名#ページ#表の番号」、または末尾に「#区分の語」（その語を含む区分の行だけを取る。1つの表に臨時会と定例会が並ぶ号）。"""
    legend = cfg['legend']
    members, items, problems, notes = [], [], [], []
    parts = path.split('#')
    fn, pg_no, tb_no = parts[:3]
    only = parts[3] if len(parts) > 3 else None
    with pdfplumber.open(fn) as pdf:
        page = pdf.pages[int(pg_no)]
        tb = page.find_tables()[int(tb_no)]
        t = tb.extract()
        boxes = [[c for c in row.cells] for row in tb.rows]
        def near(ri, ci):                                 # 罫線の上に印字された番号・結果（セルの外にはみ出す字）を、セルを上下に少し広げて読む
            if ri >= len(boxes) or ci >= len(boxes[ri]):
                return ''
            bx = boxes[ri][ci]
            if bx is None:                                # 結合セルで枠が取れない行：同じ列の別の行の横幅と、この行の高さで読む
                xs = [bb[ci] for bb in boxes if ci < len(bb) and bb[ci]]
                ys = [c for c in boxes[ri] if c]
                if not xs or not ys:
                    return ''
                return page.crop((xs[-1][0], ys[0][1], xs[-1][2], ys[0][3])).extract_text() or ''
            x0, y0, x1, y1 = bx
            return page.crop((x0, max(0, y0 - 4), x1, min(page.height, y1 + 4))).extract_text() or ''
        def right_of(ri):                                 # 表の右の罫線の外に印字された「採決結果」の欄（罫線が無く表として取れない号）
            ys = [c for c in boxes[ri] if c] if ri < len(boxes) else []
            if not ys:
                return ''
            return page.crop((tb.bbox[2], ys[0][1], min(page.width, tb.bbox[2] + 30), ys[0][3])).extract_text() or ''
        outside = {ri: right_of(ri) for ri in range(len(t))}
        fill = {}
        for ri, r in enumerate(t):
            for ci in range(len(r)):
                if not r[ci]:
                    fill[(ri, ci)] = near(ri, ci)
        diag = set()                                      # 斜線のセル（設定 diag のとき）：空のセルに、対角に引かれた線がある
        if cfg.get('diag'):
            segs = [(l['x0'], l['top'], l['x1'], l['bottom']) for l in page.lines] +                    [(min(x for x, y in c['pts']), min(y for x, y in c['pts']), max(x for x, y in c['pts']), max(y for x, y in c['pts'])) for c in page.curves if c.get('pts')]
            for ri in range(len(boxes)):
                for ci, bx in enumerate(boxes[ri]):
                    if not bx or (ri < len(t) and ci < len(t[ri]) and t[ri][ci]):
                        continue
                    x0, y0, x1, y1 = bx
                    for a0, b0, a1, b1 in segs:
                        if a0 >= x0 - 1 and a1 <= x1 + 1 and b0 >= y0 - 1 and b1 <= y1 + 1 and (a1 - a0) > (x1 - x0) * 0.5 and (b1 - b0) > (y1 - y0) * 0.5:
                            diag.add((ri, ci))
                            break
    clean = cfg.get('nm_clean')
    nfix = cfg.get('name_fix')
    def nmv(c):
        return nm_clean(c, nfix)[0] if clean else cell(c)
    hi = None
    for i, r in enumerate(t[:5]):
        nm = [c for c in r[1:] if c and TK_NAME.match(nmv(c)) and not re.search('番号|結果|内容|会派|定例会|臨時会|議案|件名', cell(c))]
        if len(nm) >= 10:
            hi = i
            break
    fixed = (cfg.get('members_by_file') or {}).get(os.path.basename(fn))
    if hi is None and fixed:
        hi = 0                                            # 会派名と氏名が1つの結合セルに混ざる号：氏名と会派は資料の画像で読んだ一覧（設定）による
    if hi is None:
        problems.append('氏名の行が見つからない')
        return None, [], None, problems, notes
    nr = t[hi]
    if fixed:
        mcols = list(range(1, 1 + len(fixed)))
    else:
        mcols = [i for i in range(1, len(nr)) if nr[i] and TK_NAME.match(nmv(nr[i])) and not re.search('番号|結果|内容|会派|定例会|臨時会|議案|件名', cell(nr[i]))]
    if mcols != list(range(mcols[0], mcols[-1] + 1)):
        problems.append('氏名の列が続いていない')
        return None, [], None, problems, notes
    res_col = len(nr) - 1 if mcols[-1] < len(nr) - 1 else None
    for c in range(0, mcols[0]):                          # 結果の列が議員の列の左にある号（「議決結果」の見出し）
        if '結果' in cell(nr[c]):
            res_col = c
    gr = None
    for r in t[:hi]:
        if any(cell(c) for c in r[mcols[0]:mcols[-1] + 1]):
            gr = r
    g = None
    tk_chair = None
    gfix = cfg.get('group_fix') or {}
    for k, i in enumerate(mcols):
        if fixed:
            members.append({'seat': len(members) + 1, 'name': fixed[k][0], 'group': fixed[k][1], 'vacant': False})
            continue
        if gr and cell(gr[i]):
            g = gfix.get(cell(gr[i]), cell(gr[i]))        # 縦書きの複数列の会派名が崩れて取れるもの（「新ク生ラブ」）は資料の画像で読んだ名に直す
        members.append({'seat': len(members) + 1, 'name': nmv(nr[i]), 'group': g, 'vacant': False})
        if clean and nm_clean(nr[i], nfix)[1]:
            tk_chair = nmv(nr[i])                         # 見出しに「（議長）」と書かれた議員
    no_col = 0 if '番号' in cell(nr[0]) else None
    left = [c for c in range(0, mcols[0]) if c != no_col and c != res_col]
    mh = re.search('(議案|認定)番号', cell(nr[0]))
    no_head = mh.group(1) if (no_col is not None and mh) else ''
    sec = None
    cat = None
    prev = None
    for ri in range(hi + 1, len(t)):
        r = t[ri]
        if len(r) <= mcols[-1]:
            continue
        for c in left + ([no_col] if no_col is not None else []):
            if r[c] and tk_vertical(r[c]):
                v = cell(r[c])
                if re.search(cfg.get('sec_pat', '回(定例会|臨時会)$'), v):
                    sec = v                               # 会期の区分（1つの表に臨時会と定例会が並ぶ号）
                # それ以外の縦書きの見出し（「令和５年度予算」）は、縦の字の並びを正しく読めない号があるため使わない
        title = ''.join(cell_text(r[c]) for c in left if r[c] and not tk_vertical(r[c]))
        cs = [r[c] for c in mcols]
        syms = [cell(x) if not (cell(x) == '' and (ri, c) in diag) else '斜線' for x, c in zip(cs, mcols)]
        if cfg.get('sym_strip'):                          # 記号のマスに重なった別の字（隠れた文字の層「多田陽子」）を外す。記号・「議長」・「欠」はそのまま
            syms = ['議長' if '議長' in x else x if x == '' else (re.sub('[^○〇◯×✖●−－―\-欠]', '', x) or x) for x in syms]
        if prev is not None:                              # 議長の結合セル：上の行の「議長」が下の行では空（None）
            for ci in range(len(syms)):
                if cs[ci] is None and prev[ci] and sym_cell(prev[ci], legend)['std'] == '議長':
                    syms[ci] = prev[ci]
        res = norm_result(r[res_col]) if (res_col is not None and r[res_col]) else ''
        no = cell(r[no_col]) if no_col is not None else ''
        if res_col is not None and not res and re.fullmatch('可|否|認定|不認定|採択|不採択|同意|承認', cell(fill.get((ri, res_col), ''))):
            res = cell(fill[(ri, res_col)])
        if res_col is None and re.fullmatch('可|否|認定|不認定|採択|不採択|同意|承認', cell(outside.get(ri, ''))):
            res = cell(outside[ri])
        if no_col is not None and not no and re.fullmatch('(議案|認定|意見書|請願|発議|諮問|報告)?第?[0-9０-９]+号', cell(fill.get((ri, no_col), ''))):
            no = cell(fill[(ri, no_col)])
        if cfg.get('no_prefix') and no.startswith('第') and no_head in ('議案', '認定'):
            no = no_head + no                             # 見出しが「認定番号」「議案番号」の列の「第１号」は、見出しの語を付ける
        if cfg.get('title_cut'):
            title = re.sub(cfg['title_cut'], '', title).strip()   # 表の中に印字された注記（「◎他の議案は、全員賛成で可決」）を件名から外す
        if not any(syms):
            if cfg.get('sec_row') and re.fullmatch(cfg['sec_row'], cell(title)):
                sec = cell(title)                         # 区分の行（記号の無い「2月臨時会」の行）：以下の議案の会期
                continue
            if items and title and 'votes' in items[-1]:
                items[-1]['title'] += title               # 件名の続きの行
            continue
        if only and only not in (sec or ''):
            prev = syms[:]
            continue
        prev = syms[:]
        votes = {str(m['seat']): sym_cell(syms[i], legend) for i, m in enumerate(members)}
        if not title and not no and no_col is None and len(cell(nr[0])) > 8:
            title = re.sub(cfg.get('title_cut') or r'(?!)', '', cell_text(nr[0])).strip()   # 見出しの左の欄に採決の件名が書かれた表（「請願第１号を継続審査とすることについての採決」）
        it = {'no': no or str(len(items) + 1), 'title': title, 'result_orig': res or None, 'page': int(pg_no) + 1, 'votes': votes}
        if sec or cat:
            it['section'] = ' '.join(x for x in (sec, cat) if x)
        items.append(it)
    if not items:
        problems.append('議案の行が読めない')
        return None, [], None, problems, notes
    if cfg.get('title_lookup') and any(not it['title'] for it in items):
        tmap = tk_titles(fn)                              # 表に件名の無い号：同じ号の議案の一覧（番号・件名の表）から、番号が一致する議案の件名を引く
        for it in items:
            if not it['title']:
                k = tkt_key(it['no'])
                if k and k in tmap:
                    it['title'] = tmap[k]
                    it['title_from'] = '同じ号の議案の一覧'
    if tk_chair is None and cfg.get('chair_by_file'):
        tk_chair = cfg['chair_by_file'].get(os.path.basename(fn))   # 号の注記（「※ 議長は採決に加わりません」の※の付いた議員）で決めた議長
    if cfg.get('name_exact'):
        for m in members:
            m['name'] = cfg['name_exact'].get(m['name'], m['name'])
    return members, items, tk_chair, problems, notes


def parse_pdf_shitara(path, cfg):
    """設楽町の議会だより「したら議会だより」の「意見が分かれた議案」「採決の分かれた陳情・発議」の表。
    見出しの行「件 名｜議員の姓名（略記）…」の下に、件名（略記・①などの番号）と議員ごとの〇×・採択などの語の行が並ぶ。
    表の外枠の縦の罫線で列を決め、列ごとに字を集める（表の検出は件名の列や右端の列を落とすため使わない）。
    path は「ファイル名#ページ#見出しの行の高さ（top）」。"""
    fn, pg_no, top = path.split('#')[:3]
    top = float(top)
    members, items, problems, notes = [], [], [], []
    with pdfplumber.open(fn) as pdf:
        page = pdf.pages[int(pg_no)]
        ws = page.extract_words(x_tolerance=1.5)
        edges = [e for e in page.edges if e['orientation'] == 'v']
    def crossing(y):
        xs = []
        for x in sorted(e['x0'] for e in edges if e['top'] < y and e['bottom'] > y):
            if not xs or x - xs[-1] > 3:
                xs.append(x)
        return xs
    xs = crossing(top + 5)
    kw = [w for w in ws if w['text'] == '件' and abs(w['top'] - top) < 2]
    if len(xs) < 4 or not kw:
        problems.append('表の罫線か見出しの行が見つからない')
        return None, [], None, problems, notes
    cols = list(zip(xs[:-1], xs[1:]))
    tci = next((i for i, (a, b) in enumerate(cols) if a - 1 <= kw[0]['x0'] < b), None)
    if tci is None:
        problems.append('件名の列が見つからない')
        return None, [], None, problems, notes
    lines = []
    for w in sorted([w for w in ws if w['top'] >= top - 2], key=lambda w: (w['top'], w['x0'])):
        if lines and w['top'] - lines[-1][0] <= 3:
            lines[-1][1].append(w)
        else:
            lines.append([w['top'], [w]])
    def txt(line, a, b):
        return ''.join(w['text'] for w in sorted(line, key=lambda w: w['x0']) if a - 1 <= (w['x0'] + w['x1']) / 2 < b + 1)
    head = lines[0][1]
    mcols = [(a, b) for (a, b) in cols[tci + 1:] if txt(head, a, b)]
    for a, b in mcols:
        members.append({'seat': len(members) + 1, 'name': txt(head, a, b), 'group': None, 'vacant': False})
    above = [w for w in ws if top - 60 < w['top'] < top - 2 and '分かれ' in w['text']]
    sec = None
    if above:
        a0 = max(above, key=lambda w: w['top'])
        sec = ''.join(w['text'] for w in sorted([w for w in ws if abs(w['top'] - a0['top']) < 2 and w['x0'] >= a0['x0'] - 1], key=lambda w: w['x0']) if not re.search('賛成|反対', w['text']) and w['text'] not in ('〇', '×'))
    for y, line in lines[1:]:
        if len(crossing(y + 4)) < len(xs) - 1:
            break                                         # 表の外（縦の罫線が途切れた行）
        title = txt(line, *cols[tci])
        vals = [txt(line, a, b) for a, b in mcols]
        if not any(vals):
            if items and title:
                items[-1]['title'] += title
            continue
        votes = {str(m['seat']): sym_cell(vals[i], cfg['legend']) for i, m in enumerate(members)}
        it = {'no': str(len(items) + 1), 'title': title, 'result_orig': None, 'page': int(pg_no) + 1, 'votes': votes}   # 件名の欄は略記や①だけなので、番号は会期の中の通し番号
        if sec:
            it['section'] = sec
        items.append(it)
    if not items:
        problems.append('議案の行が読めない')
        return None, [], None, problems, notes
    return members, items, None, problems, notes


NG_CAT = {'条例案', '補正予算', '一般案件', '人事案件', '諮問案件', '承認案件', '決算認定案', '意見書', '決議', '市長提出案件', '議員提出議案'}


def ng_lines(main_html):
    """ページ本文を行の列にする。('h', 見出し) ('p', 段落) ('li', 箇条) ('T', 表) の組。入れ子の箇条は外側の語（条例案など）も1行。"""
    a = re.sub(r'<table.*?</table>', '\n@@TABLE@@\n', main_html, flags=re.S)
    a = re.sub(r'<(h[1-6])[^>]*>', r'\n@@\1@@', a)
    a = re.sub(r'<li[^>]*>', '\n@@li@@', a)
    a = re.sub(r'<(p|ul|/ul|/li|/p|/h[1-6]|br)[^>]*>', '\n', a)
    out = []
    for l in a.split('\n'):
        kind = 'p'
        m = re.match(r'\s*@@(h[1-6]|li|TABLE)@@', l)
        if m:
            kind = {'li': 'li', 'TABLE': 'T'}.get(m.group(1), 'h' + m.group(1)[1])
            l = l[m.end():]
        t = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', l))).strip()
        if t or kind == 'T':
            out.append((kind, t))
    return out


def parse_html_nagoya(path, cfg):
    """名古屋市会の市会だより（Web版）「提出案件／提出議案の賛否」のHTMLの表（行＝議員、列＝議案のまとまり）。
    1列は「表の（4）は、次の38件です」のように複数の議案をまとめたもの（同じ賛否）。列を1件の item とし、件名にはその列に対応する
    議案の一覧（本文の箇条）を書く。列と一覧の対応は、列の見出しの番号（（1）・1・(注1)）と本文の「表の（1）は」「（注1）」で取る。
    1列だけの表は、本文の「賛成多数により」「下記の表」の文から件名を取る。対応が取れない列は見出しの語だけを件名にし、check に書く。
    no は会期の中の通し番号（議案番号は市会だよりに無い。議案番号への突き合わせはしない）。"""
    s = open(path, encoding='utf-8').read()
    m = re.search(r'<main.*?</main>', s, re.S)
    main_html = m.group(0) if m else s
    tables = re.findall(r'<table.*?</table>', main_html, re.S)
    if not tables:
        return None, [], None, ['賛否の表が無いページ（全会一致のみ、または会派ごとの賛否の文だけ）'], []
    lines = ng_lines(main_html)

    def rowcells(tr):
        out = []
        for attrs, c in re.findall(r'<t[hd]([^>]*)>(.*?)</t[hd]>', tr, re.S):
            t = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', c))).strip()
            n = re.search(r'colspan="?(\d+)', attrs)
            out.extend([t] * (int(n.group(1)) if n else 1))
        return out
    members, items, problems, notes = [], [], [], []
    by_name = {}
    for tb in tables:
        trs = re.findall(r'<tr.*?</tr>', tb, re.S)
        head = rowcells(trs[0])
        cols = head[2:]
        rows = [rowcells(tr) for tr in trs[1:]]
        for r in rows:
            nm = re.sub(r'議員.*$', '', re.sub('[\U000e0100-\U000e01ef︀-️]', '', r[1])).strip()
            if nm and nm not in by_name:
                members.append({'seat': len(members) + 1, 'name': nm, 'group': r[0] or None, 'vacant': False})
                by_name[nm] = members[-1]['seat']
        for ci, h in enumerate(cols):
            it = {'no': str(len(items) + 1), 'title': '', 'result_orig': None, 'page': 1, 'votes': {}, 'col_head': h}
            hk = re.search(r'[（(]注(\d*)[）)]', h)
            key = None
            if hk:
                key = ('注', hk.group(1))
            else:
                mk = re.match(r'^[（(](\d+)[）)]\s*(.*)$', h) or re.match(r'^(\d+)\s+(.*)$', h)
                if mk:
                    key = ('表', mk.group(1))
            hc = re.sub(r'\s*[（(]\d+月\d+日議決[）)]\s*', ' ', h).strip()
            if '…' in hc:
                left, res = hc.split('…', 1)
            elif hk:
                left, res = hc[:hk.end()], hc[hk.end():]
            elif key:
                left, res = key[1], re.sub(r'^[（(]?\d+[）)]?\s*', '', hc)
            elif re.fullmatch(r'[可決否同意認定承修正附帯を付してまたは及び、\s不]+', hc):
                left, res = '', hc                              # 見出しが結果の語だけ（「可決、承認または同意」）
            else:
                mr = re.match(r'^(.*?)\s*((?:附帯決議を付して)?(?:修正)?(?:可決|否決|同意|不同意|認定|承認)(?:[、 ]?(?:または|及び)\s*\S+)*)$', hc)
                left, res = (mr.group(1), mr.group(2)) if mr else (hc, '')
            res = re.sub(r'\s+', '', res.strip())
            left = left.strip()
            it['result_orig'] = res if res and len(res) <= 20 and re.search('可決|否決|同意|認定|承認|継続|附帯', res) else None
            desc, date = [], None

            def collect(st, stop_re):
                """st の次の行から、次の区切り（stop_re に合う行・節の見出し）までの議案名。箇条（li・h4）を優先し、無ければ段落。"""
                lis, ps = [], []
                for k, t in lines[st + 1:]:
                    if k == 'T':
                        if lis or ps:
                            break
                        continue
                    if stop_re and re.search(stop_re, t):
                        break
                    if k in ('h2', 'h3') and t not in NG_CAT:
                        break
                    if k == 'p' and (re.search('全会一致|賛成多数|賛成少数|以下の', t) or t.startswith('本件については')):
                        break
                    if t in NG_CAT or t.startswith('※'):
                        continue
                    (lis if k in ('li', 'h4') else ps).append(t)
                return lis or ps
            marker_re = r'表の.{0,14}は、次の|^[（(]注\d*[）)]'
            if key:
                pat = (r'[（(]注' + key[1] + r'[）)]') if key[0] == '注' else (r'表の[（(]?' + key[1] + r'[）)]?(?:[（(][^）)]*[）)])?は')
                st = next((i for i, (k, t) in enumerate(lines) if k != 'T' and re.search(pat, t) and 'は' in t), None)
                if st is not None:
                    dm = re.search(r'[【（(](\d+)月(\d+)日議決[】）)]', lines[st][1])
                    date = f'{dm.group(1)}/{dm.group(2)}' if dm else None
                    desc = collect(st, marker_re)
                    nm_ = re.search(r'次の(\d+)件', lines[st][1])
                    if nm_ and desc and int(nm_.group(1)) != len(desc):
                        it['check'] = f'本文の「次の{nm_.group(1)}件」と、取り出した議案名の行の数（{len(desc)}）が違う（一覧の中に区分の見出しや「など○件」の行がある）'
            dm2 = re.search(r'[（(](\d+)月(\d+)日議決[）)]', h)
            if dm2:
                date = f'{dm2.group(1)}/{dm2.group(2)}'
            extra = '（附帯決議を付することへの賛否）' if res.startswith('附帯決議を付する') else ''
            if desc:
                nst = re.search(r'次の(\d+)件', lines[st][1]) if st is not None else None
                it['title'] = f'{nst.group(1) if nst else len(desc)}件{extra}：' + '／'.join(desc)   # 件数は本文の「次の○件」（一覧の行が「など13件」のこともある）
            elif '（注）' in h:                                 # 見出しが「…初め5件（注）」で、本文の「（注）…次のとおり」に一覧
                st = next((i for i, (k, t) in enumerate(lines) if k != 'T' and t.startswith('（注）')), None)
                got = collect(st, marker_re) if st is not None else []
                it['title'] = (f'{len(got)}件：' + '／'.join(got)) if got else left.replace('（注）', '')
            elif re.sub(r'市長提出案件\d*|議員提出議案\d*|[（(]注\d*[）)]|[0-9（）()\s]', '', left) and re.search(r'選任|推薦|契約|条例|予算|変更', left):
                it['title'] = left                              # 見出しに議案名がある列（教育長選任、監査委員選任について（第3号）など）
            elif len(cols) == 1:
                # 1列だけの表：本文の「賛成多数により」「下記の表」の文と、そのあとの議案名
                st = next((i for i, (k, t) in enumerate(lines) if k in ('p', 'h2', 'h3') and re.search('賛成多数|賛成少数|下記の表|下記表|賛否と結果は', t)), None)
                if st is not None:
                    t0 = lines[st][1]
                    subj = re.split(r'について|については', t0)[0].lstrip('「')
                    got = collect(st, marker_re)
                    if not subj.startswith('以下の') and not subj.startswith('賛成多数'):
                        got = [subj] + [g for g in got if g.endswith('ものです。')][:1]   # 議案名の文のあとは、その議案の説明（「…ものです。」）だけを足す
                    if got:
                        it['title'] = '／'.join(got)
            if not it['title']:
                it['check'] = '件名なし：この列（見出し「' + h + '」）に対応する議案を本文から特定できなかった'
            if date:
                it['date_orig'] = date
            for r in rows:
                nm = re.sub(r'議員.*$', '', re.sub('[\U000e0100-\U000e01ef︀-️]', '', r[1])).strip()
                if not nm:
                    continue
                o = r[2 + ci] if 2 + ci < len(r) else ''
                it['votes'][str(by_name[nm])] = sym_cell(o, cfg['legend'])
            items.append(it)
    for it in items:
        it.pop('col_head', None)
    return members, items, None, problems, notes


def key_titles(path):
    """表の下の「市長提出63 ＝ 件名」の行と、別ページの結果の表の行「市長提出3 件名 ● ● 可決」から、番号→(件名, 結果) を作る（一宮市）。"""
    import unicodedata
    def kn(x):
        return re.sub(r'[\s　]', '', unicodedata.normalize('NFKC', x))
    with pdfplumber.open(path.split('#')[0]) as pdf:
        txt = '\n'.join(pg.extract_text() or '' for pg in pdf.pages)
    out = {}
    for a, b in re.findall(r'^(?:※\s*)?([^＝=\n]+?)\s*[＝=]\s*(.+)$', txt, re.M):   # 「市長提出 １ ＝」のように番号の前に空白がある号もある
        out[kn(a)] = (b.strip(), None)
    for a, b, r in re.findall(r'^((?:市長提出|議員提出|委員会提出|請願|同意)\s*[0-9０-９]+)\s+(.+?)(?:\s+●)*\s+(可決|否決|同意|認定|承認|採択|不採択)$', txt, re.M):
        out.setdefault(kn(a), (b.strip(), r))
    return out, kn, txt


def finish(members, items, chair, year=None):
    """議長の記号（-）を、注記の氏名と列が一致するときだけ「議長」にする。"""
    chair_seat = None
    if chair and members:
        for m in members:
            if m['name'] and m['name'] == chair:
                chair_seat = m['seat']
    for it in items:
        it.setdefault('check', None)
        if 'votes' not in it:
            continue
        for seat, v in it['votes'].items():
            if v['std'] == 'DASH':
                v['std'] = '議長' if chair_seat is not None and int(seat) == chair_seat else None
            elif v['std'] == '議長' and chair_seat is None:
                pass
        # 名簿の全員ぶんのキーをそろえる（その表に列が無かった議員は、記載なし）
        for m in members:
            it['votes'].setdefault(str(m['seat']), {'orig': None, 'std': None})
        cnt = {}
        for v in it['votes'].values():
            if v['std']:
                cnt[v['std']] = cnt.get(v['std'], 0) + 1
        it['counts'] = cnt
        if year and it.get('date_orig'):
            dm = re.match(r'^(\d+)/(\d+)$', it['date_orig'])
            if dm:
                it['date'] = f'{year}-{int(dm.group(1)):02d}-{int(dm.group(2)):02d}'
        pr = it.pop('printed', None)
        if pr:                                            # 点検④：印字された賛成・反対の人数と、読んだ記号の数
            for k in ('賛成', '反対'):
                if pr[k].isdigit() and int(pr[k]) != cnt.get(k, 0):
                    it['check'] = (it['check'] + '／' if it['check'] else '') + f'印字の{k}{pr[k]}と読んだ記号の数{cnt.get(k, 0)}が違う'
    if chair_seat is None:                                # 記号「議」で議長の列を示す資料（三重県議会）
        seats = {int(k) for it in items for k, v in it.get('votes', {}).items() if v['std'] == '議長'}
        if len(seats) == 1:
            chair_seat = seats.pop()
    return chair_seat


def main():
    cfg = json.load(open(sys.argv[1], encoding='utf-8'))
    man = [l.lstrip('\ufeff').rstrip('\n').split('\t') for l in open(cfg['manifest'], encoding='utf-8') if l.strip()]
    sessions, fails, seen_labels = [], [], {}
    for label_raw, page_url, url, fn, sha, size in man:
        if cfg.get('only') and not re.search(cfg['only'], label_raw):
            continue                                       # 議員別賛否の資料でないPDF（質問通告者の一覧 など）は対象外
        for pat, rep in cfg.get('label_sub', []):
            label_raw = re.sub(pat, rep, label_raw)
        if cfg.get('unsupported') and re.search(cfg['unsupported'], label_raw):
            fails.append((label_raw, fn, '取り込まず：' + cfg.get('unsupported_note', 'この設定では読めない形')))
            continue
        label = re.sub(r'(議決結果|議決結果一覧)$', '', label_raw).strip().translate(str.maketrans('０１２３４５６７８９', '0123456789'))
        if fn in cfg.get('skip_files', {}):                # 同じ会期の別版など、取り込まないファイル（理由は設定に書き report に出す）
            fails.append((label, fn, '取り込まず：' + cfg['skip_files'][fn]))
            continue
        fix = cfg.get('label_by_file', {}).get(fn)          # 手で集めた一覧の会期名の取り違え（公開ページ・PDFの見出しで確かめたもの）
        if fix:
            label = fix['label']
        path = os.path.join(cfg['pdf_dir'], fn.split('#')[0]) + (('#' + '#'.join(fn.split('#')[1:])) if '#' in fn else '')
        try:
            members, items, chair, problems, notes = (parse_html_nagoya if cfg.get('type') == 'nagoya_html' else parse_pdf_shitara if cfg.get('type') == 'shitara' else parse_pdf_taketoyo if cfg.get('type') == 'taketoyo' else parse_pdf_toin if cfg.get('type') == 'toin' else parse_pdf_meiwa if cfg.get('type') == 'meiwa' else parse_pdf_dayori if cfg.get('type') == 'dayori' else parse_pdf_hekinan if cfg.get('type') == 'hekinan' else parse_pdf_ise if cfg.get('type') == 'ise' else parse_pdf_owase if cfg.get('type') == 'owase' else parse_pdf_tokoname if cfg.get('type') == 'tokoname' else parse_pdf_flex if cfg.get('flex') else parse_pdf)(path, cfg)
        except Exception as e:
            fails.append((label, fn, f'例外 {e}'))
            continue
        if members is None and items and all('votes' not in it for it in items):
            members = []                                   # 結果だけの会期
        if members is None or not items:
            fails.append((label, fn, '取り込まず：' + '; '.join(problems)[:200]))
            continue
        cells_all = [v for it in items for v in it.get('votes', {}).values() if v['orig']]
        bad_cells = [v for v in cells_all if v['std'] is None and v['orig'] not in cfg['legend'] and v['orig'] not in DASH and v['orig'] != '☓']
        if cells_all and len(bad_cells) > 0.2 * len(cells_all):
            fails.append((label, fn, '取り込まず：記号の読み取り結果が崩れている（フォントの文字化け。画像として読む作業になる）'))
            continue
        if cfg.get('title_keys'):                          # 件名は表の外の「番号 ＝ 件名」の行にある（一宮市）
            kt, kn, ktxt = key_titles(path)
            for pat, sym, std in cfg.get('legend_from_text', []):   # 記号の意味が号ごとに違う（一宮市の「-」＝欠席／棄権／表決がなかったもの）。その号の注記にある意味だけを付ける
                if re.search(pat, ktxt):
                    for it in items:
                        for v in it.get('votes', {}).values():
                            if v['orig'] == sym:
                                v['std'] = std
            for it in items:
                hit = kt.get(kn(it['no']))
                if kn(it['title']) == kn(it['no']):
                    it['title'] = ''                         # 番号の欄だけの表（件名の欄が無い）
                if hit and not it['title']:
                    it['title'] = hit[0]
                    if hit[1] and not it['result_orig']:
                        it['result_orig'] = hit[1]
                elif not hit:
                    it['check'] = (it.get('check') + '／' if it.get('check') else '') + '番号に対応する件名の行が資料に見つからない'
        chair_seat = finish(members, items, chair, era_year(label))
        for p in problems:
            fails.append((label, fn, p))
        for it in items:
            if 'votes' not in it:
                continue
            ro = it['result_orig'] or ''
            if '全会一致' in ro and (it['counts'].get('反対') or [v for v in it['votes'].values() if v['orig'] in ('×', '☓')]):
                it['check'] = '結果が全会一致だが賛成でない記号がある'
            odd = [v['orig'] for v in it['votes'].values() if v['orig'] and v['std'] is None and len(v['orig']) >= 3]
            if odd:
                it['check'] = (it['check'] + '／' if it['check'] else '') + f'記号のマスに文字（{"・".join(odd[:3])}）が入っている。統一語は付けず資料のまま'
            if any(v['orig'] == '徐' for v in it['votes'].values()):
                it['check'] = (it['check'] + '／' if it['check'] else '') + '記号「徐」（凡例に無い。「除」の誤記の可能性があるが資料のとおり。統一語は付けない）'
        sess = {
            'label': label, 'year': era_year(label),
            'source': {'file': fn, 'format': cfg.get('format', 'cell-pdf-table'), 'sha256': sha, 'kind': cfg.get('kind', '議決結果（議員別賛否つき）'),
                       'fetched_at': cfg['fetched_at'], 'page_url': page_url, 'url': url},
            'chair_seats': sorted({int(k) for it in items for k, v in it.get('votes', {}).items() if v['std'] == '議長'}), 'notes': notes + ([fix['note']] if fix else []) + ([cfg['notes_by_file'][fn]] if fn in cfg.get('notes_by_file', {}) else []),
            'members': members, 'items': [{k: v for k, v in it.items() if k != 'page'} for it in items],
        }
        seen_labels[label] = seen_labels.get(label, 0) + 1
        dm = re.search(r'[（(]([^）)]*採決)[）)]', label)             # 「第4回定例会（平成31年1月16日採決）」は採決日で並べる
        sessions.append(((era_year(dm.group(1)) if dm and era_year(dm.group(1)) else era_year(label)) or 0,
                         month_of(dm.group(1)) if dm else month_of(label), sess))
    if cfg.get('merge_same_label'):
        merged = {}
        out_s = []
        for y_, m_, ss_ in sessions:
            nm = [m['name'] for m in ss_['members']]
            key = (ss_['label'], tuple(sorted(nm)))              # 氏名の並びが違っても、同じ氏名の組なら同じ会期の続きの表
            if key in merged:
                tgt = merged[key][2]
                seat_of = {m['name']: str(m['seat']) for m in tgt['members']}
                src_name = {str(m['seat']): m['name'] for m in ss_['members']}
                for it in ss_['items']:
                    it = dict(it)
                    if 'votes' in it:
                        it['votes'] = {seat_of[src_name[k]]: v for k, v in it['votes'].items()}
                    if it['no'].isdigit():                         # 議案番号のある表（弥富）は番号を保つ。順番号だけのものは通し番号にする
                        it['no'] = str(len(tgt['items']) + 1)
                    tgt['items'].append(it)
            else:
                merged[key] = (y_, m_, ss_)
                out_s.append(merged[key])
        sessions = out_s
        cnt_l = {}
        for y_, m_, ss_ in sessions:                                   # 同じ会期名で議員の組が違う表は、別の表として会期名に印を付ける
            cnt_l[ss_['label']] = cnt_l.get(ss_['label'], 0) + 1
            if cnt_l[ss_['label']] > 1:
                ss_['label'] += f"（表{cnt_l[ss_['label']]}・議員の組が違う別の表）"
    sessions.sort(key=lambda x: (x[0], x[1]))
    out = {'area_code': cfg['area_code'], 'council': cfg['council'], 'schema': 'giketsu-v0-draft',
           'granularity': cfg.get('granularity', '全議案の議員別賛否'), 'roster_verified': False,
           'legend_note': cfg.get('legend_note', ''), 'sessions': [s for _, _, s in sessions]}
    os.makedirs(os.path.dirname(cfg['out']), exist_ok=True)
    json.dump(out, open(cfg['out'], 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    report(out, fails, seen_labels, cfg)


def report(out, fails, seen_labels, cfg):
    L = []
    ss = out['sessions']
    n_items = sum(len(s['items']) for s in ss)
    L.append(f"{out['council']}：会期 {len(ss)}・議案 {n_items}（取り込まなかったPDFと問題 {len(fails)} 件）")
    bad1 = [s['label'] for s in ss if any(k not in {str(m['seat']) for m in s['members']} for it in s['items'] for k in it.get('votes', {}))]
    L.append(f'点検① 賛否のキーが議席番号に無い会期: {bad1}')
    bad2 = [s['label'] for s in ss if any(len(it['votes']) != len(s['members']) for it in s['items'] if 'votes' in it)]
    L.append(f'点検② 列の数が名簿と違う会期: {bad2}')
    empty = [(s['label'], it['no'], it['title']) for s in ss for it in s['items'] if len(it['title']) < 3]
    L.append(f'点検③ 件名が短い・空: {empty[:10]}（{len(empty)}件）')
    chars = {}
    blanks = {}
    for s in ss:
        for it in s['items']:
            for v in it.get('votes', {}).values():
                chars[v['orig']] = chars.get(v['orig'], 0) + 1
                if v['orig'] is None:
                    blanks[s['label']] = blanks.get(s['label'], 0) + 1
    L.append('点検⑥ 記号の字形（orig: 件数）: ' + json.dumps(chars, ensure_ascii=False))
    unk = {k: c for k, c in chars.items() if k is not None and k not in SYM and k not in cfg['legend'] and k not in DASH and k != '☓'}
    L.append(f'点検⑥ 凡例に無い記号: {unk}')
    L.append('空欄のマスが多い会期（上位）: ' + json.dumps(sorted(blanks.items(), key=lambda x: -x[1])[:8], ensure_ascii=False))
    res = {}
    for s in ss:
        for it in s['items']:
            res[it['result_orig']] = res.get(it['result_orig'], 0) + 1
    L.append('点検⑦ 結果の語（件数の多い順）: ' + json.dumps(sorted(res.items(), key=lambda x: -(x[1]))[:30], ensure_ascii=False))
    ck = [(s['label'], it['no'], it['check']) for s in ss for it in s['items'] if it['check']]
    L.append(f'整合の注意: {ck[:10]}（{len(ck)}件）')
    nochair = [s['label'] for s in ss if s['members'] and not s['chair_seats']]
    L.append(f'議長の列を注記から決められなかった会期: {nochair}')
    L.append('--- 取り込まなかったPDF・問題 ---')
    for f in fails:
        L.append('  ' + ' | '.join(f))
    txt = '\n'.join(L)
    open(cfg['report'], 'w', encoding='utf-8').write(txt)


if __name__ == '__main__':
    main()
