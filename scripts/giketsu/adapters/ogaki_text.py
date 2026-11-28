"""大垣市議会だより（文字情報つきPDF・平成27年ごろまで）の「賛否が分かれた議案」表を文字位置から読む。
氏名は縦書きの見出し文字を列ごとにまとめ、記号（○ × 継続 等）は x 位置で最も近い氏名の列に割り当てる。
記号を持たない列は議長（斜線）。推定で埋めない: 列に割り当てられない記号・読めない行は取り込まず stderr に出す。
使い方: python3 -I ogaki_text.py <pdf> [<pdf>...]  （各PDFの 1 号分を表示）"""
import sys, re, os, hashlib, unicodedata, collections
import pdfplumber

SYM = {'○': '賛成', '×': '反対', '欠': '欠席', '－': '退席', 'ー': '退席', '−': '退席', '継': None}
RESULT = r'(不採択|採択|可決|否決|認定|同意|継続|承認|撤回|否認)'
NOROW = re.compile(r'^(議第|請願第|市議第|認第|報第|議題)\s*\d+号')

def nk(s): return unicodedata.normalize('NFKC', s)

def find_page(pdf):
    for i, pg in enumerate(pdf.pages):
        t = nk(pg.extract_text() or '')
        if '賛否が分かれた議案' in t and re.search(r'[○×]', t): return i
    return None

