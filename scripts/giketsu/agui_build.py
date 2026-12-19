"""阿久比町議会（234419）の議会だよりの「賛否」の表（議員別の賛否）を取り込む（2026-12-06）。

資料：議会だより（gikaiNNN.pdf）の議会報告のページの表。会期の見出し（「令和5年 第4回定例会」）の下に
  1行目＝見出し（番号・件名・結果・議員名〔縦書き＝1字ずつ縦に並ぶ〕）、2行目以降＝議案の種別・番号・件名・結果「可決」・各議員の記号（○賛成・╳反対・欠・除・−議長）。
  号により、結果の列が件名の右（議員の記号の前）か最後か、全議案か賛否の分かれた議案のみかが違う。
読み方：
  - 表の罫線から行を取り、記号と議員名は文字の座標で読む（結合セルで表の列が崩れる号があるため）。
    記号の列の位置は、記号の数が最頻の行（＝全員分そろった行）の記号の座標の平均。議員名は見出し行の文字を最も近い列に割り当てる。
  - 記号の数が列の数と違う行は票を入れず check に書く（D-25）。
  - 反対の記号 ╳ が文字コードだけ（cid:9629）で取れる号は、凡例の「╳反対」の位置の記号なので ╳ として読む。
  - 議員の席の番号は資料に無いため、seat は会期内の議員の並び（最初に現れた表の並び）の通し番号とする。
  - 会期名は見出しから（平成29年第2回定例会）。見出しが取れない表は取り込まず report.txt に出す。
使い方（リポジトリ直下）: python -X utf8 -I scripts\\giketsu\\agui_build.py
"""
import collections
import hashlib
import json
import os
import re
import sys

import pdfplumber

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from aichipref_build import nf, nsp  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CFG = json.load(open(os.path.join(ROOT, 'scripts', 'giketsu', 'cfg', 'agui_234419.json'), encoding='utf-8'))
BASE = os.path.join(ROOT, CFG['dir'])
ERA = {'平成': 1988, '令和': 2018}
STD = {'○': '賛成', '〇': '賛成', '╳': '反対', '×': '反対', '✕': '反対', '(cid:9629)': '反対', '欠': '欠席', '除': '除斥',
       '−': '議長', '̶': '議長', 'ー': '議長', '―': '議長', '－': '議長', '-': '議長'}
HEAD = re.compile(r'(令和|平成)(元|\d+)年第(\d+)回(定例会|臨時会)')


def ch(s):
    return re.sub(r'\s+', '', nf(s or ''))


def headings(page):
    out = []
    for ln in page.extract_text_lines():
        s = nsp(ln['text'])
        if '令令和和' in s or '平平成成' in s:
            s = re.sub(r'(.)\1', r'\1', s)
        m = HEAD.search(s)
        if m:
            out.append((ln['top'], m))
    return out


