"""御嵩町 みたけ議会だより「議案の審議結果」(議案×議員, 縦書き氏名ヘッダ)。
CLI: python3 -I mitake.py <out.json> <pdf>...   (PDF内の全ページを走査)
D-25: 件名は表に無いので null（行ラベルを no に保持）。"""
import sys, re, json, hashlib, os
import pdfplumber
SYM = set('○×欠－−―◎●')
STD = {'○': '賛成', '×': '反対', '欠': '欠席', '－': '議長', '−': '議長', '―': '議長'}
RES = {'◎': '可決等', '●': '否決等'}

def dedupe(s):
    return ''.join(s[::2]) if len(s) % 2 == 0 and all(s[i] == s[i+1] for i in range(0, len(s), 2)) else s

def session_label(page):
    t = page.extract_text() or ''
    for ln in t.split('\n'):
        l = dedupe(ln.strip().replace(' ', ''))
        m = re.match(r'((?:平成|令和)\d+年第[０-９\d]+回(?:定例会|臨時会))', l.replace('　', ''))
        if m: return m.group(1).translate(str.maketrans('０１２３４５６７８９', '0123456789'))
    return None

def parse_page(page):
    chars = page.chars
    sym = [c for c in chars if c['text'] in SYM]
    rows = {}
    for c in sym:
        rows.setdefault(round(c['top'] / 3), []).append(c)
    rr = []
    for k, cs in sorted(rows.items()):
        # merge neighbours bands
        rr.append(cs)
    # merge adjacent bands
    merged = []
    for cs in rr:
        if merged and abs(merged[-1][0]['top'] - cs[0]['top']) < 4: merged[-1] += cs
        else: merged.append(list(cs))
    rows = [sorted(cs, key=lambda c: c['x0']) for cs in merged if sum(1 for c in cs if c['text'] != '◎' and c['text'] != '●') >= 8]
    if not rows: return None
    n = max(len(r) - 1 for r in rows)
    out = []
    prev_top = None
    tops = [r[0]['top'] for r in rows]
    nxt_tops = {tops[i]: tops[i+1] for i in range(len(tops) - 1)}
    for r in rows:
        body = r[-(n+1):]  # n votes + result
        if len(r) < n + 1: continue
        vs, res = body[:-1], body[-1]
        if res['text'] not in RES: continue
        top = r[0]['top']
        lo = (prev_top + top) / 2 if prev_top is not None else top - 14
        nxt = nxt_tops.get(top)
        hi = (top + nxt) / 2 if nxt else top + 14
        label_chars = [c for c in chars if lo < c['top'] + 0 < hi and c['x1'] <= vs[0]['x0'] - 1 and c['text'].strip()]
        label_chars.sort(key=lambda c: (round(c['top'] / 4), c['x0']))
        label = ''.join(c['text'] for c in label_chars).strip()
        if '第' not in label: label = ''
        prev_top = top
        out.append((top, label, vs, res))
    if not out: return None
    first_top = min(o[0] for o in out)
    cols = [c['x0'] + (c['x1'] - c['x0']) / 2 for c in out[0][2]]
    pitch = (cols[-1] - cols[0]) / (len(cols) - 1) if len(cols) > 1 else 20
    names = []
    for cx in cols:
        cc = [c for c in chars if abs((c['x0'] + c['x1']) / 2 - cx) < pitch * 0.45 and first_top - 140 < c['top'] < first_top - 2 and c['text'].strip()]
        cc.sort(key=lambda c: -c['top'])  # bottom-up, keep contiguous run
        run = []
        for c in cc:
            if run and run[-1]['top'] - c['bottom'] > 1.6 * (c['bottom'] - c['top']): break
            run.append(c)
        nm = ''.join(c['text'] for c in reversed(run)).lstrip('議員名')
        names.append(nm)
    return names, out

def main():
    outp, pdfs = sys.argv[1], sys.argv[2:]
    sessions = []
    for f in pdfs:
        raw = open(f, 'rb').read(); sha = hashlib.sha256(raw).hexdigest()
        with pdfplumber.open(f) as p:
            for pi, pg in enumerate(p.pages):
                try: r = parse_page(pg)
                except Exception as e: r = None
                if not r: continue
                names, rows = r
                items = []
                for top, label, vs, res in rows:
                    votes = {}; cnt = {}
                    for i, c in enumerate(vs):
                        s = STD.get(c['text']); votes[str(i + 1)] = {'orig': c['text'], 'std': s}
                        cnt[s] = cnt.get(s, 0) + 1
                    chk = None if label else 'no-label'
                    items.append({'no': label or None, 'title': None, 'result_orig': res['text'], 'counts': cnt, 'votes': votes, 'check': chk})
                sessions.append({'label': session_label(pg), 'issue': None,
                    'source': {'file': os.path.basename(f), 'format': 'text-pdf-table', 'sha256': sha, 'kind': 'みたけ議会だより「議案の審議結果」', 'fetched_at': '2026-11-22', 'page': pi + 1},
                    'members': [{'seat': i + 1, 'name': n} for i, n in enumerate(names)], 'items': items})
    json.dump(sessions, open(outp, 'w'), ensure_ascii=False, indent=1)
    for s in sessions:
        print(os.path.basename(s['source']['file'])[:3], s['source']['page'], s['label'], [m['name'] for m in s['members']], [(i['no'], i['result_orig'], i['counts'].get('反対', 0)) for i in s['items']])
main()
