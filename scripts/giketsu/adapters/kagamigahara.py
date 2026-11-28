"""各務原市「賛否が分かれた議案」(○×, －=議長, 縦書き氏名ヘッダ, 24名)。
CLI: python3 -I kagamigahara.py <out.json> <pdf>..."""
import sys, re, json, hashlib, os, unicodedata
import pdfplumber
SYM = {'○': '賛成', '×': '反対', '－': '議長', 'ー': '議長', '−': '議長', '欠': '欠席', '除': '除斥'}

def nk(x): return unicodedata.normalize('NFKC', x)

def parse(f):
    raw = open(f, 'rb').read(); sha = hashlib.sha256(raw).hexdigest()
    with pdfplumber.open(f) as p:
        pg = p.pages[0]; chars = pg.chars; text = nk(pg.extract_text() or '')
    m = re.search(r'賛否が分かれた議案\s*[（(]\s*(令和\d+年\d+月(?:定例会|臨時会))', text)
    label = m.group(1) if m else None
    d = re.search(r'[（(]R(\d+)\.(\d+)\.(\d+)議決分', text)
    decided = f'令和{d.group(1)}年{d.group(2)}月{d.group(3)}日' if d else None
    ox = [c for c in chars if c['text'] in '○×']
    # 行: ○×を3個以上含む帯
    bands = []
    for c in sorted(ox, key=lambda c: c['top']):
        if bands and abs(bands[-1][0]['top'] - c['top']) < 3: bands[-1].append(c)
        else: bands.append([c])
    bands = [b for b in bands if len(b) >= 3]
    # 列: ○×のx中心を集約（最多の行で幅を決める）
    xs = sorted((c['x0'] + c['x1']) / 2 for b in bands for c in b)
    cols = []
    for x in xs:
        if cols and x - cols[-1][-1] < 3: cols[-1].append(x)
        else: cols.append([x])
    cols = [sum(c) / len(c) for c in cols]
    # 列: ○×の列間隔の最小値を等間隔グリッドに。端は欠・除・－の位置まで延長
    dif = [b2 - a2 for a2, b2 in zip(cols, cols[1:]) if b2 - a2 > 6]
    pitch = min(dif)
    sx = [(c['x0'] + c['x1']) / 2 for c in chars if c['text'] in SYM and c['top'] > bands[0][0]['top'] - 3 and (c['x0'] + c['x1']) / 2 > cols[0] - pitch * 0.6]
    lo_x, hi_x = min(cols[0], min(sx)), max(cols[-1], max(sx))
    n = round((hi_x - lo_x) / pitch) + 1
    cols = [lo_x + k * pitch for k in range(n)]
    bands = [b for b in bands if b[0]['top'] > 100]
    first = bands[0][0]['top']
    x0 = cols[0] - pitch / 2
    names = []
    for cx in cols:
        cc = [c for c in chars if abs((c['x0'] + c['x1']) / 2 - cx) < pitch * 0.4 and first - 86 < c['top'] < first - 2 and c['text'].strip()]
        cc.sort(key=lambda c: c['top'])
        names.append(''.join(c['text'] for c in cc))
    anchor = [c for c in chars if c['text'] == '案' and c['x0'] < 60 and c['top'] > 80]
    ytop = min(c['top'] for c in anchor) if anchor else first - 90
    gx = [c['x1'] for c in chars if c['text'] == '号' and c['x0'] < x0 - 100 and ytop - 5 < c['top'] < ytop + 12]
    xtitle = (min(gx) + 4) if gx else x0 - 300
    tops = [min(c['top'] for c in b) for b in bands]
    cells = [c for c in chars if c['text'] in SYM and c['top'] > first - 3 and (c['x0'] + c['x1']) / 2 > x0]
    chair_col = None
    for c in cells:
        if c['text'] in '－ー−': chair_col = min(range(len(cols)), key=lambda j: abs(cols[j] - (c['x0'] + c['x1']) / 2)); break
    items = []
    for i, t in enumerate(tops):
        lo = (tops[i-1] + t) / 2 if i else t - 12
        hi = (t + tops[i+1]) / 2 if i + 1 < len(tops) else t + 22
        lc = [c for c in chars if lo < c['top'] < hi and c['x1'] < x0 - 1 and c['text'].strip()]
        no = ''.join(c['text'] for c in sorted([c for c in lc if c['x0'] < xtitle], key=lambda c: (round(c['top']/3), c['x0'])))
        title = ''.join(c['text'] for c in sorted([c for c in lc if c['x0'] >= xtitle], key=lambda c: (round(c['top']/3), c['x0'])))
        row = {}
        for c in cells:
            if abs((c['top'] + c['bottom']) / 2 - (t + 5)) < 7 or abs(c['top'] - t) < 4:
                j = min(range(len(cols)), key=lambda k: abs(cols[k] - (c['x0'] + c['x1']) / 2))
                if abs(cols[j] - (c['x0'] + c['x1']) / 2) < pitch * 0.45: row[j] = c['text']
        votes = {}; cnt = {}; chk = []
        for j in range(len(cols)):
            o = row.get(j)
            if o is None and j == chair_col: sv, o2 = '議長', None; chk.append('chair-merged')
            elif o is None: sv, o2 = None, None; chk.append(f'blank:{j+1}')
            else: sv, o2 = SYM[o], o
            votes[str(j+1)] = {'orig': o2, 'std': sv}
            if sv: cnt[sv] = cnt.get(sv, 0) + 1
        items.append({'no': no or None, 'title': title or None, 'result_orig': None, 'counts': cnt, 'votes': votes, 'check': ' '.join(chk) or None})
    return {'label': label, 'issue': None, 'decided': decided,
            'source': {'file': os.path.basename(f), 'format': 'text-pdf-table', 'sha256': sha, 'kind': '各務原市議会「賛否が分かれた議案」', 'fetched_at': '2026-11-23', 'page': 1},
            'members': [{'seat': i+1, 'name': n} for i, n in enumerate(names)], 'items': items}

