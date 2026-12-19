"""美浜町議会（234460）の議会だより「審議結果一覧表」（議員別の賛否・全議案）を取り込む（2026-12-07）。

資料：あいち・みはま議会だより（185〜188号。保存済みの4号）の議会報告のページ。「審議結果一覧表」の見出しと「令和8年 第3回 9月定例会」の下に表。
  列＝議案件名・付託委員会・審議結果・会派別の議員（見出しは会派の結合セル＋議員名が縦書きで1字ずつ縦に並ぶ）。罫線は表の外枠・行の区切りのみ。
読み方（罫線のない縦の区切りは、見出しの会派セルの矩形と議員名の欄の縦罫線から取る）：
  - 会派の矩形（塗り・高さ約25）の x 範囲が、その会派の議員の列。議員の列の境目は、矩形の下の縦罫線（17pt ごと）。
  - 行の区切りは、表の幅いっぱいの横罫線。件名は2行に折り返す。付託委員会・審議結果も同じ行の中。
  - 凡例の「※野田増男議長は採決に加わりません」で議長の列を決める（見つからない会期は議長の統一語なし）。
  - 「×」は凡例が「反対もしくは保留」で分けていないので統一語を付けない（D-25）。「〇」＝賛成、「欠」＝欠席、「退」＝退席。
  - 会期名は表の見出し「令和8年 第3回 9月定例会」から。
使い方（リポジトリ直下）: python -X utf8 -I scripts\\giketsu\\mihama_build.py
"""
import collections
import glob
import hashlib
import json
import os
import re
import sys

import pdfplumber

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from aichipref_build import nf, nsp  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CFG = json.load(open(os.path.join(ROOT, 'scripts', 'giketsu', 'cfg', 'mihama_234460.json'), encoding='utf-8'))
BASE = os.path.join(ROOT, CFG['dir'])
ERA = {'平成': 1988, '令和': 2018}
SYMS = '〇○×✕欠退-－ー−'
HEADLBL = re.compile(r'(令和|平成)\s*(元|\d+)\s*年\s*第\s*(\d+)\s*回\s*(?:(\d+)\s*月\s*)?(定例会|臨時会)')


def join_chars(cs):
    cs = sorted(cs, key=lambda c: (round(c['top'] / 3), c['x0']))
    return ''.join(c['text'] for c in cs if c['text'].strip())


def tables_of(pg):
    """ページの中の表（見出しの会派セルの矩形が同じ高さにそろうもの）を [{'top','bottom','groups':[(x0,x1)]}] で返す。"""
    gr = [r for r in pg.rects if 18 < r['bottom'] - r['top'] < 32 and r['x0'] > 250 and r.get('fill') and r['x1'] - r['x0'] < 200]
    by = collections.defaultdict(list)
    for r in gr:
        by[round(r['top'])].append(r)
    out = []
    for top, rs in by.items():
        if len(rs) >= 2:
            out.append({'top': top, 'bottom': round(max(r['bottom'] for r in rs)), 'groups': sorted((r['x0'], r['x1']) for r in rs)})
    return sorted(out, key=lambda t: t['top'])


