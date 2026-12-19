"""東員町（243248）の議会だより121〜147号・154号の「各議員の賛否」を足す（2026-12-13）。

表は pdfplumber で読む。会期名は誌面の見出し（画像の字なので画像で読んでここに書いた）。
121・136・146号は2人分の列がつながって読まれるので、1マスの2記号を左右に分ける。
ほかの号（87〜120・123〜125・144・145・148〜150・152・157・165・168号）は、賛否の分かれた議案の表が無い。
点検：表の中の記号の字の数と、取り込んだ記号の数が一致すること・氏名の数が表の列と合うこと。
使い方（リポジトリ直下）: python -X utf8 -I scripts\\giketsu\\toin_old_transcribe.py [--write]
"""
import collections
import csv
import hashlib
import json
import os
import re
import sys

import pdfplumber

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DIR = os.path.join(ROOT, '_ai-out', 'am-new-20261212-grok', '243248')
CSV = os.path.join(ROOT, '_ai-out', 'am-new-20261212-grok.csv')
OUT = os.path.join(ROOT, 'data', 'giketsu', '24', '243248.json')
KIND = '議会だより「各議案の賛否」（賛否が分かれた議案の議員別賛否）'
STD = {'○': '賛成', '〇': '賛成', '◯': '賛成', '×': '反対', '欠': '欠席', '退': '退席'}
NOSTD = ('-', '－', '―', '−', 'ｰ', '‐', '–', '—', 'ー', '─')
MARKS = '○〇◯×欠退'

# (号のファイル, 会期名, 西暦, [(ページ(0始まり), 表の番号)])
SPEC = [
    ('gikaidayori121.pdf', '平成26年9月定例会', 2014, [(7, 0)]),
    ('gikaidayori122.pdf', '平成26年12月定例会', 2014, [(4, 0)]),
    ('gikaidayori126.pdf', '平成27年第5回定例会', 2015, [(5, 1)]),
    ('gikaidayori127.pdf', '平成28年第2回定例会', 2016, [(10, 0)]),
    ('gikaidayori128.pdf', '平成28年第3回定例会', 2016, [(3, 0)]),
    ('gikaidayori129.pdf', '平成28年第4回定例会', 2016, [(7, 0)]),
    ('gikaidayori130.pdf', '平成28年第5回定例会', 2016, [(4, 4)]),
    ('gikaidayori131.pdf', '平成29年第1回定例会', 2017, [(10, 0)]),
    ('gikaidayori132.pdf', '平成29年第2回定例会', 2017, [(3, 1)]),
    ('gikaidayori133.pdf', '平成29年第3回定例会', 2017, [(7, 0)]),
    ('gikaidayori134.pdf', '平成29年第4回定例会', 2017, [(5, 0)]),
    ('gikaidayori135.pdf', '平成30年第1回定例会', 2018, [(11, 2), (12, 2)]),
    ('gikaidayori136.pdf', '平成30年第2回定例会', 2018, [(3, 0)]),
    ('gikaidayori137.pdf', '平成30年第3回定例会', 2018, [(8, 0)]),
    ('gikaidayori138.pdf', '平成30年第4回定例会', 2018, [(7, 0)]),
    ('gikaidayori139.pdf', '平成31年第1回定例会', 2019, [(11, 2), (12, 2)]),
    ('gikaidayori140.pdf', '令和元年第2回定例会', 2019, [(4, 0)]),
    ('gikaidayori141.pdf', '令和元年第3回定例会', 2019, [(8, 1)]),
    ('gikaidayori142.pdf', '令和元年第4回定例会', 2019, [(7, 0)]),
    ('gikaidayori143.pdf', '令和2年第2回定例会', 2020, [(14, 0)]),
    ('gikaidayori146.pdf', '令和2年12月定例会', 2020, [(5, 0)]),
    ('gikaidayori147.pdf', '令和3年第2回定例会', 2021, [(11, 0)]),
    ('gikaidayori154gou.pdf', '令和4年第5・6回臨時会・定例会', 2022, [(6, 1)]),
]
# つながって読まれる2列（号: (つながった見出し, [左の氏名, 右の氏名])）
MERGED = {
    'gikaidayori121.pdf': ('鷲川田瀬昭孝男代', ['鷲田昭男', '川瀬孝代']),
    'gikaidayori136.pdf': ('三山本宅陽耕一三郎', ['三宅耕三', '山本陽一郎']),
    'gikaidayori146.pdf': ('伊片藤松治雅雄弘', ['伊藤治雄', '片松雅弘']),
}


def clean(c):
    return re.sub(r'[\s\x00-\x1f]', '', c or '')


