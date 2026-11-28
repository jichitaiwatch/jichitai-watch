"""土岐市議会「定例会賛否状況」(議案×議員, 縦書き氏名ヘッダ, 右端に審査結果)。
議長列＝全行で記号なしの列。ダッシュ'-'は議長ではなく、PDF内注記に氏名＋欠席があれば欠席、無ければ std=None（D-25）。
CLI: python3 -I toki.py <out.json> <pdf>..."""
import sys, re, json, hashlib, os
import pdfplumber
SYM = {'○': '賛成', '〇': '賛成', '◯': '賛成', '×': '反対', '✕': '反対', '欠': '欠席'}
DASH = set('-－―ー※')
NUM = re.compile(r'^((?:議|諮|請願|陳情|発議|発|認|報告|承認|同意|選)[^号]{0,4}?第?[0-9０-９]+号(?:[～〜][0-9０-９]+号)?)')

def cluster(xs, tol=4):
    xs = sorted(xs); out = []
    for x in xs:
        if out and x - out[-1][-1] <= tol: out[-1].append(x)
        else: out.append([x])
    return [sum(c) / len(c) for c in out]

def lines_of(cs, tol=3.5):
    cs = sorted(cs, key=lambda c: c['top']); out = []
    for c in cs:
        if out and abs(out[-1][0] - c['top']) <= tol: out[-1][1].append(c)
        else: out.append([c['top'], [c]])
    return [(t, ''.join(x['text'] for x in sorted(l, key=lambda x: x['x0']))) for t, l in out]

def parse_pdf(f):
    raw = open(f, 'rb').read(); sha = hashlib.sha256(raw).hexdigest()
    rows_all = []; names = None; label = None; notes = []
    with pdfplumber.open(f) as p:
        for pn, pg in enumerate(p.pages):
            chars = pg.chars
            text = pg.extract_text() or ''
            if label is None:
                m = re.match(r'((?:令和|平成)\S+?年第\d+回)(?:土岐市議会)?(定例会|臨時会)', text.split('\n')[0])
                if m: label = m.group(1) + m.group(2)
            for ln in text.split('\n'):
                if ln.startswith('※') or '欠席' in ln and ln not in notes: notes.append(ln)
            # header digit row y: row of chars '1' near x~398
            digs = [c for c in chars if c['text'].isdigit() and 380 < c['x0'] < 420 and 85 < c['top'] < 120]
            if not digs: continue
            dtop = min(c['top'] for c in digs)
            # first symbol row
            sy = [c for c in chars if (c['text'] in SYM or c['text'] in DASH) and c['x0'] > 380 and c['top'] > dtop + 40 and c['x0'] < 740]
            if not sy: continue
            first_top = min(c['top'] for c in sy)
            hdr = [c for c in chars if 388 < c['x0'] < 740 and dtop + 5 < c['top'] < first_top - 15 and c['text'].strip() and not c['text'].isdigit()]
            hx = [x for x in cluster([c['x0'] for c in hdr if c['text'] not in '審査結果'])]
            if len(hx) < 10: continue
            # drop 審査結果 column (rightmost, x>=730)
            hx = [x for x in hx if x < 730]
            cols = hx
            nm = []
            for x in cols:
                cc = sorted([c for c in hdr if abs(c['x0'] - x) < 4], key=lambda c: c['top'])
                nm.append(''.join(c['text'] for c in cc))
            if names is None: names = nm
            elif len(nm) != len(names): continue
            pitch = (cols[-1] - cols[0]) / (len(cols) - 1)
            left = cols[0] - pitch * 0.5; resx = cols[-1] + pitch * 0.9
            sy = [c for c in sy if c['x0'] < resx]
            # row anchors: lines in left region starting with a number
            L = [c for c in chars if c['x0'] < left and c['top'] > first_top - 10 and c['text'].strip() and c['top'] < 560]
            ln = lines_of(L)
            starts = [t for t, s in ln if NUM.match(s.replace(' ', ''))]
            for i, t in enumerate(starts):
                lo = (starts[i-1] + t) / 2 if i else t - 14
                hi = (t + starts[i+1]) / 2 if i + 1 < len(starts) else t + 30
                band = [c for c in chars if lo <= c['top'] < hi]
                tl = lines_of([c for c in band if c['x0'] < left])
                joined = [s for _, s in tl]
                # number line = the one matching NUM nearest t
                numi = min((k for k, (tt, s) in enumerate(tl) if NUM.match(s.replace(' ', ''))), key=lambda k: abs(tl[k][0] - t))
                s0 = tl[numi][1].replace(' ', '')
                m = NUM.match(s0); no = m.group(1)
                rest = [s0[m.end():]] + [s for k, (tt, s) in enumerate(tl) if k != numi]
                title = ''.join(x.strip() for x in rest).replace('　', '')
                res = ''.join(s for _, s in lines_of([c for c in band if c['x0'] >= resx - 5]))
                mm = re.match(r'^(.*?（[^）]*）)', res)
                res = mm.group(1) if mm else res
                vs = {}
                for c in band:
                    if (c['text'] in SYM or c['text'] in DASH) and left < c['x0'] < resx - 5 and c['text'] not in ('欠',) or (c['text'] == '欠' and left < c['x0'] < resx - 5 and c['top'] > first_top - 5):
                        k = min(range(len(cols)), key=lambda j: abs(cols[j] - c['x0']))
                        if abs(cols[k] - c['x0']) < pitch * 0.55: vs[k] = c['text']
                rows_all.append((pn + 1, no, title, res, vs))
    return label, names, rows_all, sha, notes

