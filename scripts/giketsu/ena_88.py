"""恵那市（212105）の議会だより第88号「議決結果（採決が分かれたもの）」を足す（2026-12-13）。
既存の会期と同じ形（賛否のキーは氏名）。使い方（リポジトリ直下）: python -X utf8 -I scripts\\giketsu\\ena_88.py [--write]"""
import collections
import glob
import hashlib
import json
import os
import re
import sys

import pdfplumber

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, 'data', 'giketsu', '21', '212105.json')
STD = {'○': '賛成', '×': '反対', '欠席': '欠席', '退席': '退席', '除斥': '除斥', '議長': '議長'}


def keep(s):
    return re.sub(r'\s+', '', s or '')


def main():
    raw = open(OUT, encoding='utf-8', newline='').read()
    d = json.loads(raw)
    assert all(s['issue'] != 88 for s in d['sessions'])
    path = glob.glob(os.path.join(ROOT, '_ai-out', 'gifu-new-20261212-grok', '212105', '**', 'gd88.pdf'), recursive=True)[0]
    with pdfplumber.open(path) as pdf:
        t = pdf.pages[4].find_tables()[0].extract()
    head = next(r for r in t if sum(1 for c in r if c and '\n' in c) >= 15)
    cols = [i for i, c in enumerate(head) if c and '\n' in c]
    names = [keep(head[i]) for i in cols]
    assert names == [m['name'] for m in d['sessions'][0]['members']][:len(names)] or len(names) == 18, names
    res_i = cols[0] - 1
    items = []
    for r in t[t.index(head) + 1:]:
        syms = [keep(r[i]) for i in cols]
        assert all(s in STD for s in syms), r
        title = keep(r[res_i - 1])
        votes = {n: {'orig': s, 'std': STD[s]} for n, s in zip(names, syms)}
        items.append({'no': None, 'title': title, 'result_orig': keep(r[res_i]), 'counts': dict(collections.Counter(v['std'] for v in votes.values())), 'votes': votes, 'check': None})
    old = d['sessions'][0]
    s = {'label': '議会だより第88号', 'issue': 88,
         'source': {'file': 'gd88.pdf', 'format': 'text-pdf-table', 'sha256': hashlib.sha256(open(path, 'rb').read()).hexdigest(),
                    'kind': old['source']['kind'], 'fetched_at': '2026-12-12'},
         'members': [{'seat': i + 1, 'name': n} for i, n in enumerate(names)], 'items': items, 'year': 2026, 'year_basis': old['year_basis']}
    for i in items:
        print(i['title'], i['result_orig'], i['counts'])
    d['sessions'].insert(0, s)
    if '--write' in sys.argv:
        text = json.dumps(d, ensure_ascii=False, separators=(',', ':')) if raw.startswith('{"') else json.dumps(d, ensure_ascii=False, indent=1) + raw[len(raw.rstrip('\n')):]
        open(OUT, 'w', encoding='utf-8', newline='').write(text)
        print('書き込んだ')


main()
