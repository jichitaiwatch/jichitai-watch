"""書き写し（data/giketsu/transcribe/<code>/transcribed.csv）から、御嵩町の第119〜163号と関ケ原町の画像PDF4会期を
data/giketsu/21/<code>.json に足す（2026-12-12）。書き写しは Grok と Gemini が独立に作り、食い違いを原本で確かめて1つにした
（docs/giketsu-sanpi-survey-20261118.md）。何度実行しても同じ結果になる（同じ資料の会期は置き換える）。
使い方（リポジトリ直下）: set "PYTHONUTF8=1" && python -I scripts/giketsu/gap_transcribed_build.py <資料のフォルダ（files.tsv がある）>"""
import csv, json, os, re, sys, unicodedata, collections

INPUT = sys.argv[1]
FILES = {r['ファイル']: r for r in csv.DictReader(open(os.path.join(INPUT, 'files.tsv'), encoding='utf-8'), delimiter='\t')}
STD = {'○': '賛成', '〇': '賛成', '賛': '賛成', '×': '反対', '否': '反対', '欠': '欠席', '－': '議長', '―': '議長', '-': '議長', '−': '議長'}


def nz(s):
    return re.sub(r'[\s　]', '', unicodedata.normalize('NFKC', s or ''))


def label_of(printed):
    t = nz(printed).replace('関ケ原町議会', '')
    m = re.fullmatch(r'((?:令和|平成)(?:元|\d+)年)度?(第\d+回)(定例会|臨時会)', t)
    if not m:
        raise SystemExit(f'会期名が読めない: {printed}')
    return ''.join(m.groups()), '年度' in t


def era_year(label):
    m = re.match(r'(令和|平成)(元|\d+)年', label)
    return (2018 if m[1] == '令和' else 1988) + (1 if m[2] == '元' else int(m[2]))


def sessions_of(code, kind, fmt):
    rows = list(csv.DictReader(open(f'data/giketsu/transcribe/{code}/transcribed.csv', encoding='utf-8')))
    grouped = collections.OrderedDict()
    for r in rows:
        lab, nendo = label_of(r['会期名'])
        grouped.setdefault((r['ファイル'], lab), []).append((r, nendo))
    out = []
    for (fn, lab), rs in grouped.items():
        names = []
        for r, _ in rs:
            for p in filter(None, r['議員別の賛否'].split(';')):
                name = nz(p.split('=', 1)[0])
                if name not in names:
                    names.append(name)
        members = [{'seat': i + 1, 'name': n} for i, n in enumerate(names)]
        seat = {n: str(i + 1) for i, n in enumerate(names)}
        items = []
        for r, _ in rs:
            it = {'no': r['議案番号'], 'title': r['件名'], 'result_orig': r['結果'] or None}
            d = nz(r['議決日'])
            if d:
                if '年' not in d:
                    d = lab[:lab.index('年') + 1] + d
                it['date'] = d
            if r['表の注記']:
                it['note'] = f'資料の注記「{r["表の注記"]}」'
            if r['議員別の賛否']:
                votes = {}
                for p in filter(None, r['議員別の賛否'].split(';')):
                    name, sym = p.split('=', 1)
                    sym = sym.strip()
                    votes[seat[nz(name)]] = {'orig': sym, 'std': STD[sym]}
                if len(votes) != len(names):
                    raise SystemExit(f'名簿と記号の数が合わない: {fn} {r["議案番号"]} {len(votes)}/{len(names)}')
                it['votes'] = votes
                it['counts'] = dict(collections.Counter(v['std'] for v in votes.values()))
            it['check'] = None
            items.append(it)
        meta = FILES[fn]
        s = {'label': lab, 'year': era_year(lab),
             'source': {'file': fn, 'format': fmt, 'sha256': meta['sha256'], 'kind': kind, 'url': meta['元のURL'],
                        'fetched_at': '2026-12-11', 'page': '・'.join(sorted({r['PDFページ'] for r, _ in rs}, key=int))},
             'members': members, 'items': items}
        notes = []
        if any(n for _, n in rs):
            notes.append(f'資料の見出しは「{rs[0][0]["会期名"]}」（「年度」と書かれている）。会期名は暦の年で付けた')
        legends = sorted({r['凡例'] for r, _ in rs if r['凡例']})
        if legends:
            notes.append('賛否の表の凡例：' + ' ／ '.join(legends))
        elif members:
            notes.append('賛否の表に凡例の記載なし（「賛」「否」の字）')
        c = collections.Counter(i['no'] for i in items)
        dup = [k for k, v in c.items() if v > 1 and k]
        if dup:
            notes.append('資料に同じ議案番号（' + '・'.join(dup) + '）の行が2つ以上ある。資料のまま取り込んだ')
        if notes:
            s['notes'] = notes
        out.append(s)
    return out


