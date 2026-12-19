"""高山市（212032）の「ぎかいだより」の文字のある表（上程議案一覧表と議案賛否一覧）を足す（2026-12-13）。

  - 一覧表：議案番号・件名・（付託／上程）・議決結果。
  - 賛否一覧：行が議案（「議第5〜34号」のようにまとめた行は、番号ごとに同じ記号を付ける）、列が議員24人。
    ○賛成 ●反対 退=退席 欠・休=欠席。「※○○議長は採決に加わりません」の列は議長。それ以外の空（斜線）の欄は「／」で統一語なし。
    「〃」は左の欄と同じ、ではなく上の欄と同じ。
点検：請願は、結果（採択・不採択）と記号の多い側が合うこと。合わなければ記号に統一語を付けない。
      賛否一覧の番号が一覧表にあること（一覧表がある号）。
使い方（リポジトリ直下）: python -X utf8 -I scripts\\giketsu\\takayama_text_build.py [--write]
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
DIR = os.path.join(ROOT, '_ai-out', 'gifu-new-20261212-grok', '212032')
CSV = os.path.join(ROOT, '_ai-out', 'gifu-new-20261212-grok.csv')
OUT = os.path.join(ROOT, 'data', 'giketsu', '21', '212032.json')
KINDS = '議題|議第|認第|報第|諮第|発議第|発議|請願第|陳情第|意見書第|決議第|承第|選第'
ONE = re.compile(rf'({KINDS})(\d+)号')
STD = {'○': '賛成', '〇': '賛成', '●': '反対', '退': '退席', '欠': '欠席', '休': '欠席'}


def sq(s):
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', s or ''))


def expand(label):
    """「議第13・34号」「議第81号～議第109号」→ 番号の並び。読めなければ None"""
    t = sq(label).replace('〜', '~').replace('～', '~')
    m = re.match(rf'({KINDS})', t)
    if not m:
        return None
    kind, out = m.group(1), []
    for part in re.split(r'[・、,]', t[len(kind):].replace('号', '').replace(kind, '')):
        r = re.fullmatch(r'(\d+)(?:~(\d+))?', part)
        if not r:
            return None
        a, b = int(r.group(1)), int(r.group(2) or r.group(1))
        out += [f'{kind}{k}号' for k in range(a, b + 1)]
    return out


def read(path):
    listed, votes, members, problems, meetings, chair = [], [], None, [], set(), None
    with pdfplumber.open(path) as pdf:
        for pg in pdf.pages:
            text = sq(pg.extract_text() or '')
            meetings |= {a + b for a, b in re.findall(r'(\d+月)(定例会)', text)}
            c = re.search(r'([一-龥々]{1,4})議長は(?:採決|裁決)に加わりません', text)
            if c:
                chair = c.group(1)
            for tb in pg.find_tables():
                t = tb.extract()
                head = [sq(x) for x in t[0]]
                if len(head) == 25 and any(sq(x) in STD for r in t for x in r[1:]):
                    cont = bool(members) and all(x in STD or x == '' for x in head[1:])   # 氏名の行が無い続きの表
                    names = members if cont else head[1:]
                    if not all(names):
                        problems.append(('氏名の欠けた表', names))
                        continue
                    if members and members != names:
                        problems.append(('氏名の並びが表で違う', names))
                    members = names
                    prev = None
                    for r in (t if cont else t[1:]):
                        nos = expand(r[0])
                        syms = [sq(x) for x in r[1:]]
                        if prev:
                            syms = [prev[k] if x == '〃' else x for k, x in enumerate(syms)]
                        prev = syms
                        if not nos:
                            problems.append(('行の番号が読めない', sq(r[0])))
                            continue
                        if not all(x in STD or x == '' for x in syms):
                            problems.append(('知らない記号', sq(r[0]), sorted(set(syms) - set(STD))))
                            continue
                        votes.append((sq(r[0]), nos, syms))
                    continue
                if not (len(head) >= 4 and ('番号' in head[0] or ONE.match(head[0]) or head[0] == '')):
                    continue
                res_i = next((i for i, h in enumerate(head) if h in ('議決結果', '結果')), None)
                if res_i is None:
                    if '番号' in head[0]:
                        problems.append(('結果の列の無い一覧表', head))
                    continue
                body = [list(r) for r in t[1:]]
                k = 0
                while k + 2 < len(body):
                    if sq(body[k + 1][0]) in ('~', '〜'):
                        three = body[k:k + 3]
                        merged = [next((x[c] for x in three if sq(x[c])), None) for c in range(len(body[k]))]
                        merged[0] = sq(three[0][0]) + '~' + sq(three[2][0])
                        body[k:k + 3] = [merged]
                    k += 1
                for r in body:
                    nos = expand(r[0])
                    if not nos:
                        if sq(r[0]) and '番号' not in sq(r[0]):
                            problems.append(('一覧表の番号が読めない', sq(r[0])[:20]))
                        continue
                    for no in nos:
                        listed.append({'no': no, 'title': sq(r[1]), 'result_orig': sq(r[res_i]) or None, 'date': None, 'check': None})
    return listed, votes, members, problems, meetings, chair


def main():
    d = json.load(open(OUT, encoding='utf-8'))
    have = {s['issue'] for s in d['sessions']}
    before = json.dumps(d['sessions'], ensure_ascii=False, sort_keys=True)
    meta = {}
    for r in csv.reader(open(CSV, encoding='utf-8-sig')):
        if r and r[0] == '212032':
            meta[os.path.basename(r[4])] = r
    issues = collections.defaultdict(list)
    for path in sorted(glob.glob(os.path.join(DIR, '**', '*.pdf'), recursive=True)):
        row = meta[os.path.basename(path)]
        m = re.search(r'第(\d+)号\((\d{4})年|第(\d+)号(?:（|\()平成(\d+)年|第(\d+)号(?:（|\()令和(元|\d+)年', row[2].replace('（', '(').replace('）', ')'))
        issue = int(re.search(r'第(\d+)号', row[2]).group(1))
        issues[issue].append((path, row))
    new, skipped = [], []
    for issue in sorted(issues, reverse=True):
        if issue in have:
            continue
        listed, votes, members, problems, meetings, chair, files = [], [], None, [], set(), None, []
        for path, row in issues[issue]:
            lst, vt, mem, pr, mt, ch = read(path)
            if mem and members and mem != members:
                problems.append(('ファイルで氏名が違う',))
            listed += lst
            votes += vt
            members = members or mem
            problems += pr
            meetings |= mt
            chair = chair or ch
            if lst or vt:
                files.append((path, row))
        if problems or not (listed or votes):
            skipped.append((issue, [os.path.basename(p) for p, _ in issues[issue]], len(listed), len(votes), problems[:4]))
            continue
        pub = sq(files[0][1][2])
        pm = re.search(r'(平成|令和)(元|\d+)年(\d+)月1日発行', pub)
        year = (2018 if pm.group(1) == '令和' else 1988) + (1 if pm.group(2) == '元' else int(pm.group(2)))
        month = int(pm.group(3))
        meet = {2: 12, 5: 3, 8: 6, 11: 9}[month]
        if f'{meet}月定例会' not in meetings:
            skipped.append((issue, '発行の月と定例会の月が合わない', sorted(meetings), month))
            continue
        if month == 2:
            year -= 1
        items, seen = [], {}
        for it in listed:
            if it['no'] in seen:
                skipped.append((issue, '一覧表に同じ番号が2回', it['no']))
            seen[it['no']] = it
            items.append(it)
        notes, mem_out, extra = [], [], []
        if members:
            ci = [k for k, nm in enumerate(members) if chair and nm.startswith(chair)]
            if votes and len(ci) != 1:
                skipped.append((issue, '議長が決まらない', chair))
                continue
            mem_out = [{'seat': k + 1, 'name': nm} for k, nm in enumerate(members)]
            for label, nos, syms in votes:
                hit = [no for no in nos if no in seen]
                if not hit:
                    if listed:
                        notes.append(f'賛否一覧の「{label}」は、一覧表に件名が無い。')
                    seen[label] = {'no': label, 'title': None, 'result_orig': None, 'date': None, 'check': None}
                    items.append(seen[label])
                    hit = [label]
                for no in hit:
                    it = seen[no]
                    v = {}
                    for k, x in enumerate(syms):
                        if x == '':
                            v[str(k + 1)] = {'orig': '／', 'std': '議長' if k == ci[0] else None}
                        else:
                            v[str(k + 1)] = {'orig': x, 'std': STD[x]}
                    if no.startswith('請願') and it['result_orig']:
                        yes = sum(1 for x in v.values() if x['std'] == '賛成')
                        ng = sum(1 for x in v.values() if x['std'] == '反対')
                        if ('不採択' in it['result_orig']) != (ng > yes):
                            for x in v.values():
                                if x['std'] in ('賛成', '反対'):
                                    x['std'] = None
                            notes.append(f'「{no}」は、記号の多い側と結果が合わないため、賛成・反対の統一語を付けていない。')
                    it['votes'] = v
                    it['counts'] = dict(collections.Counter(x['std'] for x in v.values() if x['std']))
            if any(x['orig'] == '／' and x['std'] is None for it in items for x in it.get('votes', {}).values()):
                notes.append('斜線の欄（辞職など）は「／」とし、統一語を付けていない。')
        path, row = files[0]
        new.append({'label': f'ぎかいだより第{issue}号（{meet}月定例会）', 'issue': issue, 'year': year,
                    'year_basis': '発行日と定例会の月から導出',
                    'source': {'file': os.path.basename(path), 'format': 'text-pdf-table', 'sha256': hashlib.sha256(open(path, 'rb').read()).hexdigest(),
                               'kind': '議会だより「上程議案一覧表」「議案賛否一覧」', 'fetched_at': '2026-12-12', 'page_url': row[6], 'url': row[5]},
                    'members': mem_out, 'items': items, 'notes': notes})
    for s in new:
        v = [i for i in s['items'] if 'votes' in i]
        print(s['label'], s['year'], '議案', len(s['items']), '賛否', len(v), '反対あり', sum(1 for i in v if i['counts'].get('反対')), '件名なし', sum(1 for i in s['items'] if not i['title']), s['notes'])
    for x in skipped:
        print('取り込まず', x)
    d['sessions'] = sorted(d['sessions'] + new, key=lambda s: -s['issue'])
    assert json.dumps([s for s in d['sessions'] if s['issue'] in have], ensure_ascii=False, sort_keys=True) == json.dumps(sorted(json.loads(before), key=lambda s: -s['issue']), ensure_ascii=False, sort_keys=True)
    print('会期', len(have), '→', len(d['sessions']), '・足した議案', sum(len(s['items']) for s in new))
    print('結果の語', collections.Counter(i['result_orig'] for s in new for i in s['items']).most_common())
    if '--write' in sys.argv:
        raw = open(OUT, encoding='utf-8', newline='').read()
        text = json.dumps(d, ensure_ascii=False, separators=(',', ':')) if raw.startswith('{"') else json.dumps(d, ensure_ascii=False, indent=1) + raw[len(raw.rstrip('\n')):]
        open(OUT, 'w', encoding='utf-8', newline='').write(text)
        print('書き込んだ')


main()
