"""恵那市議会だより複数号 → 議員別賛否 sessions。ena.run() の素の抽出を、既知名簿で名前補完・列検証して組み立てる。
使い方: python3 -I ena_build.py <出力json> <議会だよりpdf...>
名前が名簿に一意に決まらない表、列数と記号数が合わない表は取り込まず stderr に出す（推定で埋めない）。"""
import sys, re, json, hashlib, os, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ena
GROUP = '公市政共党無リ'
FIX = {}   # (号, ページ, その頁で議案名を読めなかった行の通し番号) → 画像で読んだ議案名
BAD = []
STD = {'○': '賛成', '×': '反対', '議長': '議長', '除斥': '除斥', '欠': '欠席', '－': '棄権'}

def clean(x):
    x = re.sub(r'[議長除斥]+$', '', x)
    return x

def strip_group(x):
    # 会派名（公・市・政・共・無・リ 等）の1字が前に混入。名簿に決まる場合だけ使う
    return x[1:] if len(x) >= 3 and x[0] in GROUP else x

def build(paths):
    raws = []
    for f in paths:
        m = re.search(r'第(\d+)号', os.path.basename(f))
        raws.append((int(m.group(1)), f, ena.run(f)))
    cnt = collections.Counter()
    for _, _, r in raws:
        for t in r:
            for x in t['names']:
                x = clean(x)
                for y in {x, strip_group(x)}:
                    if len(y) >= 2 and re.fullmatch(r'[一-鿿々]+', y) and not y.startswith('結果') and y not in ('名係', '果可', '果認'): cnt[y] += 1
    full = {n for n, c in cnt.items() if c >= 2}
    full = {n for n in full if not (strip_group(n) != n and strip_group(n) in full)}   # 会派名混入形を除く
    full = {n for n in full if not any(k != n and k.endswith(n) for k in full)}   # 先頭欠落の断片を除く
    full -= {'結果可', '結果認', '結果承', '結果否'}
    def res(x):
        x = clean(x)
        sg = strip_group(x)
        if sg != x and cnt.get(sg, 0) >= 2: x = sg
        if x in full: return x
        c1 = [k for k in full if x.endswith(k)]
        if c1: return max(c1, key=len)
        if len(x) >= 2:
            c2 = [k for k in full if k.endswith(x)]
            if len(c2) == 1: return c2[0]
        return None
    sessions = []; skipped = []
    for issue, f, r in sorted(raws, key=lambda a: -a[0]):
        sha = hashlib.sha256(open(f, 'rb').read()).hexdigest()
        byp = collections.defaultdict(list)
        for t in r:
            if len(t['names']) >= 10: byp[t['page']].append(t)
        for page, ts in byp.items():
            items = []; roster = None; why = None
            for t in ts:
                nm = [res(x) for x in t['names']]
                k = 0
                while k < len(nm) and nm[k] is None: k += 1       # 先頭の「結果」見出し列
                names = nm[k:]; vals = t['vals'][k:]
                if None in names or len(set(names)) != len(names): why = f"p{page} 名前未解決 {[(a, b) for a, b in zip(t[chr(110)+chr(97)+chr(109)+chr(101)+chr(115)][k:], names) if b is None]} dup={len(set(names)) != len(names)}"; break
                if len(names) != 18: why = f'p{page} 列数{len(names)}（定数18に満たず列の取りこぼしの疑い）'; break
                if roster is None: roster = names
                elif roster != names: why = f'p{page} 表ごとに名簿が不一致'; break
                title = t['title'].strip()
                kk = (issue, page, sum(1 for i in items if i[0] == 'badtitle') + sum(1 for i in items if i[0] == 'fixed'))
                if kk in FIX: title = FIX[kk]; fixed = True
                else: fixed = False
                if not fixed and (len(title) < 8 or not re.match(r'(令和|平成|恵那|岐阜|市|指定|専決|日本|契約|財産|工事|リニア|請願|議員|会計)', title) or not re.search(r'(て|請願|予算.*|決算.*|認定.*|提出|件|号）?|園）|議員)$', title)): items.append(('badtitle', title, names, vals)); BAD.append((kk, title, ''.join(vals))); continue
                votes = {}; cnt = {}; chk = []
                for n, v in zip(names, vals):
                    s = STD.get(v)
                    if s is None and v and set(v) <= set('議長'): s, v = '議長', '議長'
                    elif s is None and v and set(v) <= set('除斥'): s, v = '除斥', '除斥'
                    elif s is None and v and '欠' in v: s, v = '欠席', v
                    if v == '?' or s is None: votes[n] = {'orig': None, 'std': None}; chk.append('unreadable:' + n)
                    else:
                        votes[n] = {'orig': v, 'std': s}; cnt[s] = cnt.get(s, 0) + 1
                items.append(('fixed' if fixed else 'ok', {'no': None, 'title': title, 'result_orig': None, 'counts': cnt, 'votes': votes, 'check': ' '.join(chk + ['title:image' if fixed else 'title:text-layer']) or None}))
            if why: skipped.append((issue, why)); continue
            ok = [i[1] for i in items if i[0] in ('ok', 'fixed')]
            nbad = sum(1 for i in items if i[0] == 'badtitle')
            if nbad: skipped.append((issue, f'p{page} 議案名を読めない行 {nbad}件（賛否は読めたが議案名が特定できず未取込）'))
            if ok:
                sessions.append({'label': f'議会だより第{issue}号' + (f'（p{page}）' if len(byp) > 1 else ''), 'issue': issue,
                                 'source': {'file': os.path.basename(f), 'format': 'text-pdf-table', 'sha256': sha, 'kind': '議会だより「議決結果（採決が分かれたもの）」', 'fetched_at': '2026-11-23', 'page': page},
                                 'members': [{'seat': i + 1, 'name': n} for i, n in enumerate(roster)], 'items': ok})
    return sessions, skipped

if __name__ == '__main__':
    S, sk = build(sys.argv[2:])
    json.dump(S, open(sys.argv[1], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for x in sk: print('SKIP', x, file=sys.stderr)
    print(len(S), 'sessions', sum(len(s['items']) for s in S), 'items')
