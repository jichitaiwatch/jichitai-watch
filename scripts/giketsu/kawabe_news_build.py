"""川辺町（215031）の議会報（文字の層があるPDF）の「審議結果一覧」と「賛否が分かれた議案」の表から、
取り込んでいない会期と、分かれた議案だけを取り込んでいた会期の残りの議案を足す（2026-12-13）。

全議案は審議結果一覧の表（件名・採決状況・結果）。議員別の賛否は「賛否が分かれた議案」の表がある議案だけ。
他の議案は、紙面に刷られた賛成・反対の数だけを counts に入れる。議決日は表に無いので null。
第189号は文字の層が (cid:N) で出るので、Adobe-Japan1 の対応表で字に戻す。
平成28年12月定例会以前の号（保存済みの136〜150号）には議員別の表が無く、分かれた議案も件数だけ。
120〜135号は議決の表が無い（記事の文章だけ）。141号は保存されたPDFに審議結果のページが無い。どちらも足さない。
使い方（リポジトリ直下）: python -X utf8 -I scripts\\giketsu\\kawabe_news_build.py [--write]
"""
import collections
import csv
import hashlib
import json
import logging
import os
import re
import sys
import unicodedata

import pdfplumber
from pdfminer.cmapdb import CMapDB

logging.disable(logging.CRITICAL)                        # 色の指定の警告を出さない

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DIR = os.path.join(ROOT, '_ai-out', 'gifu-new-20261212-gemini', '215031')
CSV = os.path.join(ROOT, '_ai-out', 'gifu-new-20261212-gemini.csv')
CRAWL = os.path.join(ROOT, '_ai-out', 'giketsu-batch', 'crawl', '215031')   # 2026-11-22 に保存した分（fetch.log に元のURL）
OUT = os.path.join(ROOT, 'data', 'giketsu', '21', '215031.json')
CID = CMapDB.get_unicode_map('Adobe-Japan1')
STD = {'○': '賛成', '〇': '賛成', '×': '反対', '議長': '議長'}       # 「－」は凡例に意味が無いので std は null
STATUS = re.compile(r'賛成?(\d+):反対?(\d+)')
ROW = re.compile(STATUS.pattern + r'|報告のみ|指名推')
NO = re.compile(r'(?:報告|議案|諮問|承認|認定|発議|請願|陳情|同意)第\d+号')