def parse(path, issue=None, label=None):
    pdf = pdfplumber.open(path)
    pi = find_page(pdf)
    if pi is None: return None, 'no-table'
    pg = pdf.pages[pi]; ch = [c for c in pg.chars if c['text'].strip()]
    sym = [c for c in ch if c['text'] in '○×－−欠除継']
    ox = [c for c in ch if c['text'] in '○×']
    if not sym: return None, 'no-symbols'
    # 行: 記号を含む top のクラスタ（行の高さの半分より近いものを同一行）
    tops = sorted({round(c['top']) for c in ox})
    rows = []
    for t in tops:
        if rows and t - rows[-1][-1] < 6: rows[-1].append(t)
        else: rows.append([t])
    rtop = [sum(r) / len(r) for r in rows]
    # 記号の列 x 中心（○×が多い行から）
    base = max(rows, key=lambda r: sum(1 for c in sym if round(c['top']) in r and c['text'] in '○×'))
    bx = sorted((c['x0'] + c['x1']) / 2 for c in sym if round(c['top']) in base and c['text'] in '○×')
    pitch = min(b - a for a, b in zip(bx, bx[1:]) if b - a > 4)
    # 氏名列: 見出し（最初の行の上）で記号列の左右に連なる列
    first = rtop[0]
    # 氏名は記号列の直上に下揃えで並ぶ（上には会派名）。列ごとの最下端の中央値 b を基準に、氏名の高さ約37pt分だけを氏名とする
    cand = [c for c in ch if first - 130 < c['top'] < first - 3 and c['size'] > 6 and min(bx) - pitch * 1.6 <= (c['x0'] + c['x1']) / 2 <= max(bx) + pitch * 0.6]
    cb = collections.defaultdict(float)
    for c in cand:
        k = round((c['x0'] + c['x1']) / 2 / (pitch * 0.9))
        cb[k] = max(cb[k], c['top'])
    bs = sorted(cb.values()); b = bs[len(bs) // 2]
    hdr = [c for c in cand if b - 37 <= c['top'] <= b + 1]
    xs = sorted({round((c['x0'] + c['x1']) / 2, 1) for c in hdr})
    cols = []
    for x in xs:
        if cols and x - cols[-1][-1] < pitch * 0.5: cols[-1].append(x)
        else: cols.append([x])
    cols = [sum(c) / len(c) for c in cols]
    # 氏名: 記号列の範囲＋議長列（左端）まで
    lo = min(bx) - pitch * 1.6; hi = max(bx) + pitch * 0.6
    cols = [x for x in cols if lo <= x <= hi]
    names = []; keepcols = []
    for x in cols:
        cc = sorted([c for c in hdr if abs((c['x0'] + c['x1']) / 2 - x) < pitch * 0.45], key=lambda c: c['top'])
        keep = []                                     # 下（記号側）から上へ。字間が離れた上側は会派名の混入
        for c in reversed(cc):
            if keep and keep[-1]['top'] - c['top'] > 60: break
            keep.append(c)
        nm_ = nk(''.join(c['text'] for c in reversed(keep)))
        if len(nm_) < 2: continue                     # 会派名の断片だけの列
        names.append(nm_); keepcols.append(x)
    cols = keepcols
    # 各列に記号があるか（議長列判定）
    have = collections.Counter()
    for c in sym:
        j = min(range(len(cols)), key=lambda k: abs(cols[k] - (c['x0'] + c['x1']) / 2))
        if abs(cols[j] - (c['x0'] + c['x1']) / 2) < pitch * 0.45: have[j] += 1
    chair = [j for j in range(len(cols)) if have[j] == 0]
    left_x = min(cols) - pitch * 0.25
    items = []; skipped = []
    for i, t in enumerate(rtop):
        lo_y = (rtop[i - 1] + t) / 2 if i else t - 12
        hi_y = (t + rtop[i + 1]) / 2 if i + 1 < len(rtop) else t + 12
        ve = sorted({round(e['x0']) for e in pg.edges if e['orientation'] == 'v' and e['top'] <= t + 2 and e['bottom'] >= t + 2 and e['x0'] < min(cols) + 1})
        if len(ve) < 4: skipped.append(('no-edges', t)); continue
        x0_, x1_, x2_, x3_ = ve[-4], ve[-3], ve[-2], ve[-1]     # 番号|議案名|結果|議長列 の境界
        band = [c for c in ch if lo_y - 1 <= c['top'] < hi_y]
        def cell(xa, xb): return nk(''.join(c['text'] for c in sorted([c for c in band if xa - 1 <= c['x0'] and c['x0'] < xb - 1], key=lambda c: (round(c['top'] / 3), c['x0']))))
        no = cell(x0_, x1_); title = cell(x1_, x2_); res = cell(x2_, x3_)
        mm = re.search(r'(議第|請願第|市議第|認第|報第)\d+号', no)
        if not mm: skipped.append(('row-no-id', no, title[:20])); continue
        no = mm.group(0)
        res = res or None
        cells = {}
        for c in sym:
            if abs(c['top'] - t) < 7:
                j = min(range(len(cols)), key=lambda k: abs(cols[k] - (c['x0'] + c['x1']) / 2))
                if abs(cols[j] - (c['x0'] + c['x1']) / 2) < pitch * 0.45: cells[j] = c['text']
        items.append((no, title, res, cells))
    return dict(path=path, page=pi + 1, names=names, chair=chair, items=items, pitch=pitch), 'ok' if not skipped else str(skipped)

def session(path, issue, label, pg):
    sha = hashlib.sha256(open(path, 'rb').read()).hexdigest()
    members = [{'seat': i + 1, 'name': n} for i, n in enumerate(pg['names'])]
    items = []
    for no, title, res, cells in pg['items']:
        if res and res.startswith('継続'): continue          # 継続審査（票決なし）
        votes = {}; cnt = {}; chk = []
        for j, n in enumerate(pg['names']):
            if j in pg['chair']: votes[n] = {'orig': None, 'std': '議長'}; cnt['議長'] = cnt.get('議長', 0) + 1; continue
            o = cells.get(j)
            std = {'○': '賛成', '×': '反対', '－': '退席', 'ー': '退席', '−': '退席', '欠': '欠席', '除': '除斥'}.get(o)
            if o == '継': votes[n] = {'orig': '継続', 'std': None}; chk.append('continued:' + n); continue
            if std is None: votes[n] = {'orig': None, 'std': None}; chk.append('blank:' + n); continue
            votes[n] = {'orig': o, 'std': std}; cnt[std] = cnt.get(std, 0) + 1
        items.append({'no': no, 'title': title, 'result_orig': res, 'counts': cnt, 'votes': votes, 'check': ' '.join(chk + ['title:text-layer']) or None})
    return {'label': label, 'issue': issue, 'source': {'file': os.path.basename(path), 'format': 'text-pdf-table', 'sha256': sha, 'kind': '大垣市議会だより「賛否が分かれた議案」', 'fetched_at': '2026-11-23', 'page': pg['page']},
            'members': members, 'items': items}

if __name__ == '__main__':
    for f in sys.argv[1:]:
        pg, st = parse(f)
        print(os.path.basename(f), st)
        if pg:
            print(' names', pg['names'], 'chair', pg['chair'])
            for no, title, res, cells in pg['items']:
                c = collections.Counter(cells.values()); print(' ', no, title[:24], res, dict(c))
