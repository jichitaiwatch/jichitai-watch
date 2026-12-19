"""「議案が行・議員が列」の賛否の表（罫線あり・文字のPDF）を取り込む汎用の部品（2026-12-03。手で保存した愛知の議会用）。

議会ごとの違いは設定（scripts/giketsu/cfg/rowtable_<area_code>.json）に書く：
  area_code, council, pdf_dir, out, fetched_at, kind, granularity, legend_note
  files: 使うファイル名の正規表現（省略時はフォルダの全PDF）
  label_re: 会期名をPDFの文字から取る正規表現（グループ1が会期名。省略時は下の既定）
  label_by_file: {ファイル名: 会期名}（PDFに会期名が無いとき。根拠を設定の note に書く）
表の読み方：
  - 見出しの行＝氏名らしいセル（2〜7字の漢字・かな）が min_members 個以上並ぶ行。氏名の列はその行で決める。
  - 見出しの行より上の行は会派名（結合したセルは右へ引き継ぐ）。
  - 議案の行＝氏名の列に記号がある行。番号・件名・結果は氏名の列より左のセルから取る：
    番号＝「第N号」「N」の形のセル（左の区分のセル「議案」「請願」は下へ引き継ぎ、番号の前に付ける）、
    結果＝結果の語（可決・否決・採択・不採択・認定・同意・承認など）のセル、件名＝残りの最も長いセル。
  - 凡例：PDFの文字の「○＝賛成・認定」「×は反対」の形の組から作る。統一語は 賛成・反対・欠席・退席・棄権・除斥・議長 だけ。
    「賛成・認定」のように並ぶときは最初の語を使う。採・不・趣（採択・不採択・趣旨採択）など統一語に無いものは記号のまま。
  - 印字の賛成・反対の人数の欄（見出しが「賛成」「反対」）があれば、記号の数と照合して check に書く。
使い方（リポジトリ直下）: python -X utf8 -I scripts\\giketsu\\rowtable_build.py <area_code>
"""
import glob
import hashlib
import json
import os
import re
import sys
import unicodedata

import pdfplumber

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
STD = ('賛成', '反対', '欠席', '退席', '棄権', '除斥', '議長')
RESULT = re.compile(r'^(原案)?(可決|否決|採択|不採択|趣旨採択|認定|不認定|同意|不同意|承認|不承認|異議なし|異議ない|適任|修正可決|継続審査|一部採択)(?![第0-9０-９])')
LABEL_RE = r'((?:令和|平成)\s*[0-9０-９元]+\s*年度?\s*(?:第\s*[0-9０-９]+\s*回\s*)?(?:[0-9０-９]+\s*月\s*)?(?:定例会|臨時会))'
ERA = {'平成': 1988, '令和': 2018}


def clean(s):
    return re.sub('[\U000E0100-\U000E01EF︀-️]', '', (s or '').replace('\n', '')).strip()


def ns(s):
    return re.sub(r'\s+', '', clean(s))


def nfkc(s):
    return unicodedata.normalize('NFKC', s or '')


def is_name(s):
    return bool(re.fullmatch(r'[぀-ヿ㐀-鿿豈-﫿々ヶ・]{2,9}', s)) and not RESULT.match(s) and not re.search('議員名|議案名|件名|名等|会派', s) and s not in ('議案', '請願', '陳情', '発議', '審議結果', '会派名', '議員名', '議案名', '件名', '結果', '賛成', '反対')


def legend_of(text):
    lg = {}
    for m in re.finditer(r'([○〇◯◦×✕●△▲□◎－―\-ー／/欠退棄除議採不趣賛反])\s*[＝=は:：…]+\s*([^\s・、，,。○〇◯×✕●△▲□◎]+)', text):
        word = m.group(2)
        std = next((w for w in STD if word.startswith(w)), None)
        k = m.group(1).replace('〇', '○').replace('◯', '○').replace('◦', '○')   # 刈谷市183・184号：凡例の文字の層は「◦」、紙面と表のマスは「○」（画像で確かめた）
        lg[k] = (word, std)
    if re.search(r'議長[^。\n]{0,6}((採決|議決|表決)に(は)?加わ|賛否を表して(い)?ません)', text):   # 知多市「議長のため賛否を表していません」
        lg.setdefault('議長', ('議長', '議長'))
    return lg