def parse_table(pg, tb, hs, next_top):
    chars = pg.chars
    x_start, x_end = tb['groups'][0][0], tb['groups'][-1][1]
    # 議員の列の境目：見出しの下の縦罫線
    vs = sorted({round(e['x0']) for e in pg.edges if e['orientation'] == 'v' and tb['bottom'] - 2 <= e['top'] <= tb['bottom'] + 2 and x_start - 2 <= e['x0'] <= x_end + 2})
    if len(vs) < 3:
        return None, '議員の列の縦罫線が取れない'
    cols = list(zip(vs[:-1], vs[1:]))
    # 左の列の境目（付託委員会・審議結果）：見出しの上の帯の縦罫線
    lv = sorted({round(e['x0']) for e in pg.edges if e['orientation'] == 'v' and tb['top'] - 14 <= e['top'] <= tb['top'] + 2 and e['x0'] < x_start - 2 and e['x0'] > x_start - 120})
    if len(lv) < 2:
        return None, '付託委員会・審議結果の列の縦罫線が取れない'
    c_com, c_res = lv[-2], lv[-1]              # 付託委員会＝[c_com, c_res]・審議結果＝[c_res, x_start]
    # 行の区切り
    hb = sorted({round(e['top']) for e in pg.edges if e['orientation'] == 'h' and e['x1'] - e['x0'] > 150 and e['top'] > tb['bottom'] + 20 and (next_top is None or e['top'] < next_top)})
    if len(hb) < 2:
        return None, '行の横罫線が取れない'
    sym_tops = [c['top'] for c in chars if c['text'] in SYMS and x_start <= (c['x0'] + c['x1']) / 2 <= x_end and c['top'] > tb['bottom'] + 14]
    if not sym_tops:
        return None, '記号の行が無い'
    hdr_bottom = min(sym_tops) - 3                  # 議員名の欄の下端＝最初の記号の行の上
    names = []
    for (a, b) in cols:
        cs = [c for c in chars if a <= (c['x0'] + c['x1']) / 2 <= b and tb['bottom'] - 1 <= c['top'] <= hdr_bottom]
        names.append(join_chars(cs))
    if any(not n for n in names) or len(set(names)) != len(names):
        return None, f'議員名が読めない {names}'
    groups = []
    for (a, b) in cols:
        g = next((g for g in tb['groups'] if g[0] - 1 <= (a + b) / 2 <= g[1] + 1), None)
        gc = [c for c in chars if g and g[0] <= (c['x0'] + c['x1']) / 2 <= g[1] and tb['top'] <= c['top'] <= tb['bottom']]
        groups.append(join_chars(gc))
    left_x = collections.Counter(round(e['x0']) for e in pg.edges if e['orientation'] == 'h' and e['x1'] - e['x0'] > 150 and e['x0'] < c_com - 50 and hdr_bottom <= e['top'] <= hb[-1] + 1).most_common(1)[0][0] - 1     # 行の横罫線の左端の最頻値（件名の左の縦書きの欄より右）
    rows = []
    for top, bot in zip(hb[:-1], hb[1:]):
        if bot < hdr_bottom + 3:
            continue
        rc = [c for c in chars if top - 0.5 <= (c['top'] + c['bottom']) / 2 <= bot + 0.5]
        syms = []
        for (a, b) in cols:
            syms.append(join_chars([c for c in rc if a <= (c['x0'] + c['x1']) / 2 <= b]))
        if sum(1 for s in syms if s and all(ch in SYMS for ch in s)) < len(cols) * 0.6:
            continue                          # 記号の行でない
        tch = [c for c in rc if x_start - 10 > (c['x0'] + c['x1']) / 2 and (c['x0'] + c['x1']) / 2 > left_x and (c['x0'] + c['x1']) / 2 < c_com]
        title = tch
        com = join_chars([c for c in rc if c_com <= (c['x0'] + c['x1']) / 2 < c_res])
        res = join_chars([c for c in rc if c_res <= (c['x0'] + c['x1']) / 2 < x_start])
        rows.append({'title': title, 'committee': nf(com), 'res': nf(res), 'syms': [nf(s) for s in syms]})
    starts = collections.Counter(round(min(c['x0'] for c in r['title'])) for r in rows if r['title'])
    if starts:
        tx0 = starts.most_common(1)[0][0]           # 件名の書き出しの位置（最頻値）。それより左の文字は、件名の左の縦書きの欄（「町長提出議案」など）
        for r in rows:
            cs = [c for c in r['title'] if c['x0'] >= tx0 - 4]
            xs = collections.Counter(round(c['x0']) for c in cs)
            lab = [x for x, n in xs.items() if n >= 4 and x == min(xs) and len({round(c['top']) for c in cs if round(c['x0']) == x}) >= 4]
            if lab and len(rows) == 1:                  # 行が1つだけのとき、最頻値では縦書きの欄を外せない。同じ x に4字以上縦に並ぶ左端の列は縦書きの欄（「町長提出議案」など）
                cs = [c for c in cs if round(c['x0']) != lab[0]]
            t = nf(join_chars(cs))
            if len(rows) == 1 and t:                    # 行が1つだけで縦書きの欄の字が混じるとき：ページの文章にそのまま現れる最長の部分を件名とする（両端から字を外して探す）
                pt = nsp(pg.extract_text() or '')
                best = ''
                for i in range(len(t)):
                    for j in range(len(t), i + 4, -1):
                        if nsp(t[i:j]) in pt and j - i > len(best):
                            best = t[i:j]
                            break
                t = re.sub(r'^.{1,3}(?=令和\d+年度)', '', best or t)      # 年度の頭（「令和8年度…」）より前の字は縦書きの欄の残り
            r['title'] = t
    else:
        for r in rows:
            r['title'] = ''
    return {'names': [nf(n) for n in names], 'groups': [nf(g) for g in groups], 'rows': rows, 'bbox': (x_start, tb['top'], x_end, hb[-1])}, None


