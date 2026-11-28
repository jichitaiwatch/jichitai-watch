"""大垣市議会だより（画像PDF）の「賛否が分かれた議案」表を、罫線で格子を検出して○×欠を分類する。
議員名（縦書き）は画像から読めないので、見出し順の名簿を --names で与える（人が画像で確認）。
使い方: python3 -I ogaki_grid.py <pdf> <page> <名簿をカンマ区切り(議長は先頭に*)>
出力: 行ごとの 議案番号欄の位置(y)と各列の記号。"""
import sys, subprocess, tempfile, glob, os
import numpy as np
from PIL import Image

def render(pdf, page, dpi=200):
    d = tempfile.mkdtemp()
    subprocess.run(['pdftoppm', '-r', str(dpi), '-f', str(page), '-l', str(page), '-gray', pdf, d + '/p'], capture_output=True)
    return np.array(Image.open(glob.glob(d + '/p*')[0]).convert('L'))

def runs(mask, minlen):
    out = []; s = None
    for i, v in enumerate(list(mask) + [False]):
        if v and s is None: s = i
        if not v and s is not None:
            if i - s >= minlen: out.append((s, i))
            s = None
    return out

def grid(a):
    dark = a < 140
    H, W = a.shape
    # 横罫線: 幅の4割以上が暗い行
    hl = [y for y in range(H) if dark[y].sum() > W * 0.5]
    hl = [(s + e) // 2 for s, e in runs(np.isin(np.arange(H), hl), 1)]
    return dark, hl

def classify(cell):
    h, w = cell.shape
    m = int(min(h, w) * 0.18)
    c = cell[m:h - m, m:w - m]
    ink = c.mean()
    cy, cx = c.shape[0] // 2, c.shape[1] // 2
    core = c[cy - c.shape[0] // 6:cy + c.shape[0] // 6, cx - c.shape[1] // 6:cx + c.shape[1] // 6].mean()
    ext = int((c.sum(axis=1) > 0).sum())   # 記号が占める縦の行数（－は数行、×は広い）
    return ink, core, ext

def table_rows(hl, dark, nvote):
    """票決表の行罫線: 隣り合う横罫線の帯に縦罫線が nvote 本以上ある行を連続して集める（最後の塊）"""
    pairs = []
    for y0, y1 in zip(hl, hl[1:]):
        if 25 < y1 - y0 < 120:
            band = dark[y0 + 5:y1 - 5]
            n = len(runs(band.mean(axis=0) > 0.7, 1)) if len(band) else 0
            pairs.append((y0, y1, n >= nvote))
    blocks = []; cur = []
    for y0, y1, ok in pairs:
        if ok and cur and cur[-1] == y0: cur.append(y1)
        elif ok: cur = [y0, y1]; blocks.append(cur)
        else: cur = []
    return blocks[-1] if blocks else []

def read(pdf, page, nvote, nrows=None):
    a = render(pdf, page)
    dark, hl = grid(a)
    ys = table_rows(hl, dark, nvote)
    if nrows and len(ys) - 1 < nrows:
        # 薄い罫線の取りこぼし: 行数が足りない分だけ、通常行の約2倍の高さの行を2等分する
        gaps = sorted(b_ - a_ for a_, b_ in zip(ys, ys[1:])); med = gaps[0]
        for _ in range(nrows - (len(ys) - 1)):
            i = max(range(len(ys) - 1), key=lambda i: ys[i + 1] - ys[i])
            if ys[i + 1] - ys[i] < med * 1.6: raise SystemExit('行数不足: 罫線を補えない')
            ys.insert(i + 1, (ys[i] + ys[i + 1]) // 2)
    if nrows and len(ys) - 1 != nrows: raise SystemExit(f'行数不一致 罫線{len(ys) - 1} 指定{nrows}')
    r0 = min(range(len(ys) - 1), key=lambda i: ys[i + 1] - ys[i])      # 最も低い行（斜線・文字の影響が少ない）で列罫線を取る
    band = dark[ys[r0] + 5:ys[r0 + 1] - 5]
    vl = runs(band.mean(axis=0) > 0.7, 1)
    xs = sorted({(s_ + e_) // 2 for s_, e_ in vl})
    cols = [(xs[i], xs[i + 1]) for i in range(len(xs) - 1) if xs[i + 1] - xs[i] > 25]
    cols = cols[-nvote:]
    out = []
    for r in range(len(ys) - 1):
        row = []
        # 記号の縦位置は、行内の全票決列の黒画素の重心で決める（罫線の取りこぼしで行境界がずれても追従）
        seg = dark[ys[r] + 4:ys[r + 1] - 3, cols[1][0] + 4:cols[-1][1] - 4]
        prof = seg.sum(axis=1).astype(float)
        cy_row = int(ys[r] + 4 + (np.arange(len(prof)) * prof).sum() / prof.sum()) if prof.sum() > 0 else (ys[r] + ys[r + 1]) // 2
        for (x0, x1) in cols:
            cy_ = cy_row; cx_ = (x0 + x1) // 2   # 行の高さによらず固定の正方形(約33px)で判定
            lo_ = max(cy_ - 19, ys[r] + 6); hi_ = min(cy_ + 20, ys[r + 1] - 5)
            box = dark[lo_:hi_, x0 + 6:x1 - 6]
            if box.sum() > 20:   # 記号の重心に窓を合わせる（列罫線の位置が数px ずれていても追従）
                yy, xx = np.nonzero(box); cx_ = x0 + 6 + int(xx.mean()); cy_ = lo_ + int(yy.mean())
            ink, core, ext = classify(dark[cy_ - 16:cy_ + 17, cx_ - 16:cx_ + 17])
            row.append((round(ink, 3), round(core, 3), ext))
        out.append((ys[r], row))
    return out

def sym(ink, core, ext=99):
    # 固定33px四角での実測: ○ ink≥0.15 core≈0 / × core≥0.4 ink 0.09〜0.13 / 欠 core≈0.45 ink≈0.21 / －(退席) ink≈0.03〜0.04 core≈0.17。議長の斜線列は呼び出し側で除外
    if ink >= 0.12 and core < 0.25: return '○'
    if ink < 0.10 and core < 0.38 and ext <= 8: return '－'
    if ink >= 0.18: return '欠?'
    return '×'

def session(label, issue, pdf, page, names, rows, notes=None):
    """names: 見出し順の氏名。議長（斜線の列）は '*氏名'。rows: [(議案番号, 議案名, 結果)]。
    格子の行数・列数が合わなければ例外（推定で埋めない）。"""
    import hashlib
    g = read(pdf, page, len(names) + 1, len(rows))
    if len(g) != len(rows): raise SystemExit(f'行数不一致 格子{len(g)} 指定{len(rows)}')
    items = []
    for (no, title, res), (y, cells) in zip(rows, g):
        if res.startswith('継続'): continue   # 継続審査（票決なし）の行は取り込まない
        cells = cells[:-1]
        votes = {}; cnt = {}; chk = []
        for nm, (ink, core, ext) in zip(names, cells):
            chair = nm.startswith('*'); nm = nm.lstrip('*')
            o = sym(ink, core, ext)
            if chair:
                votes[nm] = {'orig': None, 'std': '議長'}; cnt['議長'] = cnt.get('議長', 0) + 1; continue
            std = {'○': '賛成', '×': '反対', '欠?': '欠席', '－': '退席'}.get(o)
            if std is None: chk.append('unreadable:' + nm); votes[nm] = {'orig': None, 'std': None}; continue
            votes[nm] = {'orig': o.rstrip('?'), 'std': std}; cnt[std] = cnt.get(std, 0) + 1
        items.append({'no': no, 'title': title, 'result_orig': res, 'counts': cnt, 'votes': votes, 'check': ' '.join(chk) or None})
    sha = hashlib.sha256(open(pdf, 'rb').read()).hexdigest()
    s = {'label': label, 'issue': issue, 'source': {'file': os.path.basename(pdf), 'format': 'image-pdf-table', 'sha256': sha, 'kind': '大垣市議会だより「賛否が分かれた議案」', 'fetched_at': '2026-11-23', 'page': page},
         'members': [{'seat': i + 1, 'name': n.lstrip('*')} for i, n in enumerate(names)], 'items': items}
    if notes: s['notes'] = notes
    return s