def era_year(s):
    m = re.search(r'(平成|令和)\s*([0-9０-９]+|元)\s*年', s)
    if not m:
        return None
    n = nfkc(m.group(2))
    return ERA[m.group(1)] + (1 if n == '元' else int(n))


def vote(c, lg):
    o = ns(c)
    if not o:
        return {'orig': None, 'std': None}
    k = o.replace('〇', '○').replace('◯', '○').replace('╳', '×')   # 字形の違う×（刈谷市）
    if len(k) == 2 and k[0] in '、，,' and k[1] in lg:            # 件名の欄の「、」がはみ出たマス（岡崎市「、○」）
        return {'orig': o, 'std': lg[k[1]][1], 'spill': True}
    if k in lg:
        return {'orig': o, 'std': lg[k][1]}
    if re.search(r'議長.{0,6}(採決|議決|表決)に(は)?加わ', o):    # マスに注記が書かれた議長の列（刈谷市）
        return {'orig': o, 'std': '議長'}
    if '議長' in o or ('議' in o and '長' in o):
        return {'orig': o, 'std': '議長' if '議長' in lg else None}
    if o in STD:
        return {'orig': o, 'std': o}
    return {'orig': o, 'std': None}


def row_title(page, row, first, res):
    """件名を、行の高さの範囲にある字から直接読む（刈谷市 第158号〜：表の枠の読み取りが左の罫線より右にずれ、枠の外の件名の字が落ちる）。
    右端は最初の議員の列の左、結果の語（可決など）のマスの字は除く。横の隣に字が無い字（縦書きの「令和7年度」などのくくり）は除く。"""
    cells = row.cells
    if first >= len(cells) or not cells[first]:
        return None
    top, bot, xr = cells[first][1], cells[first][3], cells[first][0]     # 行の高さは議員の列のマス（縦に結合したマスで行の枠が広がるため）
    resbox = next((c for c in cells[:first] if c and res and ns(''.join(ch['text'] for ch in page.chars
                   if c[0] <= (ch['x0'] + ch['x1']) / 2 <= c[2] and c[1] <= (ch['top'] + ch['bottom']) / 2 <= c[3])) == res), None)
    chs = [ch for ch in page.chars if top <= (ch['top'] + ch['bottom']) / 2 <= bot and (ch['x0'] + ch['x1']) / 2 < xr
           and not (resbox and resbox[0] <= (ch['x0'] + ch['x1']) / 2 <= resbox[2]) and ch['text'].strip()]
    keep = [c for c in chs if any(d is not c and abs(d['top'] - c['top']) < 2 and abs(d['x0'] - c['x0']) < 1.7 * (c['x1'] - c['x0']) for d in chs)]
    lines = {}
    for c in sorted(keep, key=lambda c: (c['top'], c['x0'])):
        k = next((k for k in lines if abs(k - c['top']) < 2), c['top'])
        lines.setdefault(k, []).append(c)
    out = []
    for _, v in sorted(lines.items()):
        v = sorted(v, key=lambda c: c['x0'])
        runs = [[v[0]]]
        for a2, b2 in zip(v, v[1:]):              # 字の間が空いたら別のかたまり（罫線の向こうの縦書きのくくり「令和7年度」の字）
            if b2['x0'] - a2['x1'] > 0.6 * (a2['x1'] - a2['x0']):
                runs.append([])
            runs[-1].append(b2)
        if len(runs) > 1 and len(runs[0]) <= 2:
            runs = runs[1:]
        out.append(''.join(c['text'] for r in runs for c in r))
    txt = ''.join(out)
    return clean(txt) or None