ERAL = {'H': ('平成', 1988), 'R': ('令和', 2018)}
CATS = ('議案', '報告', '同意', '承認', '発議', '請願', '陳情', '諮問', '選挙', '決議', '意見書', '認定', '発委', '議員提出', '委員会提出')


def era_label(code, n):
    nm, base = ERAL[code]
    return nm, base + n


def parse_date(t):
    m = re.fullmatch(r'([HR])(\d+)\.(\d+)\.(\d+)', nsp(t))
    if not m:
        return None, None
    nm, y = era_label(m.group(1), int(m.group(2)))
    return f'{y:04d}-{int(m.group(3)):02d}-{int(m.group(4)):02d}', nsp(t)


def parse_result_pdf(path, fn, report):
    """「議案及び結果一覧表」（議案番号・提出日・議決日・採決〔賛成・反対・退席の人数〕・議決・名称）の表を、会期ごとの議案の一覧にする。"""
    out = {}
    cur, last_d = None, {1: None, 2: None, 'res': None}
    with pdfplumber.open(path) as pdf:
        t0 = nf(pdf.pages[0].extract_text() or '')
        hm = re.search(r'(平成|令和)\s*(元|\d+)\s*年\s*議案及び結果一覧表\s*第\s*(\d+)\s*回\s*(定例会|臨時会)', t0)      # 古い年：見出しの行に会期名がある（「平成26年 議案及び結果一覧表 第2回定例会 ( 会期 26.6.3〜26.6.17 )」）
        fm = re.match(r'[HR](\d{2})(\d{2})', fn)
        if hm:
            yy = 1 if hm.group(2) == '元' else int(hm.group(2))
            nm = hm.group(1)
            cur = {'label': f'{nm}{hm.group(2)}年第{hm.group(3)}回{hm.group(4)}', 'year': (1988 if nm == '平成' else 2018) + yy, 'no': int(hm.group(3)), 'kind': hm.group(4), 'items': [],
                   'span': nsp(re.search(r'第\s*\d+\s*回.*?[)）]|第\s*\d+\s*回\S*', t0).group(0))}
            out[cur['label']] = cur
        elif re.search(r'(平成|令和)\s*(元|\d+)\s*年\s*議案及び結果一覧表', t0) and '会期' not in t0 and fm and 'teirei' in fn.lower():   # 第N回が書かれていない定例会の一覧（平成31年3月）：回の番号を推定せず、月で会期名を付ける
            m2 = re.search(r'(平成|令和)\s*(元|\d+)\s*年\s*議案及び結果一覧表', t0)
            yy = 1 if m2.group(2) == '元' else int(m2.group(2))
            cur = {'label': f'{m2.group(1)}{m2.group(2)}年{int(fm.group(2))}月定例会', 'year': (1988 if m2.group(1) == '平成' else 2018) + yy, 'no': 0, 'kind': '定例会', 'items': [],
                   'span': '（資料に会期の記載なし）'}
            out[cur['label']] = cur
        if cur is None:   # 会期の行が表の外（表と表のあいだ）にある年（平成29年）：1ページ目の文字から会期を取る
            sm0 = re.search(r'第(\d+)回(定例会|臨時会)\s*[(（]会期\s*([HR])\s*(\d+)\.(\d+)\.(\d+)[^)）]*[)）]', t0)
            if sm0:
                nm, y = era_label(sm0.group(3), int(sm0.group(4)))
                yy = '元' if (nm == '令和' and y == 2019) else str(y - ERAL[sm0.group(3)][1])
                cur = {'label': f'{nm}{yy}年第{sm0.group(1)}回{sm0.group(2)}', 'year': y, 'no': int(sm0.group(1)), 'kind': sm0.group(2), 'items': [],
                       'span': nsp(sm0.group(0))}
                out[cur['label']] = cur
        for pi, pg in enumerate(pdf.pages, 1):
            for tb in pg.extract_tables():
                for row in tb:
                    cells = [nf((c or '').replace(chr(10), '')).strip() for c in row]
                    if len(cells) < 7:
                        continue
                    c0 = nsp(cells[0])
                    if not c0 or c0 in ('議案番号', '') or '議案及び結果一覧表' in c0:
                        if cells[3] in ('賛成',) or '採決' in nsp(cells[3]):
                            pass
                        if not c0:
                            continue
                        if '議案及び結果一覧表' in c0 or c0 == '議案番号':
                            continue
                    if cells[0].startswith('※') and not any(cells[1:-1]):   # 脚注の行（欠席者・議長の表決の注）は議案にせず、会期の注にする
                        if cur is not None:
                            cur.setdefault('fn', []).append(nsp(cells[0]) + (nsp(cells[-1]) if cells[-1] != cells[0] else ''))
                        continue
                    sm = re.match(r'第(\d+)回(定例会|臨時会)\s*[(（]会期\s*([HR])\s*(\d+)\.(\d+)\.(\d+)', nf(cells[0]))
                    if sm and not any(cells[1:]):
                        nm, y = era_label(sm.group(3), int(sm.group(4)))
                        yy = '元' if (nm == '令和' and y == 2019) else str(y - ERAL[sm.group(3)][1])
                        cur = {'label': f'{nm}{yy}年第{sm.group(1)}回{sm.group(2)}', 'year': y, 'no': int(sm.group(1)), 'kind': sm.group(2), 'items': [],
                               'span': nsp(cells[0])}
                        out[cur['label']] = cur
                        last_d = {1: None, 2: None, 'res': None}
                        continue
                    if cur is None:
                        report.append(f'取り込まず：会期の行より前の行	{fn}	p{pi}	{cells[0][:20]}')
                        continue
                    n = len(cells)
                    title, res = cells[-1], cells[-2]
                    sub, dec = cells[1], cells[2]
                    if sub == '〃' and last_d[1]:
                        sub = last_d[1]
                    if dec == '〃' and last_d[2]:
                        dec = last_d[2]
                    last_d[1], last_d[2] = sub, dec
                    resolved = res
                    mark = None
                    if nsp(res) == '〃' and last_d['res']:
                        resolved, mark = last_d['res'], '〃'
                    elif res.strip():
                        last_d['res'] = res
                    pro, con, ret = nsp(cells[3]), nsp(cells[4]), (nsp(cells[5]) if n == 8 else '')
                    tally = {}
                    for k, v in (('賛成', pro), ('反対', con), ('退席', ret)):
                        if v.isdigit():
                            tally[k] = int(v)
                    d_iso, d_orig = parse_date(sub)
                    dd_iso, dd_orig = parse_date(dec)
                    it = {'no': c0, 'title': title, 'category': next((c for c in CATS if c0.startswith(c)), None), 'result_orig': (nsp(resolved) or None) if nsp(resolved) not in ('-', '－', '') else (nsp(resolved) or None),
                          'check': None}
                    if mark:
                        it['result_mark_orig'] = mark
                    if tally:
                        it['tally_orig'] = tally
                    if d_iso:
                        it['submitted'] = d_iso
                    if dd_iso:
                        it['date'] = dd_iso
                        it['date_orig'] = dd_orig
                    elif nsp(dec) not in ('-', '－', ''):
                        it['date_orig'] = nsp(dec)
                    if not it['title']:
                        it['check'] = '機械が件名を読めなかった'
                    cur['items'].append(it)
    return out


