"""郡上市（212199）の未取込の文字のあるPDFを足す（2026-12-13）。
  - 「議員別採決結果一覧表」（平成24〜29年度）：読み方は gujo_text_rebuild.parse。印字の賛成数・反対数と記号の数を照らす。
  - 「議決結果」（令和8年第4・5回定例会。番号・件名・議決月日・結果と全会一致／賛成多数）。
点検：本文の行の「議案 ○号」などの番号が全部取れていること。
使い方（リポジトリ直下）: python -X utf8 -I scripts\\giketsu\\gujo_old_build.py [--write]
"""
import collections
import csv
import glob
import hashlib
import json
import os
import re
import sys
import unicodedata

import pdfplumber

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'giketsu'))
import gujo_text_rebuild as G                                          # noqa: E402

DIR = os.path.join(ROOT, '_ai-out', 'gifu-new-20261212-grok', '212199')
CSV = os.path.join(ROOT, '_ai-out', 'gifu-new-20261212-grok.csv')
OUT = os.path.join(ROOT, 'data', 'giketsu', '21', '212199.json')
HEAD = re.compile(r'(平成|令和)(元|\d+)年(度)?第(\d+)回郡上市議会(定例会|臨時会)')


def sq(s):
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', s or ''))


def result_list(path):
    items = []
    with pdfplumber.open(path) as pdf:
        for p in pdf.pages:
            for t in p.extract_tables():
                for r in t:
                    c0 = sq(r[0])
                    if c0 in ('議案番号', '議決番号', ''):
                        continue
                    assert len(r) == 4 and re.fullmatch(r'\D+第\d+号', c0), ('行の形が違う', path, r)
                    items.append({'no': c0, 'title': sq(r[1]), 'date': sq(r[2]), 'result_orig': sq(r[3]), 'check': None})
    return items


def main():
    d = json.load(open(OUT, encoding='utf-8'))
    have = {s['label'] for s in d['sessions']}
    before = json.dumps(d['sessions'], ensure_ascii=False, sort_keys=True)
    meta = {}
    for r in csv.reader(open(CSV, encoding='utf-8-sig')):
        if r and r[0] == '212199':
            meta[os.path.basename(r[4])] = r
    new, skipped = [], []
    for path in sorted(glob.glob(os.path.join(DIR, '**', '*.pdf'), recursive=True)):
        fn = os.path.basename(path)
        with pdfplumber.open(path) as pdf:
            pages = [p.extract_text() or '' for p in pdf.pages]
        text = [sq(x) for t in pages for x in t.split('\n')]
        m = HEAD.search(sq(pages[0]))
        if not m:
            skipped.append((fn, '会期の見出しが読めない'))
            continue
        label = f'{m.group(1)}{m.group(2)}年{m.group(3) or ""}第{m.group(4)}回{m.group(5)}'
        alt = label.replace('年第', '年度第') if '年第' in label else label.replace('年度第', '年第')
        if label in have or alt in have:
            continue
        year = (2018 if m.group(1) == '令和' else 1988) + (1 if m.group(2) == '元' else int(m.group(2)))
        members = None
        try:
            if '議員別' in sq(pages[0]):
                members, items = G.parse(path)
                kind = '議員別採決結果一覧表'
                problems = []
                bad = [(i['no'], i['check']) for i in items if i['check']]
                if bad:
                    problems.append(('印字の数と合わない', bad[:3]))
                unknown = sorted({v['orig'] for i in items for v in i['votes'].values() if v['std'] is None})
                if unknown:
                    problems.append(('知らない記号', unknown))
            else:
                items, kind, problems = result_list(path), '議決結果', []
        except Exception as e:                                        # 読めないファイルは取り込まない
            skipped.append((fn, label, '読めない', str(e)[:120]))
            continue
        nos = {re.sub(r'第', '', i['no']) for i in items}
        in_text = {re.sub(r'第', '', mm.group(0)) for mm in (re.match(r'(議案|議発|議報告|報告|議選挙|議選任|議諮問|発議|請願|陳情)第?\d+号', x) for x in text) if mm}
        miss = sorted(in_text - nos)
        if miss:
            problems.append(('本文にある番号が取れていない', miss[:5]))
        if problems or not items:
            skipped.append((fn, label, len(items), problems[:3]))
            continue
        row = meta.get(fn, [''] * 7)
        s = {'label': label, 'year': year,
             'source': {'file': fn, 'format': 'text-pdf-table', 'sha256': hashlib.sha256(open(path, 'rb').read()).hexdigest(),
                        'kind': kind, 'fetched_at': '2026-12-12', 'page_url': row[6], 'url': row[5]},
             'items': items}
        s['members'] = members or []
        new.append(((year, int(m.group(4))), s))
    for _, s in sorted(new, key=lambda x: x[0]):
        v = [i for i in s['items'] if i.get('votes')]
        print(s['label'], '議案', len(s['items']), '賛否', len(v), '反対あり', sum(1 for i in v if i['counts'].get('反対')), '議員', len(s.get('members', [])))
    for x in skipped:
        print('取り込まず', x)

    def key(s):
        m = re.match(r'(平成|令和)(元|\d+)年(度)?第(\d+)回', s['label'])
        return ((2018 if m.group(1) == '令和' else 1988) + (1 if m.group(2) == '元' else int(m.group(2))), int(m.group(4)))

    up = key(d['sessions'][0]) >= key(d['sessions'][-1])
    d['sessions'] = sorted(d['sessions'] + [s for _, s in new], key=key, reverse=up)
    old = json.loads(before)
    assert [s for s in d['sessions'] if s['label'] in have] == sorted(old, key=key, reverse=up)
    print('会期', len(have), '→', len(d['sessions']), '・足した議案', sum(len(s['items']) for _, s in new), '新しい順' if up else '古い順')
    if '--write' in sys.argv:
        raw = open(OUT, encoding='utf-8', newline='').read()
        text = json.dumps(d, ensure_ascii=False, separators=(',', ':')) if raw.startswith('{"') else json.dumps(d, ensure_ascii=False, indent=1) + raw[len(raw.rstrip('\n')):]
        open(OUT, 'w', encoding='utf-8', newline='').write(text)
        print('書き込んだ')


main()