def read_pdf(path, cfg):
    tables, problems = [], []
    with pdfplumber.open(path) as pdf:
        text = '\n'.join(pg.extract_text() or '' for pg in pdf.pages)
        lg = legend_of(text)
        cm = re.search(r'議長[（(]\s*([^）)]+?)\s*(議員)?[）)]\s*は[、,]?\s*(採決|議決|表決)に(は)?加わ', text)
        chair_name = re.sub(r'\s+', '', cm.group(1)) if cm else None
        titles = {}
        for l in text.split('\n'):
            m = re.match(r'^\s*(\S{0,8}第\s*[0-9０-９]+\s*号)\s+(\S.{3,})$', l)
            if m and not re.search(r'[〇○×]\s[〇○×]', m.group(2)):
                titles.setdefault(nfkc(re.sub(r'\s', '', m.group(1))), m.group(2).strip())
        lg_all = {} if cfg.get('legend_page') else lg
        for pi, page in enumerate(pdf.pages):
            ptext = page.extract_text() or ''
            if cfg.get('legend_page'):          # 凡例は表のあるページの文だけから読む（愛西市：PDF全体だと「議：午前10時から開催します」などを拾う）
                lg = legend_of(ptext)
                for sym, word in re.findall(r'「(\S)」は(議長|退席|欠席)', ptext):   # 「議」は議長のため、「－」は退席したため（愛西市）
                    lg[sym] = (word, word)
                fixed = (cfg.get('legend_by_file') or {}).get(os.path.basename(path))
                if fixed:                       # 文字の層の凡例が縦書きの字と混ざって読めない号。画像で確かめた凡例（設定の note に根拠）
                    lg.update({k: (v, v) for k, v in fixed.items()})
            abbr = dict(re.findall(r'「(\S)」は(可決|否決|不採択|採択|認定|不認定|同意|承認|適任)', nfkc(ptext)))  # 「可」は可決（愛西市。ページの注記）
            for tbo in page.find_tables():
                t = tbo.extract()
                if not t or len(t[0]) < cfg.get('min_members', 8):
                    continue
                width = max(len(r) for r in t)
                t = [list(r) + [None] * (width - len(r)) for r in t]
                cnts = [sum(1 for c in r if is_name(ns(c))) for r in t[:6]]
                if not cnts or max(cnts) < cfg.get('min_members', 8):
                    continue
                hi = cnts.index(max(cnts))                 # 氏名の行＝名前らしいセルが最も多い行（上の会派名の行は結合セルで少ない）
                head = [ns(c) for c in t[hi]]
                mcols = [j for j, c in enumerate(head) if is_name(c) and j >= min(j2 for j2, c2 in enumerate(head) if is_name(c2))]
                first = mcols[0]
                ycol = next((j for j, c in enumerate(head) if c == '賛成' and j < first), None)
                ncol = next((j for j, c in enumerate(head) if c == '反対' and j < first), None)
                groups = {}
                if hi > 0:
                    g = None
                    for j in range(first, width):
                        v = ns(t[hi - 1][j])
                        if v:
                            g = v
                        groups[j] = g
                if cfg.get('no_groups'):
                    groups = {}                            # 会派名のセルが字ごとに割れている（尾張旭市）：会派は付けない
                members = [{'seat': k + 1, 'name': head[j], 'group': groups.get(j) if groups.get(j) not in (None, '会派名') else None, 'vacant': False}
                           for k, j in enumerate(mcols)]
                items, cat, chair = [], '', {}
                use_chars = cfg.get('title_from_chars') and re.search(cfg['title_from_chars'], os.path.basename(path))
                for ri, r in enumerate(t[hi + 1:], hi + 1):
                    left = [ns(c) for c in r[:first]]
                    syms = [ns(r[j]) for j in mcols]
                    if left and left[0] in ('議案', '請願', '陳情', '発議', '意見書', '決議', '報告', '認定', '同意', '諮問', '議員提出議案'):
                        cat = left[0]
                    no = next((c for c in left if re.fullmatch(r'(議案|請願|陳情|発議|認定|同意)?第?[0-9０-９]+号?', c)
                               or re.fullmatch(r'\D{1,8}第[0-9０-９]+号', c)), '')     # 「議案会第５号」（議員提出の議案）
                    if not any(syms):
                        if no:
                            problems.append(f'p{pi + 1}: {no} の行に記号が読めない（表のセルに記号が入っていない）')
                        continue
                    if no and not re.match(r'(議案|請願|陳情|発議|認定|同意)', no) and cat:
                        no = cat + (no if no.startswith('第') else '第' + no + '号')
                    res = next((c for c in left if RESULT.match(c)), None)
                    mark = None
                    if res is None and cfg.get('result_marks'):     # 結果の欄が1字（「可」）。ページの注記に意味があれば語にし、無ければ字のまま
                        mark = next((c for c in left if re.fullmatch(cfg['result_marks'], c)), None)
                        res = abbr.get(mark, mark) if mark else None
                    rest = [clean(r[j]) for j in range(first) if ns(r[j]) and ns(r[j]) not in (no, res, cat, mark) and not ns(r[j]).isdigit()
                            and j not in (ycol, ncol)]
                    title = max(rest, key=len) if rest else ''
                    if use_chars:
                        title = row_title(page, tbo.rows[ri], first, res) or title
                    votes = {}
                    for k, j in enumerate(mcols):
                        v = vote(r[j], lg)
                        if chair_name and head[j] == chair_name and v['orig'] in ('－', '―', '-', '−', 'ー', '／', '/'):
                            v['std'] = '議長'                 # 注記「議長（氏名議員）は採決に加わりません」の氏名の列
                        if v['std'] == '議長':
                            chair[k] = v['orig']
                        elif v['orig'] is None and k in chair:
                            v = {'orig': chair[k], 'std': '議長'}
                        votes[str(k + 1)] = v
                    cnt = {}
                    for v in votes.values():
                        if v['std']:
                            cnt[v['std']] = cnt.get(v['std'], 0) + 1
                    if (not title or title == res or re.fullmatch(r'\S{0,8}第[0-9０-９]+号|市長|提出', title)) and titles.get(nfkc(no)):
                        title = titles[nfkc(no)]                # 件名は表の外の「認定第１号 件名」の行（尾張旭市）
                    elif re.fullmatch(r'\S{0,8}第[0-9０-９]+号|市長|提出', title or ''):
                        title = ''
                    it = {'no': nfkc(no), 'title': title, 'result_orig': res, 'check': None, 'counts': cnt, 'votes': votes}
                    if mark:
                        it['result_mark_orig'] = mark
                        if mark not in abbr:
                            it['check'] = f'結果の欄の字「{mark}」の意味がページに書かれていない（字のまま）'
                    if ycol is not None and ncol is not None:
                        py, pn = nfkc(ns(r[ycol])), nfkc(ns(r[ncol]))
                        if py.isdigit() and pn.isdigit() and (int(py), int(pn)) != (cnt.get('賛成', 0), cnt.get('反対', 0)):
                            it['check'] = f'印字の賛成{py}・反対{pn}と記号の数が合わない'
                    if any(v.pop('spill', None) for v in votes.values()):
                        it['check'] = (it['check'] + '／' if it['check'] else '') + '件名の欄の「、」が記号のマスに入っている（記号は読み、元の文字は orig に残した）'
                    if not no:
                        it['check'] = (it['check'] + '／' if it['check'] else '') + '議案番号が表に無い'
                    items.append(it)
                dbl = [v['orig'] for it in items for v in it['votes'].values() if v['orig'] and len(re.findall(r'[○〇◯×✕●]', v['orig'])) >= 2]
                if dbl:                                        # 1マスに記号が2つ＝列の区切りを読めていない（岡崎市217号）。表ごと取り込まない
                    problems.append(f'p{pi + 1}: 1つのマスに記号が2つ入る（{"・".join(dbl[:4])}）。列を読めていないため、この表は取り込まず')
                    continue
                if items:
                    tables.append((members, items, pi + 1))
                    if cfg.get('legend_page'):
                        lg_all.update(lg)
    return tables, problems, (lg_all if cfg.get('legend_page') else lg), text