def main():
    man = {}
    for l in open(os.path.join(BASE, 'manifest_mihama.tsv'), encoding='utf-8').read().splitlines():
        p = l.split('\t')
        if len(p) >= 6:
            man[p[3].split('#')[0]] = p
    report, sessions = [], {}
    for path in sorted(p_ for p_ in glob.glob(os.path.join(BASE, 'pdf', '*.pdf')) if re.match(r'\d{3}20\d{4}', os.path.basename(p_))):      # 議会だより（号の番号3桁＋発行年月6桁の名前）。会議録などは対象外
        fn = os.path.basename(path)
        sha = hashlib.sha256(open(path, 'rb').read()).hexdigest()
        issue = re.search(r'(\d{3})', fn)
        with pdfplumber.open(path) as pdf:
            last_label = None
            for pi, pg in enumerate(pdf.pages, 1):
                tbs = tables_of(pg)
                if not tbs:
                    continue
                lines = pg.extract_text_lines()
                labels = []
                for ln in lines:
                    m = HEADLBL.search(nf(ln['text']))
                    if m and '審議' not in ln['text'] and ln['top'] > 0 and nsp(ln['text']) == nsp(m.group(0)):
                        labels.append((ln['top'], ln['x0'], m))
                legend = nf(' '.join(l['text'] for l in lines if '採決に加わ' in l['text'] or '議長' in l['text']))
                for ti, tb in enumerate(tbs):
                    nxt = tbs[ti + 1]['top'] if ti + 1 < len(tbs) else None
                    r, why = parse_table(pg, tb, labels, nxt)
                    if r is None:
                        report.append(f'取り込まず：{why}\t{fn}\tp{pi}')
                        continue
                    heads = [ln for ln in lines if '審議結果一覧表' in nf(ln['text']) and tb['top'] - 130 <= ln['top'] <= tb['top'] + 15]
                    cand = []
                    if heads:
                        h = heads[-1]
                        cand = [m for (t, x, m) in labels if h['top'] < t < h['top'] + 70 and abs(x - h['x0']) < 80]
                    if not cand:
                        report.append(f'取り込まず：表の見出し「審議結果一覧表」の下に会期名が取れない	{fn}	p{pi}')
                        continue
                    m = cand[0]
                    y = 1 if m.group(2) == '元' else int(m.group(2))
                    last_label = {'label': f'{m.group(1)}{m.group(2)}年第{m.group(3)}回{(m.group(4) + "月") if m.group(4) else ""}{m.group(5)}', 'year': ERA[m.group(1)] + y}
                    label = last_label['label']
                    s = sessions.get(label)
                    if s is None:
                        pm = man.get(fn)
                        s = sessions[label] = {'label': label, 'year': last_label['year'],
                                               'source': {'file': fn, 'format': 'text-pdf-table', 'sha256': sha, 'kind': f'あいち・みはま議会だより{issue.group(1) if issue else ""}号の「審議結果一覧表」',
                                                          'fetched_at': CFG['fetched_at'], 'page_url': None, 'url': None, 'pages': [pi]},
                                               'members': [], 'items': [], 'chair_seats': [], 'notes': []}
                    elif pi not in s['source']['pages']:
                        s['source']['pages'].append(pi)
                    names = r['names']
                    seat = {m['name']: m['seat'] for m in s['members']}
                    for n, g in zip(names, r['groups']):
                        if n not in seat:
                            seat[n] = len(seat) + 1
                            s['members'].append({'seat': seat[n], 'name': n, 'group': g or None, 'vacant': False})
                    cm = re.search(r'※\s*(\S+?)議長は', legend) or re.search(r'(\S{2,6})議長は採決', legend)
                    chair = nsp(cm.group(1)) if cm else None
                    chair_name = next((n for n in names if chair and nsp(n) == chair), None)
                    if chair_name and seat[chair_name] not in s['chair_seats']:
                        s['chair_seats'].append(seat[chair_name])
                    for row in r['rows']:
                        it = {'no': '', 'title': row['title'], 'category': None, 'committee_orig': row['committee'] or None,
                              'result_orig': row['res'] or None, 'check': None, 'votes': {}, 'counts': {}}
                        cnt = collections.Counter()
                        for n, sy in zip(names, row['syms']):
                            std = {'〇': '賛成', '○': '賛成', '欠': '欠席', '退': '退席'}.get(sy)
                            if sy in ('-', '－', 'ー', '−') and n == chair_name:
                                std = '議長'
                            it['votes'][str(seat[n])] = {'orig': sy, 'std': std}
                            cnt[std or sy] += 1
                        it['counts'] = dict(cnt)
                        if not it['title']:
                            it['check'] = '機械が件名を読めなかった'
                        if not chair_name and any(v['orig'] in ('-', '－', 'ー', '−') for v in it['votes'].values()):
                            it['check'] = (it['check'] + '／' if it['check'] else '') + '議長の列を凡例から決められなかった（「-」は統一語なし）'
                        s['items'].append(it)
    # 議案及び結果一覧表（令和元年・平成の会期の議案ごとの結果）を読み、議会だよりの賛否の表とつなぐ
    result_sessions = {}
    for path in sorted(glob.glob(os.path.join(BASE, 'pdf', '*.pdf'))):
        fn = os.path.basename(path)
        if re.match(r'\d{3}20\d{4}', fn):
            continue
        try:
            with pdfplumber.open(path) as pdf:
                t0 = nf(pdf.pages[0].extract_text() or '')
                npg = len(pdf.pages)
        except Exception as e:
            report.append(f'開けない	{fn}	{e}')
            continue
        if '議案及び結果一覧表' not in t0 or npg > 6:
            if '議案及び結果一覧表' in t0:
                report.append(f'取り込まず：ページ数が多い（議事録か）	{fn}	{npg}')
            continue
        sha = hashlib.sha256(open(path, 'rb').read()).hexdigest()
        got = parse_result_pdf(path, fn, report)
        if not got:
            report.append(f'取り込まず：会期の行が見つからない	{fn}')
        for label, rs in got.items():
            if label in result_sessions:
                prev = result_sessions[label]
                if prev['span'] != rs['span']:          # 資料の会期の行の回の番号が同じで会期の日付が違う（令和2年6月と9月の「第2回定例会」）：別の会期。回の番号は資料のまま、日付を会期名に添える
                    report.append(f'会期の行の回の番号が同じで日付が違う（別の会期として取り込み）	{label}	{prev["span"]}／{rs["span"]}	{prev["source"]["file"]}／{fn}')
                    rs['label'] = label = f'{label}（{rs["span"].split("(")[-1].rstrip(")").replace("会期", "")}）'
                    rs['note'] = f'資料の会期の行は「{rs["span"]}」。同じ年に同じ回の番号の会期が別のPDF（{prev["source"]["file"]}・{prev["span"]}）にもあり、日付が違うため別の会期とした（回の番号は資料のまま）。'
                else:
                    report.append(f'同じ会期が別のPDFにも載る（先を残す）	{label}	{prev["source"]["file"]}／{fn}')
                    continue
            rs['source'] = {'file': fn, 'format': 'text-pdf-table', 'sha256': sha, 'kind': '美浜町公表「議案及び結果一覧表」（議案番号・提出日・議決日・賛成反対退席の人数・議決・名称）',
                            'fetched_at': CFG['fetched_at'], 'page_url': None, 'url': None, 'span_orig': rs['span']}
            result_sessions[label] = rs
    merged = {}
    for label, rs in result_sessions.items():
        merged[label] = {'label': label, 'year': rs['year'], 'source': rs['source'], 'members': [], 'items': rs['items'], 'chair_seats': [],
                         'notes': ['議案及び結果一覧表。賛成・反対・退席は人数（議員別の賛否はこの資料に無い）。「〃」は直前の行と同じ（result_mark_orig に残した）。'] + ([rs['note']] if rs.get('note') else []) + (['資料の脚注：' + '／'.join(rs['fn'])] if rs.get('fn') else [])}
    for label, ds in sessions.items():
        key = re.sub(r'\d+月', '', label)
        base = merged.get(key)
        if base is None:
            ds['notes'].append('議会だよりの「審議結果一覧表」だけの会期（議案及び結果一覧表の資料に同じ会期が無い）。')
            merged[label] = ds
            continue
        # 同じ会期：結果一覧表の行に、議会だよりの議員別の賛否を付ける（件名が同じ行）
        norm = lambda t: re.sub(r'[()（）\s]', '', nf(t))   # noqa: E731
        by = {}
        for it in base['items']:
            by.setdefault(norm(it['title']), []).append(it)
        base['members'] = ds['members']
        base['chair_seats'] = ds['chair_seats']
        base['source']['votes_source'] = ds['source']
        base['notes'].append('議員別の賛否は議会だより（' + ds['source']['file'] + '）の「審議結果一覧表」から、件名が同じ行に付けた。')
        for it in ds['items']:
            hit = by.get(norm(it['title']))
            if hit:
                h = hit.pop(0)
                h['votes'], h['counts'], h['committee_orig'] = it['votes'], it['counts'], it['committee_orig']
                a_, b_ = nsp(it['result_orig'] or ''), nsp(h['result_orig'] or '')
                if a_ and b_ and a_ != b_ and a_ not in b_ and b_ not in a_:
                    h['check'] = f'結果の語が2つの資料で違う（結果一覧表：{h["result_orig"]}／議会だより：{it["result_orig"]}）'
            else:
                it['check'] = (it['check'] + '／' if it['check'] else '') + '議会だよりの行に対応する結果一覧表の行が無い（件名の突き合わせ）'
                base['items'].append(it)
    out_s = sorted(merged.values(), key=lambda s: (s['year'], int(re.search(r'第(\d+)回', s['label']).group(1)) if re.search(r'第(\d+)回', s['label']) else 0, s['label']), reverse=True)
    for s in out_s:
        s['chair_seats'].sort()
        if 'votes_source' in s['source'] or s['source'].get('span_orig'):
            continue
        s['notes'] = ['議会だよりの「審議結果一覧表」。凡例：〇は賛成、×は反対もしくは保留、「欠」は欠席、「退」は退席により採決不参加。×は反対か保留かを資料が分けていないため統一語を付けない。seat は会期内の議員の並びの通し番号（議席番号は資料に無い）。議案番号は資料に無い。']
    data = {'area_code': CFG['area_code'], 'council': CFG['council'], 'schema': 'giketsu-v0-draft', 'granularity': CFG['granularity'],
            'roster_verified': None, 'legend_note': CFG['legend_note'], 'sessions': out_s}
    open(os.path.join(ROOT, CFG['out']), 'w', encoding='utf-8').write(json.dumps(data, ensure_ascii=False, indent=1) + '\n')
    open(os.path.join(BASE, 'report.txt'), 'w', encoding='utf-8').write('\n'.join(report) + '\n')
    print('\n'.join(report))
    print('会期', len(out_s), '件', sum(len(s['items']) for s in out_s), 'check', sum(1 for s in out_s for i in s['items'] if i['check']))


if __name__ == '__main__':
    main()
