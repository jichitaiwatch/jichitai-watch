"""海津市（212211）の「議案審議結果」のPDF（全議案と結果）と、議会だより73〜82・84号の「賛否一覧表」（分かれた議案の議員別）を足す（2026-12-13）。

会期は審議結果のPDFの1行目。議会だよりの表の議案は、議案番号と件名が合う会期の議案に付ける（どの会期にも合わない行があれば書き込まない）。
取り込み済みの会期（分かれた議案だけ）は、その議案のデータを変えずに、残りの議案を足す。
使い方（リポジトリ直下）: python -X utf8 -I scripts\\giketsu\\kaizu_build.py [--write]
"""
import collections
import csv
import difflib
import glob
import hashlib
import json
import os
import re
import sys
import unicodedata

import pdfplumber

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DIR = os.path.join(ROOT, '_ai-out', 'gifu-new-20261212-grok', '212211')
CSV = os.path.join(ROOT, '_ai-out', 'gifu-new-20261212-grok.csv')
OUT = os.path.join(ROOT, 'data', 'giketsu', '21', '212211.json')
NO = re.compile(r'(報告|議案|諮問|承認|認定|発議|請願|陳情|同意|選挙|意見書案|意見書|決議案|決議|派遣)第(\d+)号')
STD = {'○': '賛成', '〇': '賛成', '×': '反対', '欠席': '欠席', '欠': '欠席', '退席': '退席', '退': '退席', '除斥': '除斥', '除': '除斥', '議長': '議長'}


def sq(s):
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', s or ''))


def key_title(t):
    return re.sub(r'[()・、。]|海津市', '', sq(t))


def num(no):
    return no.replace('第', '')


# 結果の欄に件名の続きが入った行（画面の字の並びで確かめた）
OVR = {('shingikekka071216.pdf', '議案第80号'): ('手当組合規約の変更', '原案可決(全会一致)')}


def result_pdf(path):
    with pdfplumber.open(path) as pdf:
        first = sq((pdf.pages[0].extract_text() or '').split('\n')[0])
        rows = [r for p in pdf.pages for t in p.extract_tables() for r in t]
        lines = [sq(x) for p in pdf.pages for x in (p.extract_text() or '').split('\n')]
    m = re.match(r'(令和)(元|\d+)年(?:海津市議会)?第(\d+)回(定例会|臨時会)', first)
    assert m, ('会期の見出しが読めない', path, first)
    items = []
    for r in rows:
        c0 = sq(r[0])
        if not c0 or c0 == '議案番号':
            continue
        assert len(r) in (3, 4) and NO.fullmatch(c0), ('行の形が違う', path, r)
        res, date = sq(r[-1]), None
        if len(r) == 4:                                   # 列は 番号・件名・結果・可決日等（結果の欄に「賛成多数」と結果が並ぶ）
            res, when = sq(r[2]), sq(r[3])
            dm = re.fullmatch(r'(\d+)月(\d+)日', when)
            assert dm or when in ('', '―', '-'), ('可決日の形が違う', path, r)
            if dm:
                date = f'令和{int(m.group(2)) if m.group(2) != "元" else 1}年{int(dm.group(1))}月{int(dm.group(2))}日'
        title = sq(r[1])
        if (os.path.basename(path), c0) in OVR:
            tail, res2 = OVR[os.path.basename(path), c0]
            assert res.replace(tail, '') == res2, ('上書きの形が違う', path, res)
            title, res = title + tail, res2
        items.append({'no': c0, 'title': title, 'result_orig': res or None, 'date': date, 'check': None})
    miss = {mm.group(0) for mm in (NO.match(x) for x in lines) if mm} - {i['no'] for i in items}
    assert not miss, ('本文にある番号が取れていない', path, miss)
    label = f'令和{m.group(2)}年第{m.group(3)}回{m.group(4)}'
    days = [(int(a), int(b)) for a, b in re.findall(r'(\d+)月(\d+)日', first)]
    assert days, ('会期の日付が読めない', path, first)
    return label, 2018 + (1 if m.group(2) == '元' else int(m.group(2))), int(m.group(3)), items, (days[0], days[-1])