PASS = ('可決', '認定', '同意', '承認', '採択', '適任')
FAIL = ('否決', '不採択', '不認定', '不同意', '不承認')


def load_transcribed(cfg, pdf_dir, done, report):
    """表の字と記号が図形で描かれ文字の層が無い号を、画像を目で読んで書き写した TSV（設定 transcribed_dir。愛西市 2026-12-05）。
    1つの TSV＝1会期の表。#map は記号→統一語（統一語に無い語は std を付けない）、#result_map は結果の欄の字→語（ページの注記にある字だけ。
    無い字は字のまま check に書く）。#groups・#members は表の左からの並び。"""
    out = []
    for p in sorted(glob.glob(os.path.join(ROOT, cfg['transcribed_dir'], '*.tsv'))):
        meta, rows = {}, []
        for l in open(p, encoding='utf-8').read().splitlines():
            c = l.split('\t')
            if l.startswith('#'):
                meta[c[0][1:]] = c[1:]
            elif l.strip() and c[0] != '番号':
                rows.append(c)
        fn = meta['file'][0]
        rel = os.path.relpath(p, ROOT).replace('\\', '/')
        if fn in done:
            report.append(f'書き写しを使わず：文字の層から表を読めた号\t{fn}\t{rel}')
            continue
        smap = dict(kv.split('=', 1) for kv in meta['map'])
        rmap = dict(kv.split('=', 1) for kv in meta.get('result_map', []) if kv)
        names, groups = meta['members'], meta['groups']
        assert len(names) == len(groups), p
        members = [{'seat': k + 1, 'name': n, 'group': g or None, 'vacant': False} for k, (n, g) in enumerate(zip(names, groups))]
        items = []
        for c in rows:
            no, title, mark, syms = c[0], c[1], c[2], c[3:]
            assert len(syms) == len(names), (p, title)
            votes, cnt = {}, {}
            for k, s in enumerate(syms):
                std = smap.get(s)
                std = std if std in STD else None
                votes[str(k + 1)] = {'orig': s or None, 'std': std}
                if std:
                    cnt[std] = cnt.get(std, 0) + 1
            res = rmap.get(mark, mark)
            it = {'no': nfkc(no), 'title': title, 'result_orig': res, 'result_mark_orig': mark, 'check': None, 'counts': cnt, 'votes': votes}
            chk = []
            if mark not in rmap:
                chk.append(f'結果の欄の字「{mark}」の意味がページに書かれていない（字のまま）')
            y, n = cnt.get('賛成', 0), cnt.get('反対', 0)
            if (res in PASS and y <= n) or (res in FAIL and y > n):
                chk.append(f'結果「{res}」と記号の数（賛成{y}・反対{n}）が合わない')
            if not no:
                chk.append('議案番号が表に無い')
            it['check'] = '／'.join(chk) or None
            items.append(it)
        path = os.path.join(pdf_dir, fn)
        sha = hashlib.sha256(open(path, 'rb').read()).hexdigest()
        label = meta['label'][0]
        out.append({'label': label, 'year': era_year(label),
                    'source': {'file': fn, 'format': 'pdf-image-transcribed', 'sha256': sha, 'kind': cfg['kind'], 'fetched_at': cfg['fetched_at'],
                               'page_url': cfg.get('page_url'), 'url': (cfg.get('url_by_file') or {}).get(fn), 'page': int(meta['page'][0]),
                               'transcription': rel},
                    'chair_seats': sorted({int(k) for it in items for k, v in it['votes'].items() if v['std'] == '議長'}),
                    'notes': ['凡例（資料の文）：' + meta['legend'][0], '表の字と記号が図形で描かれ文字の層が無いため、画像を目で読んで書き写した'],
                    'members': members, 'items': items})
        report.append(f'画像を目で読んで書き写したものを使った（p{meta["page"][0]}）\t{label}\t{fn}\t{rel}')
    return out