def order_key(s):
    """新しい順に並べる鍵。定例会は回ごとの月ではなく資料の号→会期内の日付で比べる。"""
    m = re.search(r'第(\d+)回(定例会|臨時会)', s['label'])
    dates = [nz(i.get('date', '')) for i in s['items'] if i.get('date')]
    month = None
    for d in dates:
        mm = re.search(r'年(\d+)月', d)
        if mm:
            month = int(mm[1])
            break
    if month is None:
        month = {1: 3, 2: 6, 3: 9, 4: 12}.get(int(m[1]), 12)
    return (s.get('year') or era_year(s['label']), month, m[2] == '定例会', int(m[1]))


def write(path, d):
    json.dump(d, open(path, 'w', encoding='utf-8', newline='\n'), ensure_ascii=False, indent=1)


def set_coverage(code, text):
    p = 'data/giketsu/sources.json'
    t = open(p, encoding='utf-8', newline='').read()
    i = t.index(f'"area_code": "{code}"')
    j = t.index('"coverage":', i)
    k = t.index('\n', j)
    t = t[:j] + '"coverage": ' + json.dumps(text, ensure_ascii=False) + t[k:]
    json.loads(t)
    open(p, 'w', encoding='utf-8', newline='').write(t)


# 御嵩町：第118号まで（取り込み済み）の後ろに、第119〜163号の会期を足す
p = 'data/giketsu/21/215210.json'
d = json.load(open(p, encoding='utf-8'))
new = sessions_of('215210', 'みたけ議会だより「審議結果」', 'text-pdf-transcribed')
new.sort(key=order_key, reverse=True)
labels = {s['label'] for s in new}
old = [s for s in d['sessions'] if not s['source']['file'].startswith('mitake-')]
if labels & {s['label'] for s in old}:
    raise SystemExit(f'取り込み済みの会期と重なる: {labels & {s["label"] for s in old}}')
d['sessions'] = new + old
d['granularity'] = '議案×議決結果。議員別の賛否は、議会だよりに賛否の表がある議案だけ'
d['legend_note'] = ('みたけ議会だよりの「審議結果」と賛否の表（○賛成 ×反対 欠欠席 －議長のため採決に加わらない）。'
                    '平成27年第2回定例会までは賛否の表の行が議案番号のまとまりで、議案名は表になく空欄。'
                    '平成27年第3回定例会からは議案ごとの件名と結果で、議員別の賛否は表が載った議案だけ（表の無い議案に賛否を付けていない）。')
write(p, d)
ni = sum(len(s['items']) for s in d['sessions'])
nv = sum(1 for s in new for i in s['items'] if i.get('votes'))
set_coverage('215210', f'みたけ議会だよりを取込（{len(d["sessions"])}会期・{ni}行。平成23年第4回〜令和8年第4回臨時会）。第103〜118号は「賛否一覧」の表（議案番号のまとまり単位、議案名なし）、'
             f'第119〜163号は「審議結果」の表（{len(new)}会期・{sum(len(s["items"]) for s in new)}件。うち議員別の賛否の表がある議案は{nv}件）。'
             '令和2年第3回定例会（第139号）は議案ごとの表が号に載っておらず未取込。ほかにも、議会日誌などに開催の記載だけがあり表の載っていない臨時会がある。2011年以前の号は議員別の表なし。')
print('215210', len(new), sum(len(s['items']) for s in new), nv, '->', len(d['sessions']), ni)

# 関ケ原町：画像だけのPDF 4会期
p = 'data/giketsu/21/213624.json'
d = json.load(open(p, encoding='utf-8'))
new = sessions_of('213624', '町公表「会議結果」', 'image-pdf-transcribed')
for s in new:
    s['notes'] = s.get('notes', []) + ['文字の無い画像のPDFを目で読んで書き写した']
keep = [s for s in d['sessions'] if not s['source']['file'].startswith('sekigahara-')]
k = lambda s: (s['year'], int(re.search(r'第(\d+)回', s['label'])[1]))
d['sessions'] = sorted(keep + new, key=k, reverse=True)
write(p, d)
ni = sum(len(s['items']) for s in d['sessions'])
set_coverage('213624', f'町公表「会議結果」を取込（{len(d["sessions"])}会期・{ni}議案。平成29年第1回定例会〜令和8年第5回。議案番号・件名・議決月日・結果のみ。議員別の賛否は資料に無い）。'
             '町の「本会議の審議内容」ページに載る60会期（2026-12-11 時点）はすべて取込済み（令和6年の4会期は画像のPDFからの書き写し）。平成29年第4回定例会は同ページに載っていない。')
print('213624', len(new), sum(len(s['items']) for s in new), '->', len(d['sessions']), ni)