def read_table(page, t):
    """1つの表を (議員名の並び, 行の一覧, 見出しの行数) にする。失敗は (None, 理由)。"""
    data = t.extract()
    if len(data) < 2 or len(data[0]) < 8:
        return None, '列が少ない'
    head = [ch(c) for c in data[0]]
    ti = next((i for i, c in enumerate(head) if '件' in c and '名' in c), None)
    ri = next((i for i, c in enumerate(head) if '結果' in c), None)
    rows = t.rows
    cells0 = rows[0].cells
    if ti is None:                              # 見出しの文字が取れない号（211号の「議案名」）は、見出し行で最も幅の広いセルを件名の列とする
        ws = [(c[2] - c[0], i) for i, c in enumerate(cells0) if c]
        ti = max(ws)[1]
        if ws and max(ws)[0] < 100:
            return None, '見出しに「件名」が無い'
    if ri is None:
        ri = len(head) - 1
    rc = cells0[ri] if ri < len(cells0) else None
    tc = cells0[ti]
    if tc is None:
        return None, '件名の列の座標が無い'
    x_lo = tc[2] - 1
    wid = collections.Counter()                 # 件名の列＝見出しの「件名」の幅の中で最も幅の広いセルの列（見出しが数列にまたがる号がある）
    for row in rows[1:]:
        cand = [(c[2] - c[0], j) for j, c in enumerate(row.cells) if c and c[0] >= tc[0] - 1 and c[2] <= tc[2] + 1]
        if cand:
            wid[max(cand)[1]] += 1
    tj = wid.most_common(1)[0][0] if wid else ti
    zone = lambda c: c['x0'] >= x_lo and not (rc and rc[0] - 1 <= (c['x0'] + c['x1']) / 2 <= rc[2] + 1)   # noqa: E731
    chars = page.chars
    syms, body = [], []
    for ri_, row in enumerate(rows[1:], 1):
        tcell = row.cells[tj] if tj < len(row.cells) else None
        ys = [c for j, c in enumerate(row.cells) if c and j > tj]       # 件名・種別のセルが数行にまたがる号があるので、記号側の最も低いセルから行の高さを取る
        if ys:
            h = min(ys, key=lambda c: c[3] - c[1])
            tcell = (0, h[1], 0, h[3])
        if tcell is None:
            syms.append(([], []))
            continue
        bb = (x_lo, tcell[1], 10000, tcell[3])
        cs = sorted([c for c in chars if bb[1] - 1 <= (c['top'] + c['bottom']) / 2 <= bb[3] + 1 and zone(c) and c['x0'] >= bb[0] - 1], key=lambda c: c['x0'])
        sy = [c for c in cs if c['text'] in STD or c['text'].strip() == '' and False]
        other = [c for c in cs if c['text'] not in STD and c['text'].strip()]
        syms.append((sy, other))
    n_mode = collections.Counter(len(s) for s, o in syms if not o and len(s) >= 6).most_common(1)
    if not n_mode:
        return None, '記号の数がそろった行が無い'
    n = n_mode[0][0]
    full = [s for s, o in syms if len(s) == n and not o]
    centers = [sum((s[k]['x0'] + s[k]['x1']) / 2 for s in full) / len(full) for k in range(n)]
    hb = (min(c[1] for c in cells0 if c), max(c[3] for c in cells0 if c))
    names = [[] for _ in range(n)]
    for c in chars:
        if hb[0] - 1 <= (c['top'] + c['bottom']) / 2 <= hb[1] + 1 and zone(c) and c['x0'] >= x_lo and c['text'].strip():
            xc = (c['x0'] + c['x1']) / 2
            k = min(range(n), key=lambda k: abs(centers[k] - xc))
            if abs(centers[k] - xc) < 14:
                names[k].append(c)
    nm = [ch(''.join(c['text'] for c in sorted(cs, key=lambda c: (round(c['top']), c['x0'])))) for cs in names]
    nm = [re.sub(r'結果', '', x) for x in nm]
    if any(not x for x in nm) or len(set(nm)) != n:
        return None, f'議員名が読めない（{nm}）'
    out = []
    cat = None
    for k, row in enumerate(data[1:]):
        sy, other = syms[k]
        c0 = ch(row[0])
        if c0:
            cat = c0
        no = ch(row[tj - 1]) if tj >= 1 else ''
        if no == c0 or no == cat:
            no = ''
        no = re.sub(r'^修(\d+)正案$', r'\1（修正案）', re.sub(r'[〔（(]$', '', no))   # 番号の欄に小さく「修正案」と添えた号（193号）
        out.append({'cat': cat, 'no': no, 'title': ''.join(nf(row[tj] or '').split()), 'res': ch(row[ri]) if ri < len(row) else '',
                    'res2': ch(row[ri + 1]) if ri + 1 < len(row) else '', 'symc': sy,
                    'sym': [c['text'] for c in sy], 'other': ''.join(c['text'] for c in other)})
    k = 0
    while k + 1 < len(out):                      # 結果の欄が2段（「剰余金 可決」「決算 認定」）の議案は、表の行が2つに割れる。1つの議案にまとめる
        a, b = out[k], out[k + 1]
        if a['res'] == '剰余金' and b['res'] == '決算' and not b['title'] and not b['no'] and len(b['sym']) == n and len(a['sym']) >= n - 1:
            b['title'], b['no'] = a['title'], a['no']   # 段ごとに記号の列がある号（平成29〜令和元年）は、剰余金の処分と決算の認定を別々に採決している。2項目のまま、件名と番号を写す
            a['res'], b['res'] = f"剰余金 {a['res2']}".strip(), f"決算 {b['res2']}".strip()
            for x, y in ((a, b), (b, a)):              # 議長の列の「−」は2段にまたがって1つだけ印字される。もう一方の段にも写す（画像で確かめた：183号）
                for c in y['symc']:
                    if len(x['symc']) == n - 1 and STD.get(c['text']) == '議長' and not any(abs(c['x0'] - d['x0']) < 3 for d in x['symc']):
                        x['symc'] = sorted(x['symc'] + [c], key=lambda d: d['x0'])
                        x['sym'] = [d['text'] for d in x['symc']]
            k += 2
            continue
        if a['res'] == '剰余金' and b['res'] == '決算' and not b['title'] and not b['no']:
            sy = sorted({(c['x0'], c['top']): c for c in a['symc'] + b['symc']}.values(), key=lambda c: c['x0'])   # 2段の境に印字された記号は両方の段に拾われるので1つにする
            a['res'] = f"剰余金 {a['res2']}／決算 {b['res2']}".replace(' ／', '／').strip()
            a['sym'], a['other'] = [c['text'] for c in sy], a['other'] + b['other']
            del out[k + 1]
        k += 1
    i = 0
    while i < len(out):                          # 件名が数行にまたがって1つのセルに入っている行（決算認定など）は、「…について」で分けて割り当てる
        e = 0
        while i + 1 + e < len(out) and not out[i + 1 + e]['title'] and out[i + 1 + e]['sym']:
            e += 1
        if e and out[i]['title']:
            parts = [x for x in re.split(r'(?<=について)', out[i]['title']) if x]
            if len(parts) == e + 1:
                for k in range(e + 1):
                    out[i + k]['title'] = parts[k]
        i += 1 + e
    return (nm, out, n), None