def newsletter(path):
    """[(氏名, 会派, [(月日, 番号, 件名, 結果, 記号)])]"""
    out = []
    with pdfplumber.open(path) as pdf:
        for p in pdf.pages:
            for tb in p.find_tables():
                t = tb.extract()
                if len(t) < 3 or sq(t[0][0]) != '議案名':
                    continue
                cols = [i for i in range(2, len(t[0])) if sq(t[1][i])]
                names = [sq(t[1][i]) for i in cols]
                groups, g = [], None
                for i in range(2, len(t[0])):
                    g = sq(t[0][i]) or g
                    if i in cols:
                        groups.append(g)
                rows = []
                for r in t[2:]:
                    c0 = sq(r[0])
                    m = NO.search(c0)
                    syms = [sq(r[i]) for i in cols]
                    if not m:
                        assert not any(s in STD for s in syms), ('番号の読めない行', path, c0)
                        continue
                    d = re.match(r'(\d{1,2}/\d{1,2})', c0)
                    assert all(s in STD for s in syms), ('知らない記号', path, c0, syms)
                    rows.append((d.group(1) if d else None, m.group(0), c0[m.end():], sq(r[1]), syms))
                out.append((names, groups, rows))
    return out


def main():
    d = json.load(open(OUT, encoding='utf-8'))
    have = {s['label']: s for s in d['sessions']}
    original = json.loads(json.dumps(d['sessions']))
    meta = {}
    for r in csv.reader(open(CSV, encoding='utf-8-sig')):
        if r and r[0] == '212211':
            meta[os.path.basename(r[4])] = r
    sessions, span = {}, {}
    for path in sorted(glob.glob(os.path.join(DIR, '**', 'shingikekka*.pdf'), recursive=True)):
        fn = os.path.basename(path)
        label, year, n, items, days = result_pdf(path)
        assert label not in sessions, ('同じ会期が2つ', label, fn)
        span[label] = days
        sessions[label] = {'label': label, 'year': year,
                           'source': {'file': fn, 'format': 'text-pdf-table', 'sha256': hashlib.sha256(open(path, 'rb').read()).hexdigest(),
                                      'kind': '議案審議結果', 'fetched_at': '2026-12-12', 'page_url': meta[fn][6], 'url': meta[fn][5]},
                           'members': [], 'items': items}
    problems = []
    for path in sorted(glob.glob(os.path.join(DIR, '**', 'gikaidayori*.pdf'), recursive=True)):
        fn = os.path.basename(path)
        pub = re.search(r'\((\d{4})年(\d{1,2})月\)', sq(meta[fn][2]))
        assert pub, ('議会だよりの発行月が読めない', fn, meta[fn][2])
        for names, groups, rows in newsletter(path):
            for md, no, title, res, syms in rows:
                assert md, ('議決日が無い行', fn, no)
                month, day = (int(x) for x in md.split('/'))
                year = int(pub.group(1)) - (1 if month > int(pub.group(2)) else 0)
                hit = [(difflib.SequenceMatcher(None, key_title(title), key_title(i['title'])).ratio(), s, i)
                       for s in sessions.values() for i in s['items']
                       if num(i['no']) == num(no) and s['year'] == year and span[s['label']][0] <= (month, day) <= span[s['label']][1]]
                if len(hit) != 1 or hit[0][0] < 0.5:
                    problems.append((fn, md, no, title[:30], '合う議案', [(round(r, 2), s['label'], i['title'][:30]) for r, s, i in hit]))
                    continue
                ratio, s, it = hit[0]
                if ratio < 0.9:
                    print('  件名の書き方が違う', s['label'], no, round(ratio, 2), '|', title, '|', it['title'])
                mem = [{'seat': k + 1, 'name': x, 'group': groups[k], 'vacant': False} for k, x in enumerate(names)]
                if not s['members']:
                    s['members'] = mem
                    s['source']['dayori_file'] = fn
                    s['source']['dayori_url'] = meta[fn][5]
                    s['source']['dayori_sha256'] = hashlib.sha256(open(path, 'rb').read()).hexdigest()
                elif [m['name'] for m in s['members']] != names:
                    problems.append((fn, no, '同じ会期で氏名の並びが違う'))
                    continue
                votes = {str(k + 1): {'orig': x, 'std': STD[x]} for k, x in enumerate(syms)}
                it['votes'] = votes
                it['counts'] = dict(collections.Counter(v['std'] for v in votes.values()))
                if re.search(r'修正(動議|案)', title):           # 修正動議そのものの採決。元の議案とは別の行にする
                    add = {'no': it['no'], 'title': title, 'result_orig': res, 'date': None, 'check': None}
                    s['items'].insert(s['items'].index(it), add)
                    add.update({k: it.pop(k) for k in ('votes', 'counts')})
                    it = add
                elif res.replace('原案', '')[:2] not in it['result_orig']:
                    print('  結果の語が違う', s['label'], no, '議会だより', res, '/ 審議結果', it['result_orig'])
                it['date'] = f'令和{year - 2018}年{month}月{day}日'
    for p in problems:
        print('合わない', p)
    new, merged = [], 0
    for label, s in sessions.items():
        if label not in have:
            new.append(s)
            continue
        old = have[label]
        by = {num(i['no']): i for i in old['items']}
        assert set(by) <= {num(i['no']) for i in s['items']}, ('取り込み済みの議案が審議結果に無い', label, set(by) - {num(i['no']) for i in s['items']})
        added = len(s['items']) - len(by)
        old['items'] = [by.get(num(i['no']), {k: v for k, v in i.items() if k not in ('votes', 'counts')}) for i in s['items']]
        extra = [i['no'] for i in s['items'] if 'votes' in i and num(i['no']) not in by]
        assert not extra, ('取り込み済みの会期に、分かれた議案が増える', label, extra)
        merged += added
        print(label, '取り込み済み', len(by), '件に', added, '件を足す')

    def key(s):
        m = re.match(r'令和(元|\d+)年第(\d+)回', s['label'])
        return (1 if m.group(1) == '元' else int(m.group(1)), int(m.group(2)), s['label'].endswith('定例会'))

    for s in sorted(new, key=key):
        print(s['label'], '議案', len(s['items']), '賛否あり', sum(1 for i in s['items'] if 'votes' in i), s['source'].get('dayori_file', ''))
    d['sessions'] = sorted(d['sessions'] + new, key=key, reverse=True)
    for o in original:                                   # 取り込み済みの議案は変えない
        n = [s for s in d['sessions'] if s['label'] == o['label']][0]
        nb = {i['no']: i for i in n['items']}
        assert all(nb[i['no']] == i for i in o['items']) and n['members'] == o['members']
    print('会期', len(have), '→', len(d['sessions']), '・足した議案', sum(len(s['items']) for s in new) + merged)
    print('結果の語', collections.Counter(i['result_orig'] for s in d['sessions'] for i in s['items']).most_common())
    d['granularity'] = '議案×議決結果。議員別の賛否は、賛否が分かれた議案だけ'
    d['legend_note'] = ('結果は海津市議会の「議案審議結果」。議員別の賛否は議会だより（第73〜87号）の「賛否一覧表」の採決が分かれた議案だけで、○賛成・×反対。'
                        '議長の欄は表に無い。他の議案は議員別の記載が無い。')
    if '--write' in sys.argv:
        assert not problems
        raw = open(OUT, encoding='utf-8', newline='').read()
        text = json.dumps(d, ensure_ascii=False, separators=(',', ':')) if raw.startswith('{"') else json.dumps(d, ensure_ascii=False, indent=1) + raw[len(raw.rstrip('\n')):]
        open(OUT, 'w', encoding='utf-8', newline='').write(text)
        print('書き込んだ')


main()