def main():
    area = sys.argv[1]
    cfg = json.load(open(os.path.join(ROOT, 'scripts', 'giketsu', 'cfg', f'rowtable_{area}.json'), encoding='utf-8'))
    pdf_dir = os.path.join(ROOT, cfg['pdf_dir'])
    files = sorted(f for f in os.listdir(pdf_dir) if f.lower().endswith('.pdf') and re.search(cfg.get('files', '.'), f))
    sessions, report = [], []
    for fn in files:
        path = os.path.join(pdf_dir, fn)
        try:
            tables, problems, lg, text = read_pdf(path, cfg)
        except Exception as e:
            report.append(f'取り込まず：PDFが開けない（{e}）\t{fn}')
            continue
        for pr in problems:
            report.append(f'取り込まず：{pr}\t{fn}')
        if not tables:
            report.append(f'議員別の表が見つからない\t{fn}')
            continue
        label = (cfg.get('label_by_file') or {}).get(fn)
        if not label:
            m = re.search(cfg.get('label_re', LABEL_RE), text)
            label = re.sub(r'\s+', '', nfkc(m.group(1))) if m else None
        if not label and cfg.get('label_cover'):
            # 表紙の「2023.11.1」（発行日）と「第3回定例会【９月】」（東栄町）。会期は発行より前なので、会期の月が発行の月より後なら前の年。
            tn = nfkc(text[:600])
            d = re.search(r'(20\d\d)\s*\.\s*(\d{1,2})\s*\.\s*(\d{1,2})', tn)
            s_ = re.search(r'第\s*(\d+)\s*回\s*(定例会|臨時会)\s*[【\[(（]\s*(\d{1,2})\s*月', tn)
            if d and s_:
                y, pm, sm = int(d.group(1)), int(d.group(2)), int(s_.group(3))
                y = y if sm <= pm else y - 1
                era = f'令和{y - 2018 if y > 2019 else "元"}年' if y >= 2019 else f'平成{y - 1988}年'
                label = f'{era}第{s_.group(1)}回{s_.group(2)}（{sm}月）'
        if not label:
            report.append(f'取り込まず：会期名がPDFに無い\t{fn}')
            continue
        members, items = tables[0][0], []
        bad = False
        for mem, its, pno in tables:
            if [m['name'] for m in mem] != [m['name'] for m in members]:
                report.append(f'表を取り込まず：同じPDFで議員の並びが違う表（p{pno}）\t{label}\t{fn}')
                bad = True
                continue
            if its == items[-len(its):]:                  # 同じ表が2ページに刷られている（刈谷市第158号 p2・p3）。2つ目は入れない
                report.append(f'同じ表の2つ目は入れず（p{pno}）\t{label}\t{fn}')
                continue
            items += its
        sha = hashlib.sha256(open(path, 'rb').read()).hexdigest()
        notes = ['凡例（資料の文）：' + '・'.join(f'{k}＝{v[0]}' for k, v in lg.items())] if lg else ['凡例の文が資料に見つからない（記号に統一語を付けていない）']
        sessions.append({'label': label, 'year': era_year(label),
                         'source': {'file': fn, 'format': 'cell-pdf-table', 'sha256': sha, 'kind': cfg['kind'], 'fetched_at': cfg['fetched_at'],
                                    'page_url': cfg.get('page_url'), 'url': (cfg.get('url_by_file') or {}).get(fn)},
                         'chair_seats': sorted({int(k) for it in items for k, v in it['votes'].items() if v['std'] == '議長'}),
                         'notes': notes, 'members': members, 'items': items})
    if cfg.get('transcribed_dir'):
        sessions += load_transcribed(cfg, pdf_dir, {s['source']['file'] for s in sessions}, report)
    sessions.sort(key=lambda s: (s['year'] or 0, s['label']))
    data = {'area_code': area, 'council': cfg['council'], 'schema': 'giketsu-v0-draft', 'granularity': cfg['granularity'],
            'roster_verified': False, 'legend_note': cfg['legend_note'], 'sessions': sessions}
    out = os.path.join(ROOT, cfg['out'])
    open(out, 'w', encoding='utf-8').write(json.dumps(data, ensure_ascii=False, indent=1) + '\n')
    rep = [f'{s["label"]}\t{s["source"]["file"]}\t{len(s["items"])}件\t議員{len(s["members"])}\tcheck{sum(1 for it in s["items"] if it["check"])}' for s in sessions] + [''] + report
    open(os.path.join(pdf_dir, '..', 'report.txt'), 'w', encoding='utf-8').write('\n'.join(rep) + '\n')
    print('\n'.join(rep))
    print('会期', len(sessions), '議案', sum(len(s['items']) for s in sessions))


if __name__ == '__main__':
    main()
