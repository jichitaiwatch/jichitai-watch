"""坂祝町 議会だより（広報さかほぎ議会面）の議決結果。
(A) 議案×議員表: 結果記号(◎可決等/△修正可決/×否決)＋議員10列(○賛成/×反対/―議長/欠席は縦書き「欠席」)。行・列は文字座標で対応づける。
(B) 令和8年〜の一覧: 「議案第N号 件名 ◎可決」（賛否が分かれた議案のみ別途議員別表）。結果のみ記録し、議員別は表がある場合だけ。
CLI: python3 -I sakahogi.py <out.json> <pdf>..."""
import sys, re, json, hashlib, os, unicodedata
import pdfplumber
CIRC = '①②③④⑤⑥⑦⑧⑨⑩'
SYMS = '◎△×╳○―－—'
STD = {'○': '賛成', '×': '反対', '╳': '反対', '―': '議長', '－': '議長', '—': '議長', '欠席': '欠席'}
KEY = re.compile(r'^(議案|認定|同意|発議|承認|報告|諮問|請願|陳情)第([0-9０-９]+)号')
HEAD = re.compile(r'令和(\d+|元)年(?:坂祝町議会)?第(\d+)回(?:坂祝町議会)?(定例会|臨時会)')
END_OK = ('について', 'こと', '条例', '予算', '決算', '決算の認定', '協議', '選任', '任命', '推薦', 'ついて')

def nk(s): return unicodedata.normalize('NFKC', s)

def lines(pg):
    return pg.extract_text_lines(layout=False, strip=True, return_chars=True) if hasattr(pg, 'extract_text_lines') else []

def first_circ(pg):
    c0 = [c for c in pg.chars if c['text'] in CIRC]
    if not c0: return []
    t0 = min(c['top'] for c in c0)
    return sorted([c for c in c0 if abs(c['top'] - t0) < 4], key=lambda c: c['x0'])

def names_from(pg):
    ch = pg.chars
    circ = first_circ(pg)
    if len(circ) != 10: return None
    names = []
    for c in circ:
        cx = (c['x0'] + c['x1']) / 2
        col = [k for k in ch if k['text'] not in CIRC and k['text'] not in SYMS + '欠席' and not k['text'].isdigit() and abs((k['x0'] + k['x1']) / 2 - cx) < 6 and c['bottom'] - 1 < k['top'] < c['bottom'] + 62]
        col.sort(key=lambda k: k['top'])
        names.append(''.join(k['text'] for k in col).replace(' ', '').replace('　', ''))
    return names if all(2 <= len(n) <= 5 for n in names) else None

def parse(f):
    raw = open(f, 'rb').read(); sha = hashlib.sha256(raw).hexdigest(); ev = []
    with pdfplumber.open(f) as p:
        for pi, pg in enumerate(p.pages):
            ls = lines(pg)
            # 見出し・項番号行
            marks = []
            for l in ls:
                t = nk(l['text']).replace(' ', '').replace('　', '')
                m = HEAD.search(t)
                if m and ('は' in t[m.end():m.end() + 3] or '開催' in t or '日' in t[m.end():]):
                    marks.append((l['top'], 'H', f'令和{m.group(1)}年第{m.group(2)}回{m.group(3)}'))
                k = KEY.match(t)
                if k and l['x0'] < 140:
                    marks.append((l['top'], 'K', (t[:k.end()], t[k.end():], l)))
            circ = first_circ(pg)
            names = names_from(pg)
            if names: ev.append(('N', names, pi, min(c['top'] for c in circ)))
            # 列中心
            cols = None
            if len(circ) == 10: cols = [(c['x0'] + c['x1']) / 2 for c in circ]
            if cols:
                resx = cols[0] - 40
                res = [c for c in pg.chars if c['text'] in '◎△×╳' and resx - 14 < (c['x0'] + c['x1']) / 2 < cols[0] - 12 and c['top'] > min(x['top'] for x in circ) + 20]
                for r in sorted(res, key=lambda c: c['top']):
                    mid = (r['top'] + r['bottom']) / 2
                    row = []
                    absent_cols = {j for j, cx in enumerate(cols) if any(c['text'] in '欠席' and abs((c['x0'] + c['x1']) / 2 - cx) < 7 for c in pg.chars)}
                    mids = [(x['top'] + x['bottom']) / 2 for x in res]
                    for cx in cols:
                        cs = [c for c in pg.chars if abs((c['x0'] + c['x1']) / 2 - cx) < 7 and (
                              (c['text'] in SYMS and abs((c['top'] + c['bottom']) / 2 - mid) < 14) or
                              (c['text'] in '欠席' and abs((c['top'] + c['bottom']) / 2 - mid) < 24 and min(mids, key=lambda m: abs(m - (c['top'] + c['bottom']) / 2)) == mid))]
                        txt = ''.join(c['text'] for c in sorted(cs, key=lambda c: c['top']))
                        if not txt and cols.index(cx) in absent_cols: txt = '欠席'  # 縦に結合した「欠席」セル
                        row.append(txt)
                    ev.append(('R', r['text'], row, mid, pi))
            for top, kind, v in marks:
                ev.append((kind, v, top, pi))
    return sha, ev

