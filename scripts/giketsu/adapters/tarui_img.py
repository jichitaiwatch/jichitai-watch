"""垂井町「たるい議会だより」の「審議議案と議員の賛否」表を、描画した画像から読む（ベクタ・輪郭文字・画像のどれでも共通）。
記号の列は黒画素の x 分布から13列（議員12＋議長1…列数は引数）、行は記号を含む帯として検出し、○×欠－を ogaki_grid.sym で分類する。
議員名・議案名は画像を見て人（私）が与える。行数が与えた議案数と合わなければ例外（推定で埋めない）。
使い方: python3 -I tarui_img.py <pdf> <page> [列数=13]"""
import sys, os, hashlib
import numpy as np, pypdfium2 as pdfium
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ogaki_grid import classify, runs

def sym(ink, core, ext):
    # 垂井の細い線の記号での実測: ○ core≈0 ext≥12 / × core≥0.25 ink<0.09 / 欠 core≥0.25 ink≥0.09 / －(議長) ink<0.035 ext≤4
    if ext <= 5: return '－'
    if core < 0.1 and ink >= 0.035 and ext >= 12: return '○'
    if core >= 0.25:                              # 実測: ×は縦の広がり ext≈10〜12、欠・除は ext≈19（太い×は ink≈0.12 core≈0.67）
        if ext >= 17: return '欠'
        return '×' if (ink < 0.09 or core >= 0.5) else '欠'
    return '?'

def render(pdf, page):
    return np.asarray(pdfium.PdfDocument(pdf)[page - 1].render(scale=200 / 72).to_pil().convert('L'))

K = 200 / 72
XL, XR, NCOL = 364.0, 551.0, 13      # 票決13列の左右端(pt)。垂井の議会だよりは号によらず同じ配置

def col_lines(dark, ncol=NCOL):
    H, W = dark.shape
    f = dark[int(H * 0.3):int(H * 0.9)].mean(axis=0)
    xs = [i for i in range(W) if f[i] > 0.35]; g = []
    for x in xs:
        if g and x - g[-1][-1] <= 3: g[-1].append(x)
        else: g.append([x])
    c = [sum(v) / len(v) for v in g]
    return c[-(ncol + 1):]

def rows_of(dark, lines, use_banner=True):
    H, W = dark.shape
    x0, x1 = int(lines[0]), int(lines[-1])
    reg = dark[:, x0:x1].copy()
    v = reg.copy()                                # 縦罫線（上下に長く連なる黒画素）を除く。表が頁の一部でも効く
    for sh in (-14, -7, 7, 14): v &= np.roll(reg, sh, axis=0)
    v = v | np.roll(v, 1, axis=1) | np.roll(v, -1, axis=1)
    reg = reg & ~v
    frac = reg.mean(axis=1)
    cand = (frac > 0.01) & (frac < 0.45)          # 記号の行はまばら。罫線・見出し帯の塗りは幅いっぱいに黒い
    banner = [s_ for s_, e_ in runs(dark[:, x0:x1].mean(axis=1) > 0.9, 12)]
    top = banner[0] if (banner and use_banner) else 0
    out = []
    for s, e in runs(cand, 6):
        if s < top or e - s > 60: continue        # 表頭（議員名の見出し）より上、文字のかたまりは除く
        out.append((s, e))
    return out

def read(pdf, page, ncol=NCOL, use_banner=True, expect=None, drop_heavy=True):
    a = render(pdf, page); dark = a < 140
    lines = col_lines(dark, ncol)
    assert len(lines) == ncol + 1, ('列罫線', len(lines))
    rows = rows_of(dark, lines, use_banner)
    res = []
    for s, e in rows:
        cy = (s + e) // 2; row = []
        for k in range(ncol):
            cx = int((lines[k] + lines[k + 1]) / 2)
            half = int((lines[k + 1] - lines[k]) / 2) - 5
            win = dark[cy - 20:cy + 21, cx - half:cx + half + 1]
            if win.sum() > 15:                       # 記号の重心に窓を合わせる
                yy, xx = np.nonzero(win); cy2 = cy - 20 + int(yy.mean()); cx2 = cx - half + int(xx.mean())
            else: cy2, cx2 = cy, cx
            ink, core, ext = classify(dark[cy2 - 16:cy2 + 17, cx2 - 16:cx2 + 17])
            row.append((round(ink, 3), round(core, 3), ext))
        sy = [sym(*c) for c in row]
        if sy.count('－') >= 3 or sy.count('?') >= 4 or (drop_heavy and sy.count('欠') >= ncol // 2 + 2): continue          # 下端の罫線・頁番号など記号の行でないもの
        res.append((cy, row))
    return res

if __name__ == '__main__':
    for cy, row in read(sys.argv[1], int(sys.argv[2])):
        print(cy, ''.join(sym(*c) for c in row))
