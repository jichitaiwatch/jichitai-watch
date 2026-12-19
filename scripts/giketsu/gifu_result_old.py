"""北方町・垂井町・輪之内町・白川町・美濃市・下呂市の未取込の議決結果（文字のあるPDF・HTML）を足す（2026-12-13）。

会期名は資料の見出し（白川町は「摘要」の欄）。結果の欄が空の会期（会期中の議案一覧）は取り込まない。
点検：本文の行の頭の議案番号が全部取れている・件名と結果の空が無い。
使い方（リポジトリ直下）: python -X utf8 -I scripts\\giketsu\\gifu_result_old.py [--write]
"""
import csv
import glob
import hashlib
import json
import os
import re
import sys
import unicodedata
from html.parser import HTMLParser

import pdfplumber

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
KINDS = '承認|同意|市議|議会議案|議案|議第|承第|認定|認第|報告|報第|諮問|諮第|請願|陳情|発議|発第|選挙|選第|議発|意見書案|決議案'


def sq(s):
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', s or ''))


def keep(s):
    """件名・結果は資料の字のまま（空白と改行だけ除く）"""
    return re.sub(r'\s+', '', s or '')


def meta(code):
    m = {}
    for a in ('grok', 'gemini'):
        for r in csv.reader(open(os.path.join(ROOT, '_ai-out', f'gifu-new-20261212-{a}.csv'), encoding='utf-8-sig')):
            if r and r[0] == code:
                m[os.path.basename(r[4])] = r
    return m


def files(code, pat):
    return sorted(glob.glob(os.path.join(ROOT, '_ai-out', 'gifu-new-20261212-*', code, '**', pat), recursive=True))


def tables(path):
    with pdfplumber.open(path) as pdf:
        text = [x for p in pdf.pages for x in (p.extract_text() or '').split('\n')]
        return text, [t for p in pdf.pages for t in p.extract_tables()]


def year_of(era, y):
    return (2018 if era == '令和' else 1988) + (1 if y in ('元', '1') else int(y))


def check(path, text, items):
    got = {sq(i['no']) for i in items}
    in_text = {m.group(0) for m in (re.match(rf'(?:{KINDS})第?\d+号', sq(x)) for x in text) if m}
    miss = sorted(x for x in in_text - got)
    assert not miss, ('本文にある番号が取れていない', path, miss)
    empty = [i['no'] for i in items if not i['title'] or not i['result_orig']]
    assert not empty, ('件名・結果の空', path, empty[:5])


def item(no, title, date, result):
    return {'no': no, 'title': title, 'date': date, 'result_orig': result, 'check': None}


def head_session(path, text, town):
    m = re.search(rf'(令和|平成)(元|\d+)年第(\d+)回(?:定例)?{town}(?:町|市)?(?:議会)?(?:定例町)?(?:議会)?(定例会|臨時会|定例町議会)', sq(''.join(text[:3])))
    assert m, ('会期の見出しが読めない', path, text[:2])
    return m.group(1), m.group(2), m.group(3), '臨時会' if m.group(4) == '臨時会' else '定例会'


def md(era, y, s):
    m = re.fullmatch(r'(\d+)月(\d+)日', s)
    assert m, ('日付の形が違う', s)
    return f'{era}{y}年{int(m.group(1))}月{int(m.group(2))}日'


def kitagata(path):
    text, ts = tables(path)
    era, y, n, kind = head_session(path, text, '北方')
    items = []
    for t in ts:
        if sq(t[0][0]) == 'その他の議題' or len(t[0]) < 3:     # 1列の表は件名の欄の写し
            continue
        for r in t:
            if len(r) == 6 and r[0] is None and r[1] is None and r[2]:     # 件名の続きの行
                items[-1]['title'] += keep(r[2])
                continue
            if len(r) > 4:                                # 結合セルの空き
                r = [x for x in r if x]
            c0 = sq(r[0])
            if c0 in ('議案番号', ''):
                continue
            assert len(r) == 4 and re.fullmatch(rf'(?:{KINDS})第?\d+号', c0), ('行の形が違う', path, r)
            items.append(item(c0, keep(r[1]), sq(r[2]) or None, keep(r[3])))
    check(path, text, items)
    return f'{era}{y}年第{n}回{kind}（全議案と議決結果）', year_of(era, y), int(n), kind, items, '全議案と議決結果'


