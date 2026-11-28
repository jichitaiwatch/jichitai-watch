"""可児市議会 議案議決結果ページ(HTML表)。表1=全議案の結果記号(◎全会一致/○賛成多数/×否決)、
表2=全会一致以外の議員別賛否(○●欠‐ 議長)。CLI: python3 -I kani.py <out.json> <html>..."""
import sys, re, json, hashlib, html, os, unicodedata
STD = {'○': '賛成', '●': '反対', '×': '反対', '欠': '欠席', '‐': '議長', '-': '議長', '－': '議長', '–': '議長', '‑': '議長', '除': '除斥', '退': '退席', '棄': '棄権'}

def nk(x): return unicodedata.normalize('NFKC', x).replace('第', '')

def cells(tr):
    return [re.sub(r'\s+', '', html.unescape(re.sub(r'<[^>]+>', '', c))).strip()
            for c in re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>', tr, re.S)]

def parse(f):
    raw = open(f, 'rb').read(); t = raw.decode('utf-8', 'ignore')
    sha = hashlib.sha256(raw).hexdigest()
    s = html.unescape(re.sub(r'<[^>]+>', '\n', re.sub(r'<script.*?</script>|<style.*?</style>', '', t, flags=re.S)))
    s = re.sub(r'\n\s*\n+', '\n', s)
    i = s.find('議案議決結果')
    label = unicodedata.normalize('NFKC', s[i + 6:].split('\n')[1]).strip() if i >= 0 else None
    label = re.sub(r'\s+', '', label or '')
    url = (re.search(r'rel="canonical" href="([^"]+)"', t) or [None, None])[1]
    tbs = re.findall(r'<table.*?</table>', t, flags=re.S)
    res = {}; order = []
    if tbs:
        for r in re.findall(r'<tr.*?</tr>', tbs[0], flags=re.S)[1:]:
            c = cells(r)
            if len(c) >= 3 and c[1]:
                res[c[1]] = (c[0], c[2], c[3] if len(c) > 3 else None); order.append(c[1])
    members = []; votes = {}
    if len(tbs) > 1:
        rows = [cells(r) for r in re.findall(r'<tr.*?</tr>', tbs[1], flags=re.S)]
        hdr = rows[0][1:]
        for k, n in enumerate(hdr):
            members.append({'seat': k + 1, 'name': n})
        for r in rows[1:]:
            if len(r) == len(hdr) + 1: votes[nk(r[0])] = r[1:]
    return dict(label=label, url=url, sha=sha, file=os.path.basename(f), res=res, order=order, members=members, votes=votes)

def build(files):
    sessions = []
    for f in files:
        p = parse(f)
        mem = p['members']
        vac = {m['seat'] for m in mem if m['name'].replace('　', '') == '欠員'}
        items = []
        for no in p['order']:
            sym, title, cmt = p['res'][no]
            it = {'no': no, 'title': title, 'committee': cmt, 'result_orig': sym, 'counts': {}, 'votes': {}, 'check': None}
            v = p['votes'].get(nk(no)); note = None
            if v is None and '修正部分' in no and '修正部分を除く' not in no:
                it['title'], it['committee'], it['no'] = no, title, ('議案第1号（修正部分）' if '一般会計予算' in no else no)
                base = re.match(r'.*?(議案第?\d+号)', ''.join(k for k in p['order'] if '号' in k and '修正' not in k and '予算' not in k) or '')
                v = p['votes'].get(nk(no)) or next((val for k, val in p['votes'].items() if k.endswith('(修正部分)') or k.endswith('（修正部分）')), None)
            if v is None and '修正部分を除く' in ''.join(p['votes']) and nk(no) in ('議案1号',):
                v = next((val for k, val in p['votes'].items() if '修正部分を除く' in k), None)
            if v is None and p['votes'] and sym not in ('◎',):
                num = re.search(r'(\d+)号', nk(no))
                cand = [k for k in p['votes'] if num and re.search(r'(?<!\d)' + num.group(1) + '号$', k)]
                if len(cand) == 1 and sum(1 for k in p['order'] if num and re.search(r'(?<!\d)' + num.group(1) + '号$', nk(k))) == 1:
                    v = p['votes'][cand[0]]; note = 'key_mismatch:' + cand[0]
                else:
                    it['check'] = 'no_member_row'
            if note: it['check'] = note
            if v:
                for m, o in zip(mem, v):
                    if m['seat'] in vac: continue
                    std = STD.get(o)
                    it['votes'][str(m['seat'])] = {'orig': o, 'std': std}
                    if std: it['counts'][std] = it['counts'].get(std, 0) + 1
                    else: it['check'] = (it['check'] or '') + f'unk:{m["seat"]}={o} '
            items.append(it)
        sessions.append({'label': p['label'], 'source': {'file': p['file'], 'format': 'html-table', 'sha256': p['sha'],
            'kind': 'url', 'page_url': p['url'], 'fetched_at': '2026-11-22'},
            'members': [m for m in mem if m['seat'] not in vac], 'vacant_seats': sorted(vac) or None, 'items': items,
            'has_member_votes': bool(p['votes'])})
    return sessions

if __name__ == '__main__':
    out = sys.argv[1]; ss = build(sys.argv[2:])
    json.dump({'area_code': '212148', 'council': '可児市議会', 'schema': 'giketsu-v0-draft',
        'granularity': '賛否が分かれた議案のみ議員別', 'roster_verified': False,
        'legend_note': '可児市議会「議案議決結果」ページの表を直接読み取り。◎全会一致/○賛成多数/×否決。議員別賛否は全会一致以外の議案のみ掲載（○賛成/●反対/欠欠席/‐議長）。全会一致の議案は議員別の記載なし。',
        'sessions': ss}, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
