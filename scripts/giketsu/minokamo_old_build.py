"""美濃加茂市（212113）の平成28年〜令和元年の「議決結果」PDF（全議案・議員別）を足す（2026-12-13）。

表の列：番号｜件名｜議決日｜結果｜議員（見出しは議席番号と縦書きの氏名。氏名は見出しの行をつなげて読む）。
―は議長。表の読み方は minokamo_rebuild.py と同じ（同じ番号で結果と賛否だけの行は、直前の議案の2つ目の採決）。
点検：本文の行の頭の議案番号が全部取れている・記号が全部分かる・件名と結果の空が無い。
使い方（リポジトリ直下）: python -X utf8 -I scripts\\giketsu\\minokamo_old_build.py [--write]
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
DIR = os.path.join(ROOT, '_ai-out', 'gifu-new-20261212-gemini', '212113')
CSV = os.path.join(ROOT, '_ai-out', 'gifu-new-20261212-gemini.csv')
OUT = os.path.join(ROOT, 'data', 'giketsu', '21', '212113.json')
STD = {'○': '賛成', '〇': '賛成', '◯': '賛成', '×': '反対', '欠': '欠席', '棄': '棄権', '除': '除斥', '―': '議長', '－': '議長', '-': '議長', 'ー': '議長', '−': '議長', '‐': '議長', '退': '退席'}
NO = re.compile(r'^(議|承|諮|請|選|発|報|認|同|陳|議員発議|発議)第[0-9]+号$')


def nz(s):
    return unicodedata.normalize('NFKC', re.sub(r'\s', '', s or ''))


def mark(s):
    v = re.sub(r'\s', '', s or '')
    return v if v in ('○', '〇', '◯', '×', '―', '－', '−', '‐') else nz(v)


def read(path):
    seats_cols, names, rows, problems = None, None, [], []
    with pdfplumber.open(path) as pdf:
        text = [nz(x) for p in pdf.pages for x in (p.extract_text() or '').split('\n')]
        for p in pdf.pages:
            for T in p.find_tables():
                t = T.extract()
                head_rows = None
                for ri, r in enumerate(t):
                    seats = [(i, int(nz(c))) for i, c in enumerate(r) if c and re.fullmatch(r'[0-9]{1,2}', nz(c))]
                    if len(seats) >= 5 and [s for _, s in seats] == sorted(s for _, s in seats):
                        seats_cols = seats
                        head_rows = []
                        continue
                    if seats_cols is None:
                        continue
                    no = nz(r[0]).replace('※', '')
                    if head_rows is not None:
                        if not NO.match(no):
                            head_rows.append(r)
                            continue
                        got = [''.join(nz(h[i]) for h in head_rows if i < len(h) and h[i]) for i, _ in seats_cols]
                        if names and got != names and all(got):
                            problems.append(('氏名が表で違う', got))
                        names = names or got
                        head_rows = None
                    if NO.match(no) and not (r[1] and nz(r[1])):
                        cells = T.rows[ri].cells
                        ref = next((R.cells for R in T.rows if all(R.cells[k] for k in (1, 2, 3))), None)
                        for k in (1, 2, 3):
                            if cells[k] is None and (ref is None or cells[0] is None):
                                continue
                            x0, _, x1, _ = cells[k] if cells[k] else ref[k]
                            _, top, _, bot = cells[k] if cells[k] else cells[0]
                            r[k] = p.within_bbox((x0, max(0, top - 14), x1, min(p.height, bot + 14))).extract_text() or ''
                    vs = [mark(r[i]) if i < len(r) and r[i] is not None else '' for i, _ in seats_cols]
                    title = re.sub(r'\s', '', r[1] or '')
                    result = re.sub(r'\s', '', r[3] or '') if len(r) > 3 else ''
                    if NO.match(no):
                        rows.append({'no': no, 'title': title or None, 'date': nz(r[2]) or None, 'res': result or None, 'vs': vs, 'note': None})
                    elif not no and rows and not title and result and any(vs):
                        prev = rows[-1]
                        prev['note'] = '原文の2行のうち上の行の採決'
                        rows.append({'no': prev['no'], 'title': prev['title'], 'date': nz(r[2]) or prev['date'], 'res': result, 'vs': vs, 'note': '原文の2行のうち下の行の採決'})
                    elif not no and rows and title and not any(vs):
                        rows[-1]['title'] = (rows[-1]['title'] or '') + title
    in_text = {m.group(0) for m in (re.match(r'(議|承|諮|請|選|発|報|認|同|陳|議員発議|発議)第[0-9]+号', x) for x in text) if m}
    miss = sorted(in_text - {r['no'] for r in rows})
    if miss:
        problems.append(('本文にある番号が取れていない', miss))
    bad = sorted({v for r in rows for v in r['vs'] if v and v not in STD})
    if bad:
        problems.append(('知らない記号', bad))
    empty = [r['no'] for r in rows if not r['title'] or not r['res']]
    if empty:
        problems.append(('件名・結果の空', empty[:6]))
    if not names or not all(names):
        problems.append(('氏名が読めない', names))
    return text, seats_cols, names, rows, problems


def add_session(new, meta, fn, path, label, year, m, seats, members, rows, notes):
    items = []
    for r in rows:
        votes = {str(s): {'orig': v or None, 'std': STD.get(v)} for (_, s), v in zip(seats, r['vs'])} if any(r['vs']) else None
        res = r['res']
        note = re.match(r'^.*?(（[^）]*）|\([^)]*[）)])?$', res).group(1)
        items.append({'no': r['no'], 'title': r['title'], 'result_orig': res, 'result_raw': res, 'result_note': note, 'date_orig': r['date'],
                      'counts': dict(collections.Counter(v['std'] for v in (votes or {}).values() if v['std'])), 'votes': votes, 'check': None, 'note': r['note']})
    row = meta.get(fn, [''] * 7)
    new.append(((year, int(m.group(3)), m.group(4) == '定例会'),
                {'label': label, 'year': year,
                 'source': {'file': fn, 'format': 'text-pdf-table', 'sha256': hashlib.sha256(open(path, 'rb').read()).hexdigest(),
                            'page_url': row[6], 'url': row[5], 'kind': '提出議案・議決結果', 'fetched_at': '2026-12-12'},
                 'members': members, 'items': items, 'notes': notes}))


def main():
    d = json.load(open(OUT, encoding='utf-8'))
    have = {s['label'] for s in d['sessions']}
    before = json.dumps(d['sessions'], ensure_ascii=False, sort_keys=True)
    meta = {}
    for r in csv.reader(open(CSV, encoding='utf-8-sig')):
        if r and r[0] == '212113':
            meta[os.path.basename(r[4])] = r
    new, skipped, doubled = [], [], []
    for path in sorted(glob.glob(os.path.join(DIR, '**', '*.pdf'), recursive=True)):
        fn = os.path.basename(path)
        text, seats, names, rows, problems = read(path)
        m = None
        for line in text[:3]:
            m = re.search(r'(平成|令和)(元|\d+)年美濃加茂市議会第(\d+)回(定例会|臨時会)', line)
            if m:
                break
        if not m:
            skipped.append((fn, '会期の見出しが無い', text[:1]))
            continue
        label = f'{m.group(1)}{m.group(2)}年第{m.group(3)}回{m.group(4)}'
        if label in have or label == '令和8年第4回定例会':          # 会期中（初日の分だけ）。閉会後に取り込む
            continue
        year = (2018 if m.group(1) == '令和' else 1988) + (1 if m.group(2) == '元' else int(m.group(2)))
        if problems:
            skipped.append((fn, label, len(rows), problems[:4]))
            continue
        session_notes = []
        if len({s for _, s in seats}) != len(seats):
            doubled.append((fn, path, label, year, m, seats, names, rows))
            continue
        members = [{'seat': s, 'name': n, 'group': None, 'vacant': False} for (_, s), n in zip(seats, names)]
        add_session(new, meta, fn, path, label, year, m, seats, members, rows, session_notes)
    for fn, path, label, year, m, seats, names, rows in doubled:
        same = [x for _, x in new if x['year'] == year and [q['name'] for q in x['members']] == names]
        printed = [s for _, s in seats]
        fixed = [q['seat'] for q in same[0]['members']] if same else None
        if not fixed or sum(1 for a, b in zip(printed, fixed) if a != b) != 1:
            skipped.append((fn, label, '議席番号が重なり、同じ顔ぶれの会期で決められない', printed))
            continue
        members = [{'seat': s, 'name': n, 'group': None, 'vacant': False} for s, n in zip(fixed, names)]
        note = f'資料の議席番号の見出しは同じ数が2つある（{printed}）。同じ年の同じ顔ぶれの会期の番号にした。'
        add_session(new, meta, fn, path, label, year, m, list(zip(range(len(fixed)), fixed)), members, rows, [note])
    for _, s in sorted(new, key=lambda x: x[0]):
        v = [i for i in s['items'] if i['votes']]
        print(s['label'], '議案', len(s['items']), '賛否', len(v), '反対あり', sum(1 for i in v if i['counts'].get('反対')), '議員', len(s['members']))
    for x in skipped:
        print('取り込まず', x)
    d['sessions'] = d['sessions'] + [s for _, s in sorted(new, key=lambda x: x[0], reverse=True)]
    assert json.dumps([s for s in d['sessions'] if s['label'] in have], ensure_ascii=False, sort_keys=True) == before
    print('会期', len(have), '→', len(d['sessions']), '・足した議案', sum(len(s['items']) for _, s in new))
    print('結果の語', collections.Counter(i['result_orig'] for _, s in new for i in s['items']).most_common(12))
    print('記号', collections.Counter(v['orig'] for _, s in new for i in s['items'] for v in (i['votes'] or {}).values()))
    if new:
        print('氏名', [m['name'] for m in sorted(new, key=lambda x: x[0])[0][1]['members']])
    if '--write' in sys.argv:
        raw = open(OUT, encoding='utf-8', newline='').read()
        text = json.dumps(d, ensure_ascii=False, separators=(',', ':')) if raw.startswith('{"') else json.dumps(d, ensure_ascii=False, indent=1) + raw[len(raw.rstrip('\n')):]
        open(OUT, 'w', encoding='utf-8', newline='').write(text)
        print('書き込んだ')


main()
