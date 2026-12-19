"""飛騨市（212172）の「上程・議決（等）結果」を足す（2026-12-13）。

資料：
  - PDF（平成25年第1回〜令和5年第3回）。表の列は「議案番号・件名・上程日・議決結果」（4列）か
    「議案番号・事件名・上程日・報告又/議決日・結果」（5列）。4列の表には議決日が無いので date は空（上程日を議決日にしない）。
  - HTML のページ（令和5年第4回〜）。全議案の表と「賛否が分かれた議案」の議員別の表。
結果の欄が空の行がある会期（開会中のもの）は取り込まない。取り込み済みの会期（令和8年第2回・第4回定例会）は変えない。
点検：PDF は本文の行の頭の議案番号の数と、取り込んだ行の数が一致すること。
使い方（リポジトリ直下）: python -X utf8 -I scripts\\giketsu\\hida_build.py [--write]
"""
import collections
import csv
import glob
import hashlib
import html
import json
import os
import re
import sys

import pdfplumber

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DIR = os.path.join(ROOT, '_ai-out', 'gifu-new-20261212-gemini', '212172')
CSV = os.path.join(ROOT, '_ai-out', 'gifu-new-20261212-gemini.csv')
OUT = os.path.join(ROOT, 'data', 'giketsu', '21', '212172.json')
KIND_PDF = '飛騨市議会「上程・議決結果」のPDF'
KIND_HTML = '飛騨市議会「上程・議決等結果」のページ'
FETCHED = '2026-12-12'
Z = str.maketrans('０１２３４５６７８９', '0123456789')
KINDS = '報告|承認|議案|認定|諮問|請願|陳情|発議|同意|選挙|選任|意見書|意見|決議|動議'
NO = re.compile(rf'^({KINDS})第?(\d+)号')
STD = {'○': '賛成', '〇': '賛成', '×': '反対', '欠席': '欠席', '除斥': '除斥', '退席': '退席', '棄権': '棄権'}
# 会期名は市の一覧ページのリンクの文字（収集記録の3列目）。PDF の本文には会期名が無い
HEAD = re.compile(r'(平成31年・令和元年|(?:令和|平成)(?:元|\d+)年)第(\d+)回(?:飛騨市議会)?(定例会|臨時会)')

def sq(s):
    return re.sub(r'[\s　​]', '', s or '').translate(Z)


def dd(s):
    """同じ字が4回ずつ重なって取れる行（太字の見出し）を1つにする。"""
    return re.sub(r'(.)\1{3}', r'\1', s)


def session_name(link_text):
    m = HEAD.search(sq(link_text))
    assert m, ('会期名が読めない', link_text)
    ystr, n = m.group(1), int(m.group(2))
    if ystr == '平成31年・令和元年':
        ystr = '平成31年' if n == 1 else '令和元年'          # 第1回は2〜3月、第2回以降は5月より後
    e = re.match(r'(令和|平成)(元|\d+)年', ystr)
    year = (2018 if e.group(1) == '令和' else 1988) + (1 if e.group(2) == '元' else int(e.group(2)))
    return f'{ystr}第{n}回{m.group(3)}', ystr, year


def pdf_session(path, link_text):
    label, ystr, year = session_name(link_text)
    with pdfplumber.open(path) as pdf:
        text = '\n'.join(dd(p.extract_text() or '') for p in pdf.pages)
        rows = [r for p in pdf.pages for t in p.extract_tables() for r in t]
    items, five = [], None
    for r in rows:
        cells = [sq(c) for c in r]
        if cells and cells[0].startswith('議案番号'):
            five = len(cells) == 5
            continue
        if not cells or cells[0].endswith('番号'):
            continue
        no = NO.match(cells[0])
        # 番号の無い行（議員派遣・懲罰動議）は、件名と結果があるものだけ番号を空（動議は「動議」）にして取り込む
        unnumbered = not no and cells[0] in ('', '動議') and len(cells) in (4, 5) and cells[1] and cells[-1]
        if not no and not unnumbered:
            continue
        assert len(cells) in (4, 5), (path, cells)
        date = None
        if len(cells) == 5 and re.fullmatch(r'\d+月\d+日', cells[3]):
            date = ystr + cells[3]
        items.append({'no': f'{no.group(1)}第{no.group(2)}号' if no else cells[0], 'title': cells[1], 'date': date, 'result_orig': cells[-1] or None, 'check': None})
    in_text = [f'{a}第{b}号' for a, b in (mm.groups() for mm in (NO.match(sq(line)) for line in text.split('\n')) if mm)]
    miss = collections.Counter(in_text) - collections.Counter(i['no'] for i in items)
    return label, year, items, miss