def main():
    report, sessions = [], {}
    man = {l.split('	')[3]: l.split('	') for l in open(os.path.join(BASE, 'manifest.tsv'), encoding='utf-8').read().splitlines() if l.strip()}
    for fn in sorted(CFG['files'], key=lambda f: -int(re.search(r'\d+', f).group(0))):
        path = os.path.join(BASE, 'pdf', fn)
        if not os.path.exists(path):
            report.append(f'PDFが無い\t{fn}')
            continue
        sha = hashlib.sha256(open(path, 'rb').read()).hexdigest()
        cur = None
        with pdfplumber.open(path) as pdf:
            for pi, page in enumerate(pdf.pages, 1):
                for c in page.chars:                    # 記号が文字コードだけで取れる号（画像で記号を確かめた号だけ設定に書く）
                    if c['text'] in CFG.get('cid_as', {}).get(fn, {}):
                        c['text'] = CFG['cid_as'][fn][c['text']]
                hs = headings(page)
                tabs = page.find_tables() if pi in CFG['files'][fn] else []
                if hs and not tabs:
                    cur = hs[-1][1]
                    continue
                for t in tabs:
                    top = t.bbox[1]
                    above = [m for y, m in hs if y < top + 2]
                    if above:
                        cur = above[-1]
                    elif hs and not above and cur is None:
                        cur = None
                    r, why = read_table(page, t)
                    if r is None:
                        if why != '列が少ない':
                            report.append(f'取り込まず：{why}\t{fn}\tp{pi}')
                        continue
                    if cur is None:
                        report.append(f'取り込まず：会期の見出しが取れない\t{fn}\tp{pi}')
                        continue
                    y = 1 if cur.group(2) == '元' else int(cur.group(2))
                    label = f'{cur.group(1)}{cur.group(2)}年第{cur.group(3)}回{cur.group(4)}'
                    s = sessions.get(label)
                    if s is None:
                        s = sessions[label] = {'label': label, 'year': ERA[cur.group(1)] + y, 'source': {'file': fn, 'format': 'text-pdf-table', 'sha256': sha,
                                              'kind': f'阿久比町議会だより（{fn}）の賛否の表', 'fetched_at': CFG['fetched_at'], 'page_url': man.get(fn, [0, None])[1],
                                              'url': man.get(fn, [0, 0, None])[2], 'pages': [pi]}, 'members': [], 'items': [], 'chair_seats': [], 'notes': [], 'from': fn}
                    elif s['from'] != fn:
                        report.append(f'同じ会期が別の号にも載る（先の号を残す）\t{label}\t{s["from"]}／{fn}')
                        continue
                    elif pi not in s['source']['pages']:
                        s['source']['pages'].append(pi)
                    nm, rows, n = r
                    seat = {m['name']: m['seat'] for m in s['members']}
                    for x in nm:
                        if x not in seat:
                            seat[x] = len(seat) + 1
                            s['members'].append({'seat': seat[x], 'name': x, 'group': None, 'vacant': False})
                    for row in rows:
                        if not row['title'] and not row['no'] and not row['sym']:
                            continue
                        it = {'no': row['no'], 'title': row['title'], 'category': row['cat'], 'result_orig': row['res'] or None, 'check': None}
                        if len(row['sym']) == n and not row['other']:
                            votes, cnt = {}, collections.Counter()
                            for x, sy in zip(nm, row['sym']):
                                votes[str(seat[x])] = {'orig': sy, 'std': STD[sy]}
                                cnt[STD[sy]] += 1
                                if STD[sy] == '議長' and seat[x] not in s['chair_seats']:
                                    s['chair_seats'].append(seat[x])
                            it['votes'], it['counts'] = votes, dict(cnt)
                            if row['res'] in ('可決', '承認', '同意', '採択') and cnt['賛成'] <= cnt['反対']:
                                it['check'] = '結果の語（可決など）と記号の数が合わない'
                            if row['res'] in ('否決', '不採択') and cnt['賛成'] > cnt['反対']:
                                it['check'] = '結果の語（否決など）と記号の数が合わない'
                        elif not row['sym']:
                            if '賛否を' in row['other'] or '賛否は' in row['other']:
                                it['result_orig'] = nf(row['other'])        # 報告の行（資料の字「報告は賛否を採らない。」）
                            else:
                                it['check'] = '賛否の表に議員別の記号も結果も無い行（陳情など。表の件名の欄の文字だけ）。結果は機械が見つけられなかった'
                        else:
                            it['check'] = f'機械が記号を読み切れなかった（記号 {len(row["sym"])} 個・列 {n}・他の字 {row["other"][:20]}）'
                        s['items'].append(it)
    out_s = []
    for s in sorted(sessions.values(), key=lambda s: (s['year'], s['label']), reverse=True):
        del s['from']
        s['chair_seats'].sort()
        s['notes'] = ['議会だよりの賛否の表。議席番号・会派は資料に無く、seat は会期内の議員の並びの通し番号。反対の記号 ╳ が文字コードのみ（cid:9629）で取れる号は凡例の位置から ╳ と読んだ。']
        out_s.append(s)
    data = {'area_code': CFG['area_code'], 'council': CFG['council'], 'schema': 'giketsu-v0-draft', 'granularity': CFG['granularity'],
            'roster_verified': None, 'legend_note': CFG['legend_note'], 'sessions': out_s}
    open(os.path.join(ROOT, CFG['out']), 'w', encoding='utf-8').write(json.dumps(data, ensure_ascii=False, indent=1) + '\n')
    open(os.path.join(BASE, 'report.txt'), 'w', encoding='utf-8').write('\n'.join(report) + '\n')
    print('\n'.join(report))
    print('会期', len(out_s), '件', sum(len(s['items']) for s in out_s), 'check', sum(1 for s in out_s for i in s['items'] if i['check']))


if __name__ == '__main__':
    main()