# (会期名, 月＝並べ替え用, 号, [(ページ, そのページの結果の表の何番目か。None は全部)])
PLAN = [
    ('平成29年12月定例会', 12, 154, [(8, None)]),
    ('平成30年12月定例会', 12, 158, [(6, None)]),
    ('平成31年3月定例会', 3, 159, [(6, None), (7, None)]),
    ('令和元年9月定例会', 9, 161, [(7, None), (8, None)]),
    ('令和元年12月定例会', 12, 162, [(4, None)]),
    ('令和2年第1回臨時会', 4, 164, [(7, 0)]),
    ('令和2年6月定例会', 6, 164, [(7, 1), (8, None)]),
    ('令和2年9月定例会', 9, 165, [(7, None), (8, None)]),
    ('令和2年第2回臨時会', 11, 166, [(6, 0)]),
    ('令和2年第4回定例会', 12, 166, [(6, 1)]),
    ('令和3年第2回定例会', 6, 168, [(7, None)]),
    ('令和3年9月定例会', 9, 169, [(7, None), (8, None)]),
    ('令和4年第1回定例会', 3, 171, [(7, None)]),
    ('令和4年9月定例会', 9, 173, [(7, None)]),
    ('令和5年度第2回定例会', 6, 176, [(6, None)]),            # 紙面の見出しのまま（「年度」）
    ('令和5年9月定例会', 9, 177, [(7, None), (8, None)]),
    ('令和5年12月定例会', 12, 178, [(6, None)]),
    ('令和6年第1回定例会', 3, 179, [(6, None), (7, None)]),
    ('令和6年第2回定例会', 6, 180, [(6, None)]),
    ('令和6年第3回定例会', 9, 181, [(8, None)]),
    ('令和6年第4回定例会', 12, 182, [(6, None)]),
    ('令和7年第1回定例会', 3, 183, [(6, None)]),
    ('令和7年第2回定例会', 6, 184, [(6, None)]),
    ('令和7年第3回定例会', 9, 185, [(9, None)]),
    ('令和7年第4回定例会', 12, 186, [(6, None)]),
    ('令和8年第1回定例会', 3, 187, [(6, None)]),
    ('令和8年第2回定例会', 6, 188, [(6, None)]),
    ('令和8年第3回定例会', 9, 189, [(10, None)]),
]
# 保存分（CRAWL）にある、まだ無い会期。(会期名, 月, 号, [(ページ, 何番目の表か)])
OLD = [
    ('平成25年6月定例会', 6, 136, [(4, None)]),
    ('平成25年9月定例会', 9, 137, [(7, None)]),
    ('平成25年12月定例会', 12, 138, [(6, None)]),
    ('平成26年3月定例会', 3, 139, [(6, None)]),
    ('平成26年6月定例会', 6, 140, [(4, None)]),
    ('平成26年12月定例会', 12, 142, [(5, None)]),
    ('平成27年6月定例会', 6, 144, [(4, None)]),
    ('平成27年9月定例会', 9, 145, [(6, None)]),
    ('平成28年6月定例会', 6, 148, [(5, None)]),
    ('平成28年9月定例会', 9, 149, [(6, None)]),
    ('平成28年12月定例会', 12, 150, [(6, None)]),            # 7ページにも同じ表が層だけに残っている（画面に無い）ので読まない
    ('令和4年第2回臨時会', 10, 174, [(6, 0)]),                # 10月24日（174号の記事）
]
# 分かれた議案だけを取り込んでいた会期に、審議結果一覧の残りの議案を足す。(会期名, 号, [(ページ, 何番目の表か)])
MERGE = [
    ('平成29年3月定例会', 151, [(7, None), (8, None)]),
    ('平成29年6月定例会', 152, [(4, None)]),
    ('令和3年第1回定例会', 167, [(7, None), (8, None)]),
    ('令和3年12月定例会', 170, [(5, None)]),
    ('令和4年第2回定例会', 172, [(6, None)]),
    ('令和4年12月定例会', 174, [(6, 1), (7, None)]),
    ('令和5年第1回定例会', 175, [(6, None), (7, None)]),
]
VOTE_PAGE = {179: 7, 180: 7, 186: 6, 189: 10}             # 足す会期のうち「賛否が分かれた議案」の表があるページ


def dec(s):
    return re.sub(r'\(cid:(\d+)\)', lambda m: CID.get_unichr(int(m.group(1))), s or '')


def sq(s):
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', s or ''))


def join(cell):
    """表の欄の折り返しをつなぐ。字は変えない。"""
    return ''.join(x.strip() for x in dec(cell).split('\n'))


def page_text(pg):
    out = []
    for line in (pg.extract_text() or '').split('\n'):
        try:
            out.append(dec(line))
        except KeyError:                                   # 対応表に無い番号（飾りの字）。表の外の行
            out.append(re.sub(r'\(cid:\d+\)', '?', line))
    return sq(''.join(out))


def read_page(pg):
    """(結果の表のリスト, 賛否の表のリスト)"""
    results, votes = [], []
    for t in sorted(pg.find_tables(), key=lambda t: t.bbox[1]):
        rows = t.extract()
        if not rows or len(rows[0]) < 3:
            continue
        try:
            head = [sq(dec(x)) for x in rows[0]]
            if head[0] == '件名' and head[1] == '議員名':
                votes.append((t, rows))
            elif len(rows[0]) == 3 and any(ROW.search(sq(dec(r[1]))) for r in rows):
                results.append([r for r in rows if sq(dec(r[0])) != '件名'])
        except KeyError:                                   # 対応表に無い番号を含む表は、本文の別の表
            continue
    return results, votes


def result_item(row, where):
    title, status = join(row[0]), dec(row[1])
    assert title and ROW.search(sq(status)), ('行の形が違う', where, row)
    item = {'no': None, 'title': title, 'date': None, 'result_orig': None, 'check': None}
    m = NO.search(sq(title))
    if m:
        item['no'] = m.group(0)
    if row[2] is None:                                     # 「報告のみ」などは採決状況と結果の欄がつながっている
        assert not STATUS.search(sq(status)), ('結果の欄が無い', where, row)
        item['result_orig'] = re.sub(r'\s', '', join(status))
        return item
    item['result_orig'] = re.sub(r'\s', '', join(row[2])) or None   # 欄の字間の空き（「可　決」）は詰める
    s = sq(status)
    both = re.fullmatch(r'原案=賛(\d+):反(\d+)附議=賛(\d+):反(\d+)', s)
    if both:                                               # 原案と附帯決議の2つの数。counts は原案
        item['counts'] = {'賛成': int(both.group(1)), '反対': int(both.group(2))}
        item['note'] = '　'.join(x.strip() for x in status.split('\n'))
        return item
    m = re.fullmatch(STATUS.pattern + r'(※.+)?', s)
    assert m, ('採決状況の形が違う', where, status)
    item['counts'] = {'賛成': int(m.group(1)), '反対': int(m.group(2))}
    if m.group(3):
        item['note'] = '　'.join(x.strip() for x in status.split('\n')[1:])
    return item