FW = str.maketrans('０１２３４５６７８９', '0123456789')
KIND = [('除斥', '除斥'), ('棄権', '棄権'), ('欠席', '欠席')]

def parse_notes(notes, names):
    out = []
    for n in notes:
        t = n.translate(FW)
        kind = next((v for k, v in KIND if k in t), None)
        if not kind: continue
        toks = re.findall(r'([一-龥々]{1,5})議員', t)
        spec = []
        for m in re.finditer(r'議第(\d+)号(?:\s*[～〜]\s*議第(\d+)号)?', t):
            lo = int(m.group(1)); hi = int(m.group(2)) if m.group(2) else lo
            spec.append((lo, hi))
        for tk in toks:
            if tk.endswith('本会'): continue
            c = [i for i, nm in enumerate(names) if nm.startswith(tk)]
            if len(c) == 1: out.append((c[0], kind, spec or None))
    return out

def applies(spec, no):
    if spec is None: return True
    m = re.match(r'^議第(\d+)号', (no or '').translate(FW))
    return bool(m) and any(lo <= int(m.group(1)) <= hi for lo, hi in spec)

def build(f):
    label, names, rows, sha, notes = parse_pdf(f)
    if names is None: return {'label': label, 'source': {'file': os.path.basename(f)}, 'members': [], 'items': [], '_notes': notes, '_chair': []}
    ncol = len(names)
    nrules = parse_notes(notes, names)
    def explained(k, no):
        for kk, kind, spec in nrules:
            if kk == k and applies(spec, no): return kind
        return None
    # chair = column blank (after notes) in >= 80% of rows
    blank = [0] * ncol
    for r in rows:
        for k in range(ncol):
            if r[4].get(k) is None and explained(k, r[1]) is None: blank[k] += 1
    chair = [k for k in range(ncol) if rows and blank[k] >= 0.8 * len(rows)]
    seen = set(); items = []
    for pn, no, title, res, vs in rows:
        if not vs and no in seen: continue
        seen.add(no)
        votes = {}; cnt = {}; chk = []
        for k in range(ncol):
            o = vs.get(k)
            ex = explained(k, no)
            if o is None or o in DASH:
                if o is None and k in chair: o2, s = '議長', '議長'
                elif ex: o2, s = o, ex
                else:
                    o2, s = o, None; chk.append(('dash:%d' if o else 'blank:%d') % (k + 1))
            else: o2, s = o, SYM[o]
            votes[str(k + 1)] = {'orig': o2, 'std': s}
            key = s if s else '不明'
            cnt[key] = cnt.get(key, 0) + 1
        if not title: chk.append('no-title')
        items.append({'no': no, 'title': title or None, 'result_orig': res or None, 'counts': cnt, 'votes': votes, 'check': ','.join(chk) or None})
    return {'label': label, 'issue': None,
            'source': {'file': os.path.basename(f), 'format': 'text-pdf-table', 'sha256': sha, 'kind': '土岐市議会「賛否状況」', 'fetched_at': '2026-11-22', 'page': '1-%d' % max([r[0] for r in rows] or [1])},
            'members': [{'seat': i + 1, 'name': n} for i, n in enumerate(names)], 'items': items, '_notes': notes, '_chair': [c + 1 for c in chair]}

if __name__ == '__main__':
    S = [build(f) for f in sys.argv[2:]]
    json.dump(S, open(sys.argv[1], 'w'), ensure_ascii=False, indent=1)
    for s in S:
        print(s['source']['file'][:4], s['label'], len(s['members']), 'chair', s['_chair'], len(s['items']), 'chk', sum(1 for i in s['items'] if i['check']))