def resolve_names(S, seed=()):
    """PDFごとに見出し(縦書き)の位置が違い、会派名の混入や先頭文字の欠落がある。複数ファイルで一致して現れる氏名を既知名簿として照合し直す。
    既知名の末尾一致(混入)・既知名が末尾一致(欠落)で一意に決まる場合のみ置換。決まらなければそのまま残し check に記録。"""
    from collections import Counter
    cnt = Counter(m['name'] for s in S for m in s['members'])
    known = {n for n, c in cnt.items() if re.fullmatch(r'[\u4e00-\u9fff々ぁ-んァ-ヶ]{3,6}', n) and c >= 2}
    known = {n for n in known if not any(k != n and n.endswith(k) for k in seed)} | set(seed)
    for s in S:
        for m in s['members']:
            n = m['name']
            if n in known: continue
            c1 = [k for k in known if n.endswith(k)]
            c2 = [k for k in known if k.endswith(n) and len(n) >= 1]
            if c1: m['name'] = max(c1, key=len)
            elif len(c2) == 1: m['name'] = c2[0]
            else: m['name_check'] = 'unresolved:' + n
    return S

if __name__ == '__main__':
    seed = []
    try:
        seed = [m['name'] for ss in json.load(open(os.path.join(os.path.dirname(__file__), '../../../data/giketsu/21/212130.json'), encoding='utf-8'))['sessions'] for m in ss['members']]
    except Exception: pass
    S = resolve_names([parse(f) for f in sys.argv[2:]], seed)
    skipped = [(s['source']['file'], s['label'], len(s['members'])) for s in S if len(s['members']) < 20 or any('name_check' in m for m in s['members'])]
    for x in skipped: print('SKIP', x)
    S = [s for s in S if len(s['members']) >= 20 and not any('name_check' in m for m in s['members'])]
    json.dump(S, open(sys.argv[1], 'w'), ensure_ascii=False, indent=1)
    for s in S:
        print(s['label'], s['decided'], [m['name'] for m in s['members']])
        for i in s['items']: print('  ', i['no'], i['title'], i['counts'], i['check'])