def build(files):
    sessions = []; roster = None; cur_label = None
    for f in files:
        sha, ev = parse(f)
        src = {'file': os.path.basename(f), 'format': 'text-pdf-table', 'sha256': sha, 'kind': 'url', 'fetched_at': '2026-11-23'}
        byp = {}
        for e in ev:
            pi = e[2] if e[0] == 'N' else (e[3] if e[0] in 'HK' else e[4])
            byp.setdefault(pi, []).append(e)
        for pi in sorted(byp):
            es = byp[pi]
            for e in es:
                if e[0] == 'N': roster = e[1]
            # y順に H/K/R を処理
            seq = []
            for e in es:
                if e[0] == 'H': seq.append((e[2], 0, e))
                elif e[0] == 'K': seq.append((e[2], 1, e))
                elif e[0] == 'R': seq.append((e[3], 2, e))
            seq.sort(key=lambda x: (x[0], x[1]))
            cur_item = None
            for _, _, e in seq:
                if e[0] == 'H': cur_label = e[1]
                elif e[0] == 'K':
                    no, rest, l = e[1]
                    cur_item = {'no': no, 'title': rest}
                elif e[0] == 'R':
                    if roster is None or cur_label is None: continue
                    sess = next((s for s in sessions if s['label'] == cur_label), None)
                    if sess is None:
                        sess = {'label': cur_label, 'issue': os.path.basename(f), 'source': src, 'members': [{'seat': i + 1, 'name': n} for i, n in enumerate(roster)], 'items': []}
                        sessions.append(sess)
                    votes = {}; counts = {}; chk = []
                    for i, o in enumerate(e[2]):
                        o2 = o if o else None
                        s = STD.get(o2) if o2 else None
                        votes[str(i + 1)] = {'orig': o2, 'std': s}
                        if s: counts[s] = counts.get(s, 0) + 1
                        else: chk.append(f'blank:{i + 1}')
                    it = {'no': cur_item['no'] if cur_item else None, 'title': (cur_item or {}).get('title') or None, 'result_orig': e[1], 'counts': counts, 'votes': votes, 'check': ' '.join(chk) or None}
                    sess['items'].append(it); cur_item = None
    return sessions

LISTROW = re.compile(r'^(議案|認定|同意|発議|承認|報告)第([0-9]+)号(.*?)(◎|△|×|╳)\s*(可決|承認|同意|認定|否決|採択|修正可決|否認|不同意)?$')

def build_results_only(files):
    """令和8年〜の「議案番号 議案名 議決結果」一覧。議員別は載っていない（賛否が分かれた議案のみ別表）。結果のみ記録する。"""
    sessions = []
    for f in files:
        raw = open(f, 'rb').read(); sha = hashlib.sha256(raw).hexdigest()
        with pdfplumber.open(f) as p:
            txt = '\n'.join((pg.extract_text() or '') for pg in p.pages)
        t = nk(txt); label = None; items = []; pend = ''
        m = HEAD.search(t.replace(' ', ''))
        if m: label = f'令和{m.group(1)}年第{m.group(2)}回{m.group(3)}'
        for ln in t.split('\n'):
            ln2 = re.sub(r'\s+', '', ln)
            k = LISTROW.match(ln2)
            if k:
                items.append({'no': f'{k.group(1)}第{k.group(2)}号', 'title': (k.group(3) or '').strip() or None, 'result_orig': k.group(4) + (k.group(5) or ''), 'counts': {}, 'votes': {}, 'check': 'result_only'})
            elif KEY.match(ln2):
                pass
        note = '全員賛成' if re.search(r'全\d+議案は、?全員賛成', t.replace(' ', '')) else None
        if label and items:
            sessions.append({'label': label, 'issue': os.path.basename(f), 'source': {'file': os.path.basename(f), 'format': 'text-pdf-list', 'sha256': sha, 'kind': 'url', 'fetched_at': '2026-11-23'},
                'members': [], 'items': items, 'notes': note and ['議会だより記載: ' + re.search(r'全\d+議案は、?全員賛成[^。\n]*', t.replace(' ', '')).group(0)]})
    return sessions

if __name__ == '__main__':
    args = [a for a in sys.argv[2:] if a != '--results']
    split = sys.argv.index('--results') if '--results' in sys.argv else None
    tab = sys.argv[2:split] if split else sys.argv[2:]
    res = sys.argv[split + 1:] if split else []
    ss = build(tab)
    seen = set()
    for se in ss:
        un = []
        for it in se['items']:
            kk = (se['label'], it['no'], json.dumps(it['votes'], sort_keys=True))
            if kk in seen: continue
            seen.add(kk); un.append(it)
        se['items'] = un
    ss += build_results_only(res)
    json.dump({'area_code': '215015', 'council': '坂祝町議会', 'schema': 'giketsu-v0-draft', 'granularity': '議案×議員', 'roster_verified': False,
        'legend_note': '議会だより（広報さかほぎ議会面）の議決結果表を文字座標から読み取り。◎可決・認定・同意・採択／△修正可決／×否決等。議員別は○賛成/×反対/―議長（採決に加わらない）/欠席。',
        'sessions': ss}, open(sys.argv[1], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
