"""中津川市（212067）の「本会議に提出された事件及び審議結果」（文字のあるPDF）を足す（2026-12-13）。

表は2種類：
  - 結果の表（議案番号・件名・提出年月日・審議結果・議決年月日。列の順は年で違うので見出しで見る。「備考」だけの表は採決の無い報告・陳情）。
    「〃」は上の行と同じ。
  - 賛否の分かれた議案の表（会派・氏名・議案ごとの記号・末尾に議決結果と賛否の数）。
点検：分かれた表の議案が結果の表にあること・刷られた賛成と反対の数が記号の数と合うこと（合わなければ notes に残す）・
      本文の行の頭の議案番号が全部取り込まれていること。
使い方（リポジトリ直下）: python -X utf8 -I scripts\\giketsu\\nakatsugawa_build.py [--write]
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
DIR = os.path.join(ROOT, '_ai-out', 'gifu-new-20261212-gemini', '212067')
CSV = os.path.join(ROOT, '_ai-out', 'gifu-new-20261212-gemini.csv')
OUT = os.path.join(ROOT, 'data', 'giketsu', '21', '212067.json')
KINDS = '議|認|報|請願|陳情|発議|議員提出議案|市会発議|諮|承|選|同意|意見書|決議'
NO = re.compile(rf'({KINDS})第(\d+)号')
STD = {'○': '賛成', '〇': '賛成', '◯': '賛成', '×': '反対', '欠席': '欠席', '欠': '欠席', '退席': '退席', '退': '退席', '除斥': '除斥', '棄権': '棄権', '議長': '議長'}


def sq(s):
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', s or ''))


def sym(s):
    v = re.sub(r'\s+', '', s or '')
    return {'欠六': '欠席'}.get(v, unicodedata.normalize('NFKC', v) if v not in ('○', '〇', '◯', '×') else v)


def to_date(s):
    m = re.search(r'([RHＲＨ]|令和|平成)(元|\d+)[.,、年](\d+)[.,、月](\d+)', sq(s))
    if not m:
        return None
    era = {'R': '令和', 'H': '平成'}.get(m.group(1), m.group(1))
    y = m.group(2)
    return f'{era}{"元" if y in ("1", "元") else int(y)}年{int(m.group(3))}月{int(m.group(4))}日'


def read(path):
    items, split, members, problems = [], [], None, []
    with pdfplumber.open(path) as pdf:
        text = [sq(line) for p in pdf.pages for line in (p.extract_text() or '').split('\n')]
        tables = [t.extract() for p in pdf.pages for t in p.find_tables()]
    last = {}
    for t in tables:
        head = [sq(c) for c in t[0]]
        if head and head[0].startswith('会派'):
            names_row = t[1]
            cols = [i for i in range(1, len(names_row) - 1) if sq(names_row[i])]
            groups, g = [], None
            for i in range(1, len(names_row) - 1):
                g = sq(t[0][i]) or g
                if i in cols:
                    groups.append(g)
            names = [sq(names_row[i]) for i in cols]
            mem = [{'seat': k + 1, 'name': n, 'group': groups[k], 'vacant': False} for k, n in enumerate(names)]
            if members is None:
                members = mem
            elif [m['name'] for m in mem] != [m['name'] for m in members]:
                problems.append(('氏名の並びが表で違う', names))
                continue
            for r in t[2:]:
                m = NO.search(sq(''.join(c or '' for c in r[:cols[0]])))
                if not m:
                    if sq(''.join(c or '' for c in r)).startswith('賛否分かれず'):
                        continue
                    if any(sym(r[i]) in STD for i in cols):
                        problems.append(('番号の読めない行', sq(''.join(c or '' for c in r[:cols[0]]))[:30]))
                    continue
                syms = [sym(r[i]) or '／' for i in cols]    # 空のマスは斜線の欄（画像で確認。理由は資料に無い）
                if not all(s in STD or s == '／' for s in syms):
                    problems.append(('知らない記号', m.group(0), syms))
                    continue
                tail = sq(r[-1])
                yes = re.search(r'賛(\d+)', tail)
                no = re.search(r'反(\d+)', tail)
                split.append((m.group(0), syms, int(yes.group(1)) if yes else None, int(no.group(1)) if no else None, tail))
            continue
        if len(head) < 3 or head[0] != '議案番号' or head[1] != '件名':
            if NO.search(sq(''.join(c or '' for r in t for c in r[:1]))):
                problems.append(('見出しの分からない表', head[:5]))
            continue
        res_i = head.index('審議結果') if '審議結果' in head else None
        date_i = head.index('議決年月日') if '議決年月日' in head else None
        for r in t[1:]:
            c0 = sq(r[0])
            if not c0 or c0 == '議案番号':
                continue
            m = NO.fullmatch(c0)
            if not m:
                problems.append(('番号の形が違う行', c0[:20]))
                continue
            res = date = None
            if res_i is not None:
                v = sq(r[res_i])
                res = last.get('res') if v == '〃' else (v or None)
                if res:
                    last['res'] = res
            if date_i is not None:
                v = sq(r[date_i])
                date = last.get('date') if v.startswith('〃') else to_date(v)
                if date:
                    last['date'] = date
            items.append({'no': c0, 'title': sq(r[1]), 'result_orig': res, 'date': date, 'check': None})
    by = collections.defaultdict(list)
    for it in items:
        by[it['no']].append(it)
    notes = []
    for no, syms, yes, ng, tail in split:
        if not by[no]:
            problems.append(('分かれた表の議案が結果の表に無い', no))
            continue
        it = by[no][-1]
        votes = {str(k + 1): {'orig': s, 'std': STD.get(s)} for k, s in enumerate(syms)}
        cnt = collections.Counter(v['std'] for v in votes.values() if v['std'])
        if '／' in syms and not any('斜線' in n for n in notes):
            notes.append('斜線の欄は「／」とし、統一語を付けていない（理由は資料に無い）。')
        it.update({'votes': votes, 'counts': dict(cnt), 'printed_yes': yes, 'printed_no': ng})
        if (yes is not None and yes != cnt['賛成']) or (ng is not None and ng != cnt['反対']):
            notes.append(f'「{no}」は、記号の数（賛成{cnt["賛成"]}・反対{cnt["反対"]}）と資料に刷られた数（賛{yes}・反{ng}）が合わない。資料のまま残した。')
    in_text = {m.group(0) for m in (NO.match(line) for line in text) if m}
    miss = sorted(in_text - set(by) - {s[0] for s in split})
    if miss:
        problems.append(('本文にある番号が取れていない', miss))
    return members or [], items, notes, problems


def main():
    d = json.load(open(OUT, encoding='utf-8'))
    have = {s['label'] for s in d['sessions']}
    before = json.dumps(d['sessions'], ensure_ascii=False, sort_keys=True)
    meta = {}
    for r in csv.reader(open(CSV, encoding='utf-8-sig')):
        if r and r[0] == '212067':
            meta[os.path.basename(r[4])] = r
    new, skipped = [], []
    for path in sorted(glob.glob(os.path.join(DIR, '**', '*.pdf'), recursive=True)):
        fn = os.path.basename(path)
        row = meta[fn]
        label = sq(row[2])
        m = re.match(r'(令和|平成)(元|\d+)年', label)
        if not m or not re.search(r'(定例会|臨時会)$', label):
            continue
        if label in have:
            continue
        year = (2018 if m.group(1) == '令和' else 1988) + (1 if m.group(2) == '元' else int(m.group(2)))
        members, items, notes, problems = read(path)
        if problems or not items:
            skipped.append((fn, label, len(items), problems[:4]))
            continue
        new.append({'label': label, 'year': year,
                    'source': {'file': fn, 'format': 'text-pdf-table', 'sha256': hashlib.sha256(open(path, 'rb').read()).hexdigest(),
                               'kind': '本会議に提出された事件及び審議結果', 'fetched_at': '2026-12-12', 'page_url': row[6], 'url': row[5]},
                    'members': members, 'items': items, 'notes': notes})

    def order(s):
        m = re.match(r'(令和|平成)(元|\d+)年(\d+)月', s['label'])
        y = (2018 if m.group(1) == '令和' else 1988) + (1 if m.group(2) == '元' else int(m.group(2)))
        return (y, int(m.group(3)))

    for s in sorted(new, key=order):
        print(s['label'], '議案', len(s['items']), '賛否あり', sum(1 for i in s['items'] if 'votes' in i), '議員', len(s['members']), '結果なし', sum(1 for i in s['items'] if not i['result_orig']), '合わない' if s['notes'] else '')
    for x in skipped:
        print('取り込まず', x)
    d['sessions'] = sorted(d['sessions'] + new, key=order, reverse=True)
    assert json.dumps(sorted([s for s in d['sessions'] if s['label'] in have], key=order, reverse=True), ensure_ascii=False, sort_keys=True) == json.dumps(sorted(json.loads(before), key=order, reverse=True), ensure_ascii=False, sort_keys=True)
    print('会期', len(have), '→', len(d['sessions']), '・足した議案', sum(len(s['items']) for s in new), '・うち賛否あり', sum(1 for s in new for i in s['items'] if 'votes' in i))
    print('結果の語', collections.Counter(i['result_orig'] for s in new for i in s['items']).most_common())
    print('記号', collections.Counter(v['orig'] for s in new for i in s['items'] for v in i.get('votes', {}).values()))
    for s in new:
        for n in s['notes']:
            print('  ', s['label'], n)
    if '--write' in sys.argv:
        raw = open(OUT, encoding='utf-8', newline='').read()
        text = json.dumps(d, ensure_ascii=False, separators=(',', ':')) if raw.startswith('{"') else json.dumps(d, ensure_ascii=False, indent=1) + ('\n' if raw.endswith('\n') else '')
        open(OUT, 'w', encoding='utf-8', newline='').write(text)
        print('書き込んだ')


main()