def cells_of(tr):
    out = []
    for c in re.findall(r'<t[hd][^>]*>(.*?)</t[hd]>', tr, re.S | re.I):
        c = re.sub(r'<br\s*/?>', '\n', c)
        out.append(html.unescape(re.sub(r'<[^>]+>', '', c)).replace('​', '').replace('\xa0', ' ').strip())
    return out


def html_session(path, link_text):
    label, ystr, year = session_name(link_text)
    s = open(path, encoding='utf-8', errors='ignore').read()
    items, by, members, problems = [], {}, [], []
    # 全議案の表（いちばん内側の table だけを読む）
    for t in re.finditer(r'<table(?:(?!<table).)*?</table>', s, re.S | re.I):
        rows = [cells_of(r) for r in re.findall(r'<tr.*?</tr>', t.group(0), re.S | re.I)]
        if not rows:
            continue
        head = [sq(c) for c in rows[0]]
        if head[:1] == ['議員名']:                        # 賛否の表：直前の「・議案第◯号」の段落の議案に付ける
            before = s[:t.start()]
            paras = [sq(html.unescape(re.sub(r'<[^>]+>', '', p))) for p in re.findall(r'<p[^>]*>(.*?)</p>', before[before.rfind('賛否が分かれた'):], re.S)]
            after_table = before[before.rfind('</table>'):] if before.rfind('</table>') > before.rfind('賛否が分かれた') else before[before.rfind('賛否が分かれた'):]
            near = [sq(html.unescape(re.sub(r'<[^>]+>', '', p))) for p in re.findall(r'<p[^>]*>(.*?)</p>', after_table, re.S)]
            nos = [f'{a}第{b}号' for p in (near or paras) if p.startswith('・') for a, b in re.findall(rf'({KINDS})第(\d+)号', p)]
            names = [sq(c) for c in rows[0][1:]]
            syms = [sq(c) for c in rows[1][1:]]
            if not nos or len(names) != len(syms):
                problems.append(('賛否の表の議案が分からない', nos, len(names), len(syms)))
                continue
            if not members:
                members = names
            assert names == members, ('氏名の並びが表で違う', path)
            votes = {}
            for k, v in enumerate(syms):
                chair = '議長' in v
                orig = '議長' if chair else v
                std = '議長' if chair else STD.get(v)
                assert std, ('知らない記号', path, v)
                votes[str(k + 1)] = {'orig': orig, 'std': std}
            for no in nos:
                by.setdefault(no, []).append(votes)
            continue
        if head[:2] != ['区分', '番号']:
            continue
        res_i = head.index('結果')
        date_i = [i for i, h in enumerate(head) if h.startswith('議決日')][0]
        kubun = ''
        for c in rows[1:]:
            if not any(c):
                continue
            joined = re.match(rf'^({KINDS})第(\d+)号(修正案)$', sq(c[0]))
            if joined and len(c) == len(head) - 1:         # 区分と番号の欄がつながった行（修正案）
                d = sq(c[date_i - 1])
                items.append({'no': sq(c[0]), 'title': sq(c[1]), 'date': ystr + d if re.fullmatch(r'\d+月\d+日', d) else None,
                              'result_orig': sq(c[res_i - 1]) or None, 'check': None})
                continue
            if len(c) == len(head) - 1:                   # 区分の欄が上の行とつながっている
                c = [kubun] + c
            if len(c) != len(head):
                problems.append(('列の数が違う行', c[:3]))
                continue
            kubun = sq(c[0]) or kubun
            num = sq(c[1])
            if not num.isdigit():
                problems.append(('番号が読めない行', c[:3]))
                continue
            d = sq(c[date_i])
            items.append({'no': f'{kubun}第{num}号', 'title': sq(c[2]), 'date': ystr + d if re.fullmatch(r'\d+月\d+日', d) else None,
                          'result_orig': sq(c[res_i]) or None, 'check': None})
    for it in items:
        v = by.pop(it['no'], None)
        if v:
            assert len(v) == 1, ('同じ議案に賛否の表が2つ', path, it['no'])
            it['votes'] = v[0]
            it['counts'] = dict(collections.Counter(x['std'] for x in v[0].values()))
    if by:
        problems.append(('賛否の表の議案が一覧に無い', sorted(by)))
    return label, year, items, [{'seat': k + 1, 'name': n, 'group': None, 'vacant': False} for k, n in enumerate(members)], problems