def vote_table(table, rows, where):
    """(氏名のリスト, [(件名, 結果, 記号のリスト)])"""
    names = [sq(dec(x)) for x in rows[1][1:-1]]
    assert all(names), ('氏名が読めない', where, rows[1])
    data = []
    for i, row in enumerate(rows[2:], 2):
        marks = []
        for j in range(1, len(row) - 1):
            cell = row[j]
            if cell is None:                               # 縦につながった「議長」の欄
                top = next(k for k in range(i - 1, 1, -1) if rows[k][j] is not None)
                box, here = table.rows[top].cells[j], table.rows[i].cells[0]
                assert sq(dec(rows[top][j])) == '議長' and box[3] >= here[3] - 1, ('空の欄', where, row)
                cell = rows[top][j]
            marks.append(re.sub(r'\s', '', dec(cell)))
        data.append((join(row[0]), join(row[-1]), marks))
    return names, data


def month_key(label):
    """会期の並べ替え用 (年, 月)。足す会期の月は PLAN・OLD の値。ほかの「第N回定例会」は3・6・9・12月。"""
    m = re.match(r'(平成|令和)(元|\d+)年', label)
    year = (1988 if m.group(1) == '平成' else 2018) + (1 if m.group(2) == '元' else int(m.group(2)))
    planned = {p[0]: p[1] for p in PLAN + OLD}
    if label in planned:
        return (year, planned[label])
    mm = re.search(r'(\d+)月', label)
    if mm:
        return (year, int(mm.group(1)))
    return (year, int(re.search(r'第(\d+)回', label).group(1)) * 3)


def add_votes(items, pg_votes, n):
    """「賛否が分かれた議案」の表を議案に付ける。議員の並びを返す。"""
    assert len(pg_votes) == 1, ('賛否の表の数', n, len(pg_votes))
    names, rows = vote_table(*pg_votes[0], n)
    for title, res, marks in rows:
        hit = [it for it in items if sq(it['title']) == sq(title)] or [it for it in items if sq(it['title']).endswith(sq(title))]
        assert len(hit) == 1, ('賛否の表の件名が結果の表と合わない', n, title, len(hit))
        it = hit[0]
        assert res == it['result_orig'], ('結果が2つの表で違う', n, title, res, it['result_orig'])
        assert all(x in STD or x in ('－', '−', '―') for x in marks), ('知らない記号', n, title, marks)
        votes = {str(i): {'orig': x, 'std': STD.get(x)} for i, x in enumerate(marks, 1)}
        counts = collections.Counter(v['std'] for v in votes.values() if v['std'])
        assert (counts['賛成'], counts['反対']) == (it['counts']['賛成'], it['counts']['反対']), ('記号の数が刷られた数と合わない', n, title, counts, it['counts'])
        assert counts['議長'] == 1, ('議長の欄が1つでない', n, title)
        it['votes'], it['counts'] = votes, dict(counts)
    return [{'seat': i, 'name': x} for i, x in enumerate(names, 1)]


def merge(session, rows):
    """取り込み済みの議案はそのまま（同じ件名の行と置き換える）、残りの行を足した一覧を返す。"""
    rows, taken = list(rows), set()
    for old in session['items']:
        hit = [i for i, r in enumerate(rows) if i not in taken and sq(r['title']) == sq(old['title'])]
        assert hit, ('取り込み済みの議案が結果の表に無い', session['label'], old['title'])
        r = rows[hit[0]]
        assert sq(r['result_orig']) == sq(old['result_orig']), ('結果が合わない', session['label'], old['title'])
        assert all((r.get('counts') or {}).get(k, 0) == (old.get('counts') or {}).get(k, 0) for k in ('賛成', '反対')), ('数が合わない', session['label'], old['title'], r.get('counts'), old.get('counts'))
        rows[hit[0]] = old
        taken.add(hit[0])
    assert [r for i, r in enumerate(rows) if i in taken] == session['items'], ('取り込み済みの議案の並びが結果の表と違う', session['label'])
    for i, r in enumerate(rows):
        assert i in taken or not (r.get('counts') or {}).get('反対'), ('分かれた議案が取り込み済みに無い', session['label'], r['title'])
    return rows