def tarui(path):
    text, ts = tables(path)
    era, y, n, kind = head_session(path, text, '垂井')
    items = []
    for t in ts:
        for r in t:
            c0 = sq(r[0])
            if c0 in ('議案番号', ''):
                continue
            if c0 == '-' and len(r) == 4:                 # 番号の無い行（選挙）
                c0 = ''
            else:
                assert len(r) == 4 and re.fullmatch(rf'(?:{KINDS})第?\d+号', c0), ('行の形が違う', path, r)
            items.append(item(c0, keep(r[1]), md(era, y, sq(r[2])), keep(r[3])))
    check(path, text, items)
    return f'{era}{y}年第{n}回{kind}', year_of(era, y), int(n), kind, items, '会議結果'


def wanouchi(path):
    text, ts = tables(path)
    m = re.search(r'(令和)(元|\d+)年第(\d+)回(定例|臨時)', sq(''.join(text[:2])))
    assert m, ('会期の見出しが読めない', path, text[:2])
    era, y, n, kind = m.group(1), m.group(2), m.group(3), m.group(4) + '会'
    items = []
    for t in ts:
        for r in t:
            c0 = sq(r[0])
            if c0 == '':
                continue
            assert len(r) == 4 and re.fullmatch(rf'(?:{KINDS})第?\d+号', c0), ('行の形が違う', path, r)
            result = keep(r[3])
            if not result:                                # 罫線の欠けた欄は、同じ行の字の並びから
                line = next(keep(x) for x in text if sq(x).startswith(c0))
                lm = re.search(r'\d+月\d+日(\D+)$', line)
                result = lm.group(1) if lm else None
            items.append(item(c0, re.sub(r'^[（(]件名[）)]', '', keep(r[1])), md(era, y, sq(r[2])), result))
    check(path, text, items)
    return f'{era}{y}年第{n}回{kind}', year_of(era, y), int(n), kind, items, '提出議案の議決結果'


def mino(path):
    text, ts = tables(path)
    m = re.search(r'(令和)(元|\d+)年第(\d+)回美濃市議会(定例会|臨時会)', sq(''.join(text[:2])))
    assert m, ('会期の見出しが読めない', path, text[:2])
    era, y, n, kind = m.groups()
    items = []
    for t in ts:
        if len(t[0]) != 5:                                # 説明の中の別の表
            continue
        for r in t:
            c0 = sq(r[0])
            if c0 in ('議案番号', ''):
                continue
            assert len(r) == 5 and re.fullmatch(rf'(?:{KINDS})第?\d+号', c0), ('行の形が違う', path, r)
            d = sq(r[3])
            items.append(item(c0, keep(r[1]), md(era, y, d) if d else None, keep(r[4]) or None))
    check(path, text, items)
    return f'{era}{y}年第{n}回{kind}（議案一覧）', year_of(era, y), int(n), kind, items, '議案一覧（議決日・結果）'


class Cells(HTMLParser):
    """表の行を読む。縦に結合した欄（rowspan）は下の行にも入れる"""

    def __init__(self):
        super().__init__()
        self.rows, self.cell, self.span, self.col, self.n = [], None, {}, 0, 1

    def fill(self):
        while self.col in self.span:
            left, value = self.span[self.col]
            self.rows[-1].append(value)
            self.span[self.col] = (left - 1, value)
            if left - 1 == 0:
                del self.span[self.col]
            self.col += 1

    def handle_starttag(self, tag, attrs):
        if tag == 'tr':
            self.rows.append([])
            self.col = 0
        elif tag == 'td':
            self.fill()
            self.cell = ['']
            self.n = int(dict(attrs).get('rowspan') or 1)
        elif tag in ('p', 'br') and self.cell is not None:
            self.cell.append('')

    def handle_endtag(self, tag):
        if tag == 'td' and self.cell is not None:
            value = [x for x in (keep(c) for c in self.cell) if x]
            self.rows[-1].append(value)
            if self.n > 1:
                self.span[self.col] = (self.n - 1, value)
            self.col += 1
            self.cell = None
        elif tag == 'tr' and self.rows:
            self.fill()

    def handle_data(self, data):
        if self.cell is not None:
            self.cell[-1] += data


def gero(path):
    h = open(path, encoding='utf-8').read()
    m = re.search(r'(令和)(元|\d+)年第(\d+)回下呂市議会(定例会|臨時会)', sq(h))
    assert m, ('会期の見出しが読めない', path)
    era, y, n, kind = m.groups()
    assert h.count('<table') == 1
    p = Cells()
    p.feed(h[h.index('<table'):h.index('</table>')])
    items = []
    for r in p.rows:
        if not r or ''.join(r[0]).startswith('議案名'):
            continue
        mm = re.match(rf'((?:{KINDS})第?[0-9０-９]+号)(.+)$', r[0][0])
        assert mm and len(r) == 3, ('行の形が違う', path, r[:1])
        items.append(item(sq(mm.group(1)), mm.group(2), None, ''.join(r[2])))
    text = [x for r in p.rows for c in r[:1] for x in c[:1]]
    check(path, text, items)
    return f'{era}{y}年第{n}回{kind}', year_of(era, y), int(n), kind, items, '議案詳細と審議結果'


