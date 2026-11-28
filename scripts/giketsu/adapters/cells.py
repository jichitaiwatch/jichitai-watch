"""表の列の範囲と、文字単位の行のまとめ（議会だより・議決結果PDF の件名を正しく読むための共通部品）。
2026-11-28 岐南町の件名の崩れから作った。語（extract_words）単位で読むと、
 ①表の外（隣の欄の質疑応答など）の文字が混ざる ②行間の詰まった2行の件名が1文字ずつ交互に混ざる
 ③議案番号の列の文字が件名の途中に入る、が起きる。対策：
 ①罫線の表（find_tables）の枠と列の境界で範囲を切る ②文字（chars）の縦位置（top）が同じものを1行にまとめる
 ③番号の列と件名の列を別々に読む。行は、賛否の記号の行の縦位置に最も近いものへ割り当てる。"""
def table_for(page, x, y):
    """座標 (x,y) を含む表（罫線）を返す。無ければ None"""
    for tb in page.find_tables():
        x0, top, x1, bottom = tb.bbox
        if x0 - 2 <= x <= x1 + 2 and top - 30 <= y <= bottom + 2: return tb
    return None
def col_edges(tb):
    """表の列の境界（セルの左端・右端のx座標）を左から順に返す"""
    xs = set()
    for r in tb.rows:
        for c in r.cells:
            if c: xs.add(round(c[0], 1)); xs.add(round(c[2], 1))
    out = []
    for x in sorted(xs):
        if not out or x - out[-1] > 3: out.append(x)
    return out
def lines(page, x0, x1, y0, y1, tol=0.8):
    """範囲内の文字を、縦位置が同じものごとに1行にまとめる。[(行の中心y, 文字列)]（上から順）"""
    ch = [c for c in page.chars if x0 <= (c['x0'] + c['x1']) / 2 < x1 and y0 <= c['top'] < y1 and c['text'].strip()]
    ch.sort(key=lambda c: c['top'])
    groups = []
    for c in ch:
        if groups and abs(groups[-1][0]['top'] - c['top']) <= tol: groups[-1].append(c)
        else: groups.append([c])
    out = []
    for g in groups:
        g.sort(key=lambda c: c['x0'])
        yc = sum((c['top'] + c['bottom']) / 2 for c in g) / len(g)
        out.append((yc, ''.join(c['text'] for c in g)))
    return out
def assign(ls, centers, maxd=None):
    """各行を最も近い center（賛否の行の中心y）へ割り当てる。{index: [行の文字列…]}
    上下の端は、行の間隔の中央値の半分（＋2pt）までに限る（表の外の文字を拾わない）。"""
    res = {}
    cs = sorted(centers)
    gaps = sorted(b - a for a, b in zip(cs, cs[1:]) if b - a > 1)
    half = (gaps[len(gaps) // 2] / 2 + 2) if gaps else 12
    lim = maxd if maxd else half
    for yc, t in ls:
        j = min(range(len(centers)), key=lambda j: abs(centers[j] - yc))
        if (yc < cs[0] - lim) or (yc > cs[-1] + lim): continue
        res.setdefault(j, []).append(t)
    return res

import re as _re
NUMRX = _re.compile(r'(承認|議案|同意|報告|諮問|認定|選|請願|発議|議第|陳情)?第?\s*[0-9０-９]+\s*号')
def assign_anchored(ls, centers, num_lines):
    """番号の列の「第◯号」の位置も行の目印にする。行は最も近い目印へ。目印が賛否の行（centers）に
    対応しない番号（議決のない選挙など）なら、その行の文字は捨てる。{index: [行…]}"""
    anchors = [(c, i) for i, c in enumerate(centers)]
    for yc, t in num_lines:
        if NUMRX.search(t) and min(abs(yc - c) for c in centers) > 4: anchors.append((yc, None))
    base = assign([(y, t) for y, t in ls], centers)
    keep = {}
    for i, rows in base.items(): pass
    res = {}
    cs = sorted(centers)
    for yc, t in ls:
        a = min(anchors, key=lambda a: abs(a[0] - yc))
        if a[1] is None: continue
        j = a[1]
        if not any(t == r for r in base.get(j, [])) and min(abs(yc - c) for c in centers) > abs(a[0] - yc) + 20: continue
        if (yc < cs[0] - 30) or (yc > cs[-1] + 30): continue
        res.setdefault(j, []).append(t)
    return res