def main():
    raw = open(OUT, encoding='utf-8', newline='').read()
    data = json.loads(raw)
    original = json.loads(raw)['sessions']
    have = {sq(s['label']) for s in data['sessions']}
    meta = {}
    for r in csv.reader(open(CSV, encoding='utf-8-sig')):
        if r and r[0] == '215031':
            meta[int(re.search(r'議会報(\d+)号', r[2]).group(1))] = r
    urls = {int(m.group(1)): m.group(2) for m in (re.match(r'OK (\d+) (\S+)', x) for x in open(os.path.join(CRAWL, 'fetch.log'), encoding='utf-8')) if m}

    def path(src, n):
        return os.path.join(DIR, meta[n][4]) if src == 'new' else os.path.join(CRAWL, f'{n}.pdf')

    def sha(src, n):
        return hashlib.sha256(open(path(src, n), 'rb').read()).hexdigest()

    adds = [(label, 'new', n, parts) for label, _, n, parts in PLAN] + [(label, 'crawl', n, parts) for label, _, n, parts in OLD]
    merges = [(label, 'crawl', n, parts) for label, n, parts in MERGE]
    need = {('new', n, p) for n, p in VOTE_PAGE.items()} | {(src, n, p) for _, src, n, ps in adds + merges for p, _ in ps}
    pages, used = {}, collections.Counter()
    for src, n in sorted({(src, n) for src, n, _ in need}):
        with pdfplumber.open(path(src, n)) as pdf:
            for p in sorted(p for a, b, p in need if (a, b) == (src, n)):
                pg = pdf.pages[p - 1]
                pages[src, n, p] = read_page(pg) + (page_text(pg),)

    numbers = set()                                        # 表の行から取れた議案番号

    def rows_of(label, src, n, parts):
        head = pages[src, n, parts[0][0]][2]               # 見出しの年と会の名が紙面にあること
        m = re.match(r'((?:平成|令和)(?:元|\d+)年度?)(.+)', label)
        if n != 148 and not (m.group(1) in head and m.group(2) in head):   # 148号は見出しが文字でない（画像で確かめた）
            # 取り込み済みの会期の呼び方と紙面の見出しが違う所（172号は「令和4年度第2回」）
            assert m.group(1) + '度' in head and m.group(2) in head, ('見出しが合わない', label, n)
        items = []
        for p, ix in parts:
            results = pages[src, n, p][0]
            assert results, ('結果の表が無い', n, p)
            for k, rows in enumerate(results):
                if ix is None or k == ix:
                    items += [result_item(row, (n, p)) for row in rows]
                    used[src, n, p] += len(rows) + sum('附議=' in sq(dec(row[1])) for row in rows)
        numbers.update(it['no'] for it in items if it['no'])
        return items

    new = []
    for label, src, n, parts in adds:
        items = rows_of(label, src, n, parts)
        year, month = month_key(label)
        members = []
        if src == 'new':
            r = meta[n]
            if n in VOTE_PAGE:
                members = add_votes(items, pages[src, n, VOTE_PAGE[n]][1], n)
            source = {'file': r[4], 'format': 'text-pdf-table', 'sha256': sha(src, n), 'kind': r[3],
                      'fetched_at': '2026-12-12', 'url': r[5], 'page_url': r[6]}
        else:
            source = {'file': f'{n}.pdf', 'format': 'text-pdf-table', 'sha256': sha(src, n), 'kind': 'かわべ議会報「審議結果一覧」',
                      'fetched_at': '2026-11-22', 'url': urls[n], 'page_url': None}
        seats = {str(x['seat']) for x in members}
        for it in items:
            assert set(it.get('votes', {})) <= seats, ('賛否のキーが議席に無い', n, it['title'])
            if n > 150:                                    # 150号までは議員別の表そのものが無い
                assert ('votes' in it) == (it.get('counts', {}).get('反対', 0) > 0), ('反対があるのに議員別が無い（または逆）', label, it['title'])
        new.append(((year, month), {'label': label, 'year': year, 'source': source, 'members': members, 'items': items}))

    grown = []
    for label, src, n, parts in merges:
        session = next(x for x in data['sessions'] if x['label'] == label)
        assert session['source']['sha256'] == sha(src, n), ('取り込み済みの会期と保存分のPDFが違う', label)
        before = len(session['items'])
        session['items'] = merge(session, rows_of(label, src, n, parts))
        grown.append((label, n, before, len(session['items'])))

    article = {('crawl', 148, 5): {'議案第32号'}}           # 表の外の附帯決議の文だけにある番号。表に無いので no に入れない
    for (src, n, p), (_, _, text) in sorted(pages.items()):
        if not used[src, n, p]:
            continue
        # 150号6ページは、画面に無い次のページの字が層に混じって本文が壊れるので、画像で数えた行数と比べる
        want = 22 if (src, n, p) == ('crawl', 150, 6) else len(ROW.findall(text))
        assert used[src, n, p] == want, ('本文の行の数と取れた行の数が違う', n, p, want, used[src, n, p])
        miss = set(NO.findall(text)) - numbers - article.get((src, n, p), set())
        assert not miss, ('本文にある議案番号が取れていない', n, p, miss)

    added = []
    for k, s in new:
        if sq(s['label']) in have:
            print('同じ会期名があるので足さない', s['label'])
            continue
        pos = next((i for i, o in enumerate(data['sessions']) if month_key(o['label']) < k), len(data['sessions']))
        data['sessions'].insert(pos, s)
        added.append(s)
        print(s['label'], '号', next(a[2] for a in adds if a[0] == s['label']), '議員', len(s['members']), '件', len(s['items']),
              '議員別あり', sum('votes' in i for i in s['items']), '件数あり', sum('counts' in i for i in s['items']),
              '反対ありで議員別なし', sum((i.get('counts') or {}).get('反対', 0) > 0 and 'votes' not in i for i in s['items']))
    for label, n, before, after in grown:
        print('足し込み', label, '号', n, before, '→', after)

    for o in original:                                     # 取り込み済みの議案・議員の並び・出典は変えない
        s = next(x for x in data['sessions'] if x['label'] == o['label'])
        assert {k: v for k, v in s.items() if k != 'items'} == {k: v for k, v in o.items() if k != 'items'}, ('取り込み済みの会期が変わった', o['label'])
        it = iter(s['items'])
        assert all(x in it for x in o['items']), ('取り込み済みの議案が変わった', o['label'])
    order = [month_key(s['label']) for s in data['sessions']]
    assert order == sorted(order, reverse=True) and len(set(order)) == len(order), ('会期の並び', order)
    more = sum(a - b for _, _, b, a in grown)
    print('会期', len(original), '→', len(data['sessions']), '・足した会期', len(added),
          '・その議案', sum(len(s['items']) for s in added), '・取り込み済みの会期に足した議案', more,
          '・足した中で議員別あり', sum('votes' in i for s in added for i in s['items']))
    print('議案の合計', sum(len(s['items']) for s in original), '→', sum(len(s['items']) for s in data['sessions']))
    words = collections.Counter(i['result_orig'] for s in data['sessions'] for i in s['items'])
    print('結果の語', words.most_common())

    if added or more:
        data['granularity'] = '議案×議決結果。議員別の賛否は、賛否が分かれた議案だけ'
        data['legend_note'] = ('かわべ議会報の審議結果一覧と「賛否が分かれた議案」の表（○賛成 ×反対。議長は記号なし、または「議長」）。'
                               '議員別の賛否は賛否が分かれた議案だけで、他の議案は議員別の記載が無い。'
                               '平成28年12月定例会以前の号には議員別の表が無く、分かれた議案も賛成・反対の数だけ。'
                               '平成30年3月〜令和2年3月定例会の一部（議会報155・156・157・160・163号）は画像PDFを2つのAIが書き写した。')
    if '--write' in sys.argv:
        tail = raw[len(raw.rstrip('\n')):]
        open(OUT, 'w', encoding='utf-8', newline='').write(json.dumps(data, ensure_ascii=False, indent=1) + tail)
        print('書き込んだ')
    else:
        print('点検だけ（書き込んでいない）')


main()