def read_table(fn, pg_no, tb_no):
    """(氏名の並び, [(件名, 結果, [記号])], 表の中の記号の字の数)"""
    with pdfplumber.open(os.path.join(DIR, fn)) as pdf:
        page = pdf.pages[pg_no].dedupe_chars(tolerance=1)
        tb = page.find_tables()[tb_no]
        t = tb.extract()
    head = [clean(c) for c in t[0]]
    if head[0] == '審議結果':
        title_col, result_col, cols = 1, 0, list(range(2, len(head)))
    else:
        title_col, result_col, cols = 0, len(head) - 1, list(range(1, len(head) - 1))
    names = []
    for i in cols:
        if fn in MERGED and head[i] == MERGED[fn][0]:
            names += MERGED[fn][1]
        else:
            names.append(head[i])
    rows, n_marks = [], 0
    for r in t[1:]:
        title, result = clean(r[title_col]), clean(r[result_col])
        if not title or not result or len(result) > 4:
            continue                                    # 凡例の行
        syms = []
        for i in cols:
            v = clean(r[i])
            if fn in MERGED and head[i] == MERGED[fn][0]:
                assert len(v) == 2, (fn, title, v)
                syms += list(v)
            else:
                assert len(v) == 1, (fn, title, head[i], v)
                syms.append(v)
        assert all(s in STD or s in NOSTD for s in syms), (fn, title, syms)
        n_marks += sum(1 for s in syms if s in MARKS)
        rows.append((title, result, syms))
    return names, rows


def printed_marks(fn, pg_no, tb_no):
    """表の枠の中の、議員の列にある記号の字の数（表の読み取りとは別に、字を直接数える）。"""
    with pdfplumber.open(os.path.join(DIR, fn)) as pdf:
        page = pdf.pages[pg_no].dedupe_chars(tolerance=1)
        tb = page.find_tables()[tb_no]
        head = [clean(c) for c in tb.extract()[0]]
        cells = tb.rows[0].cells
        first = 2 if head[0] == '審議結果' else 1
        last = len(head) if head[0] == '審議結果' else len(head) - 1
        x0, x1 = cells[first][0], cells[last - 1][2]
        body = page.crop((x0, cells[first][3], x1, tb.bbox[3]))
        rows_y = [r.cells[first] for r in tb.rows[1:] if r.cells[first]]
        n = 0
        for c in body.chars:
            mid = (c['top'] + c['bottom']) / 2
            if c['text'] in MARKS and any(b[1] <= mid <= b[3] for b in rows_y):
                n += 1
    return n


def main():
    urls = {}
    for r in csv.reader(open(CSV, encoding='utf-8-sig')):
        if r and r[0] == '243248':
            urls[r[4]] = (r[5], r[6])
    d = json.load(open(OUT, encoding='utf-8'))
    before = json.dumps(d['sessions'], ensure_ascii=False, sort_keys=True)
    have = {s['label'] for s in d['sessions']}
    new = []
    for fn, label, year, tables in SPEC:
        assert label not in have, label
        names, items = None, []
        for pg_no, tb_no in tables:
            nm, rows = read_table(fn, pg_no, tb_no)
            if names is None:
                names = nm
            assert nm == names, (fn, names, nm)
            n = sum(1 for _, _, s in rows for x in s if x in MARKS)
            p = printed_marks(fn, pg_no, tb_no)
            assert n == p, (fn, pg_no, '取り込んだ記号', n, '表の字', p)
            for title, result, syms in rows:
                votes = {str(k + 1): {'orig': s, 'std': STD.get(s)} for k, s in enumerate(syms)}
                counts = collections.Counter(v['std'] for v in votes.values() if v['std'])
                items.append({'no': str(len(items) + 1), 'title': title, 'result_orig': result, 'votes': votes, 'check': None, 'counts': dict(counts)})
        sha = hashlib.sha256(open(os.path.join(DIR, fn), 'rb').read()).hexdigest()
        url, page_url = urls[fn]
        pg_no, tb_no = tables[0]
        notes = [] if len(tables) == 1 else ['表は2ページにわたる']
        new.append({'label': label, 'year': year,
                    'source': {'file': f'{fn}#{pg_no}#{tb_no}', 'format': 'cell-pdf-table', 'sha256': sha, 'kind': KIND, 'fetched_at': '2026-12-12', 'page_url': page_url, 'url': url},
                    'chair_seats': [], 'notes': notes,
                    'members': [{'seat': k + 1, 'name': n, 'group': None, 'vacant': False} for k, n in enumerate(names)],
                    'items': items})
        print(label, '議案', len(items), '議員', len(names))
    last = new.pop()                                    # 154号は令和4年第4回定例会の次
    at = [s['label'] for s in d['sessions']].index('令和4年第4回定例会') + 1
    d['sessions'] = new + d['sessions'][:at] + [last] + d['sessions'][at:]
    kept = [s for s in d['sessions'] if s['label'] in have]
    assert json.dumps(kept, ensure_ascii=False, sort_keys=True) == before
    print('会期', len(have), '→', len(d['sessions']), '・足した議案', sum(len(s['items']) for s in new + [last]))
    roster = sorted({m['name'] for s in d['sessions'] for m in s['members']})
    print('氏名（全会期）', len(roster), ' '.join(roster))
    d['legend_note'] = json.load(open(os.path.join(ROOT, 'scripts', 'giketsu', 'cfg', '243248.json'), encoding='utf-8'))['legend_note']
    if '--write' in sys.argv:
        raw = open(OUT, encoding='utf-8', newline='').read()
        if raw.startswith('{"'):
            text = json.dumps(d, ensure_ascii=False, separators=(',', ':'))
        else:
            text = json.dumps(d, ensure_ascii=False, indent=1) + ('\n' if raw.endswith('\n') else '')
        open(OUT, 'w', encoding='utf-8', newline='').write(text)
        print('書き込んだ')


main()
