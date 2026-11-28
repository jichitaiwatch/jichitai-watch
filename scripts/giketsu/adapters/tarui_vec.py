"""垂井町「たるい議会だより」の「審議議案と議員の賛否」表（ベクタ図形）を読む。
○ は二重の円（外径 約6.2/内径 約5.8）の曲線、× は小さな字形の曲線、議長の「－」は記号なし列として現れる。議員名は縦書きの輪郭文字で文字情報に出ないため、画像を見て names= で与える。
議案名は文字情報（太めの字体 ShinGo Medium）を行の枠内から取る。記号が読めない列は取り込まず stderr に出す（推定で埋めない）。
使い方: python3 -I tarui_vec.py <pdf> <ページ>"""
import sys, re, unicodedata, collections
import pdfplumber

def nk(s): return unicodedata.normalize('NFKC', s)

def table(p):
    cs = p.curves
    rings = [c for c in cs if 6.0 < c['x1'] - c['x0'] < 6.5 and 6.0 < c['bottom'] - c['top'] < 6.5 and len(c['pts']) <= 12]
    if not rings: return None
    xs = sorted({round((c['x0'] + c['x1']) / 2, 1) for c in rings})
    cols = []
    for x in xs:
        if cols and x - cols[-1][-1] < 3: cols[-1].append(x)
        else: cols.append([x])
    cx = [sum(c) / len(c) for c in cols]
    # 記号列の左右端は枠の縦線から、列の中心は 一定ピッチで補間（○が1回も現れない列＝議長列を含む）
    pitch = min(b - a for a, b in zip(cx, cx[1:]) if b - a > 8)
    allx = [cx[0]]
    while allx[-1] + pitch * 0.6 < cx[-1] + 1: allx.append(allx[-1] + pitch)
    # 補間で外れた分を最近の実列に置換
    centers = []
    for a in allx:
        near = min(cx, key=lambda x: abs(x - a))
        centers.append(near if abs(near - a) < pitch * 0.35 else a)
    return centers, pitch, rings

def rows_of(p, centers, pitch, rings):
    # 行の区切り: 表全幅の水平線（上端が近いものを1本に）
    hs = sorted({round(e['top']) for e in p.edges if e['orientation'] == 'h' and e['x1'] - e['x0'] > 300})
    seps = []
    for h in hs:
        if seps and h - seps[-1] < 3: continue
        seps.append(h)
    out = []
    for a, b in zip(seps, seps[1:]):
        rr = [c for c in rings if a < (c['top'] + c['bottom']) / 2 < b]
        if not rr and not [c for c in p.curves if a < c['top'] < b and c['x0'] > centers[0] - pitch / 2 and c['x1'] - c['x0'] < 6.0 and c['x1'] - c['x0'] > 2.5 and c['pts'] and len(c['pts']) >= 8]: continue
        # 見出し帯（条例・予算・その他）は記号が無い
        sym = {}
        for c in rr:
            j = min(range(len(centers)), key=lambda k: abs(centers[k] - (c['x0'] + c['x1']) / 2))
            if abs(centers[j] - (c['x0'] + c['x1']) / 2) < pitch * 0.4: sym[j] = '○'
        for c in p.curves:
            if a < (c['top'] + c['bottom']) / 2 < b and 2.5 < c['x1'] - c['x0'] < 5.5 and 2.5 < c['bottom'] - c['top'] < 5.5 and len(c['pts']) >= 8:
                xm = (c['x0'] + c['x1']) / 2
                j = min(range(len(centers)), key=lambda k: abs(centers[k] - xm))
                if abs(centers[j] - xm) < pitch * 0.4 and j not in sym and xm > centers[0] - pitch / 2: sym[j] = '×'
        if not sym: continue
        ch = [c for c in p.chars if a - 0.5 <= c['top'] < b and c['x0'] < centers[0] - pitch / 2]
        tl = ''.join(c['text'] for c in sorted([c for c in ch if 'Medium' in c['fontname'] and c['x0'] < 326], key=lambda c: (round(c['top'] / 3), c['x0'])))
        rs = ''.join(c['text'] for c in sorted([c for c in ch if c['x0'] >= 326], key=lambda c: (round(c['top'] / 3), c['x0'])))
        if not tl: continue                                       # 表頭の見出し行
        out.append((nk(tl), nk(rs), sym))
    return out

if __name__ == '__main__':
    pdf = pdfplumber.open(sys.argv[1]); p = pdf.pages[int(sys.argv[2]) - 1]
    centers, pitch, rings = table(p)
    print(len(centers), 'cols pitch', round(pitch, 1))
    for t, r, s in rows_of(p, centers, pitch, rings): print(t[:30], '|', r, '|', ''.join(s.get(j, '・') for j in range(len(centers))))