def shirakawa(path):
    """1つのPDFに1年分。摘要の欄の会期名でまとめる。〃は上の行と同じ"""
    text, ts = tables(path)
    last, groups = {}, {}
    for t in ts:
        for r in t:
            c0 = sq(r[0])
            if c0 in ('番号', ''):
                continue
            assert len(r) == 5 and c0.isdigit(), ('行の形が違う', path, r)
            vals = [sq(r[2]), sq(r[3]), re.sub(r'\(.*\)', '', sq(r[4]))]
            vals = [last[k] if v == '〃' else v for k, v in enumerate(vals)]
            last = dict(enumerate(vals))
            date, result, meeting = vals
            mm = re.fullmatch(r'第(\d+)回(定例会|臨時会)', meeting)
            dm = re.fullmatch(r'(\d+)月(\d+)日', date)
            assert mm and dm, ('会期か日付が読めない', path, r)
            era, y = ('令和', '元') if int(dm.group(1)) >= 5 else ('平成', '31')
            key = (f'{era}{y}年{meeting}', int(mm.group(1)), mm.group(2))
            groups.setdefault(key, []).append(item(c0, keep(r[1]), f'{era}{y}年{date}', result))
    nos = sorted(int(i['no']) for v in groups.values() for i in v)
    assert nos == list(range(1, len(nos) + 1)), ('番号が連番でない', path, len(nos))
    return [(label, 2019, n, kind, items, '議決書（平成31年・令和元年の一覧）') for (label, n, kind), items in groups.items()]


def main():
    plan = [('214213', 'r[45]*zengian_kekka.pdf', kitagata), ('214213', 'r603zengian_kekka.pdf', kitagata), ('213616', '15134.pdf', tarui), ('213829', 'R8.9gikaigiketsu-1.pdf', wanouchi),
            ('212075', 'R0303-2jouteiichiran.pdf', mino), ('212202', '21680.html', gero), ('215066', '2019giketu.pdf', shirakawa)]
    for code, pat, fn in plan:
        out = os.path.join(ROOT, 'data', 'giketsu', '21', f'{code}.json')
        raw = open(out, encoding='utf-8', newline='').read()
        d = json.loads(raw)
        have = {s['label'] for s in d['sessions']}
        before = [json.dumps(s, ensure_ascii=False, sort_keys=True) for s in d['sessions']]
        md_ = meta(code)
        new = []
        for path in files(code, pat):
            res = fn(path)
            for label, year, n, kind, items, src_kind in (res if isinstance(res, list) else [res]):
                if label in have or label.replace('（全議案と議決結果）', '') in have:
                    continue
                row = md_[os.path.basename(path)]
                new.append(((year, n, kind == '定例会'),
                            {'label': label, 'year': year,
                             'source': {'file': os.path.basename(path), 'format': 'html-table' if path.endswith('.html') else 'text-pdf-table',
                                        'sha256': hashlib.sha256(open(path, 'rb').read()).hexdigest(), 'kind': src_kind,
                                        'url': row[5], 'page_url': row[6], 'fetched_at': '2026-12-12'},
                             'items': items}))
                print(code, label, len(items), sorted({i['result_orig'] for i in items}))
        new.sort(key=lambda x: (x[1]['year'], x[0]), reverse=True)
        newest_first = d['sessions'][0].get('year', 9999) >= d['sessions'][-1].get('year', 0)
        for _, s in new:                                              # 年と回で決まる位置に差し込む（既存の並びは変えない）
            k = (s['year'], int(re.search(r'第(\d+)回', s['label']).group(1)))

            def key(x):
                m = re.search(r'(令和|平成)(元|\d+)年(?:度)?第(\d+)回', x['label'])
                return (year_of(m.group(1), m.group(2)), int(m.group(3))) if m else (x.get('year', 0), 0)

            pos = next((i for i, x in enumerate(d['sessions']) if (key(x) < k if newest_first else key(x) > k)), len(d['sessions']))
            d['sessions'].insert(pos, s)
        assert [json.dumps(s, ensure_ascii=False, sort_keys=True) for s in d['sessions'] if s['label'] in have] == before
        print(' ', code, '会期', len(have), '→', len(d['sessions']))
        if '--write' in sys.argv and new:
            tail = raw[len(raw.rstrip('\n')):]
            text = json.dumps(d, ensure_ascii=False, separators=(',', ':')) if raw.startswith('{"') else json.dumps(d, ensure_ascii=False, indent=1) + tail
            open(out, 'w', encoding='utf-8', newline='').write(text)
            print('  書き込んだ')


main()