def main():
    d = json.load(open(OUT, encoding='utf-8'))
    have = {s['label'] for s in d['sessions']}
    before = json.dumps(d['sessions'], ensure_ascii=False, sort_keys=True)
    meta = {}
    for r in csv.reader(open(CSV, encoding='utf-8-sig')):
        if r and r[0] == '212172':
            meta[os.path.basename(r[4])] = r
    new, skipped = [], []
    for path in sorted(glob.glob(os.path.join(DIR, '**', '*.*'), recursive=True)):
        fn = os.path.basename(path)
        row = meta[fn]
        members = []
        if fn.endswith('.pdf'):
            label, year, items, miss = pdf_session(path, row[2])
            if miss:
                skipped.append((fn, label, '本文にある番号が取れていない', dict(miss)))
                continue
            kind, fmt = KIND_PDF, 'text-pdf-table'
        else:
            label, year, items, members, problems = html_session(path, row[2])
            if problems:
                skipped.append((fn, label, '読めない箇所', problems))
                continue
            kind, fmt = KIND_HTML, 'html-table'
        if not items or any(not i['result_orig'] for i in items):
            skipped.append((fn, label, '結果の欄が空の行がある', sum(1 for i in items if not i['result_orig']), len(items)))
            continue
        if label in have or label in {s['label'] for s in new}:
            skipped.append((fn, label, '同じ会期名がある'))
            continue
        new.append({'label': label, 'issue': None, 'year': year,
                    'source': {'file': fn, 'format': fmt, 'sha256': hashlib.sha256(open(path, 'rb').read()).hexdigest(), 'kind': kind, 'fetched_at': FETCHED,
                               'page_url': row[6], 'url': row[5]},
                    'members': members, 'items': items})
        if any('すべき' in i['result_orig'] for i in items):
            new[-1]['notes'] = ['資料の結果の欄に「原案を可決（認定）すべきものと決定」という言い方があり、字のとおりにしている。']

    def order(s):
        m = re.match(r'(令和|平成)(元|\d+)年第(\d+)回', s['label'])
        return ((2018 if m.group(1) == '令和' else 1988) + (1 if m.group(2) == '元' else int(m.group(2))), int(m.group(3)))

    for s in sorted(new, key=order):
        v = sum(1 for i in s['items'] if 'votes' in i)
        print(s['label'], '議案', len(s['items']), '賛否あり', v, sorted({i['result_orig'] for i in s['items']}) if len(sys.argv) > 2 else '')
    for x in skipped:
        print('取り込まず', x)
    d['sessions'] = sorted(d['sessions'] + new, key=order, reverse=True)
    assert json.dumps(sorted([s for s in d['sessions'] if s['label'] in have], key=lambda s: order(s), reverse=True), ensure_ascii=False, sort_keys=True) == before
    print('会期', len(have), '→', len(d['sessions']), '・足した議案', sum(len(s['items']) for s in new), '・うち賛否あり', sum(1 for s in new for i in s['items'] if 'votes' in i))
    print('結果の語', collections.Counter(i['result_orig'] for s in new for i in s['items']).most_common())
    d['granularity'] = '議案×議決結果。議員別の賛否は、賛否が分かれた議案のみ'
    d['legend_note'] = ('飛騨市公式サイトの「上程・議決（等）結果」（PDFとページ）。議員別の賛否は「賛否が分かれた議案」の表があるページ（令和5年第4回以降）だけで、'
                        '○賛成・×反対。氏名は姓のみ。平成25年〜令和5年第3回のPDFには議員別の賛否が無い。4列の表（上程日だけ）の会期は議決日を空にしている。')
    if '--write' in sys.argv:
        raw = open(OUT, encoding='utf-8', newline='').read()
        text = json.dumps(d, ensure_ascii=False, separators=(',', ':')) if raw.startswith('{"') else json.dumps(d, ensure_ascii=False, indent=1) + ('\n' if raw.endswith('\n') else '')
        open(OUT, 'w', encoding='utf-8', newline='').write(text)
        print('書き込んだ')


main()
