"""度会町（244708）：定例会・臨時会の会議録PDFの採決の記録から議決結果を作る（2026-12-07）。
入力：_ai-out/giketsu-batch/mie/244708/（manifest.tsv と pdf/）。町の「定例会会議録」年ページ（平成25年〜令和8年）の会議録PDF。
 - 1会期の会議録は日ごとの複数PDF。表紙の「令和8年第1回度会町議会定例会会議録」で会期にまとめる。
 - 採決の記録：「議案第N号 件名に対し、原案に賛成の方の挙手を求めます。（全員挙手）○議長 賛成全員であります。よって、議案第N号は、原案どおり可決されました。」
   これを1件として読み、件名・採決の方法（tally_orig＝挙手の記録と議長の宣告）・結果（result_orig）を付ける。
 - 議員別の賛否は会議録に名前が出ない（全員挙手・賛成全員など）。名前が出た場合は notes に書く（現時点では扱わない）。
 - 議席・氏名は表紙の「出席議員」「欠席議員」から読み、会期の members に付ける（欠席は vacant でなく欠席として notes に）。
"""
import hashlib
import json
import os
import re
import unicodedata
from collections import OrderedDict

import pdfplumber

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE = os.path.join(ROOT, '_ai-out', 'giketsu-batch', 'mie', '244708')
OUT = os.path.join(ROOT, 'data', 'giketsu', '24', '244708.json')
NO = r'(?:議員提出議案第\d+号|議案第\d+号|発議第\d+号|認定第\d+号|諮問第\d+号|請願第\d+号|同意第\d+号|報告第\d+号|選挙第\d+号)'


def nf(s):
    return unicodedata.normalize('NFKC', s)


def result_word(r):
    for w in ('不採択', '採択', '不承認', '承認', '不同意', '同意', '認定', '否決', '可決'):
        if w in r:
            return w
    return r


def read(path):
    cache = os.path.join(os.path.dirname(os.path.dirname(path)), 'txt', os.path.basename(path) + '.txt')
    if os.path.exists(cache):
        pages = open(cache, encoding='utf-8').read().split('')
    else:
        with pdfplumber.open(path) as p:
            pages = [nf(pg.extract_text() or '') for pg in p.pages]
        os.makedirs(os.path.dirname(cache), exist_ok=True)
        open(cache, 'w', encoding='utf-8').write(''.join(pages))
    lines = []
    for t in pages:
        for l in t.split('\n'):
            if re.fullmatch(r'\s*\d+\s*', l):
                continue
            lines.append(l.strip())
    return lines


def parse(lines):
    head = lines[0] if lines else ''
    m = re.match(r'((?:令和|平成)(?:\d+|元)年\s*第\d+回)\s*度会町議会\s*(定例会|臨時会)', head)
    label = (m.group(1).replace(' ', '') + m.group(2)) if m else None
    jd = re.search(r'開議\s*((?:令和|平成)(?:\d+|元)年\d+月\d+日)', '\n'.join(lines[:30]))
    date = jd.group(1) if jd else None
    txt = ''.join(lines)
    txt = re.sub(r'\s+', '', txt)
    items = []
    pat = re.compile(r'(' + NO + r')(?:)?((?:(?!' + NO + r'|よって).){1,250}?)(?:に)?対(?:し|して)、?(?:原案に|採択することに|同意することに|可決することに|委員長報告のとおりに決することに、?)?(?:賛成の方|同意する方)の?挙手を?求めます。(.{0,120}?)よって、?(?:修正部分を除く)?(' + NO + r')(?:(?!よって).){0,100}?は、?((?:原案(?:どおり|のとおり|に))?(?:不採択|採択|不承認|承認|不同意|同意|認定|否決|可決)[^。]{0,25}?)。')
    for mm in pat.finditer(txt):
        no, title, mid, no2, res = mm.groups()
        items.append({'no': no, 'title': title, 'mid': mid, 'no2': no2, 'result_orig': result_word(res), 'date': date})
    return label, date, items


def roster(lines):
    t = '\n'.join(lines[:30])
    mem = []
    mm = re.search(r'出席議員(.*?)欠席議員', t, re.S)
    ab = re.search(r'欠席議員(.*?)地方自治法', t, re.S)
    for blk, st in ((mm.group(1) if mm else '', 'present'), (ab.group(1) if ab else '', 'absent')):
        for s, n in re.findall(r'(\d+)番\s*([^\d]+?)(?=\s*\d+番|\s*$)', blk.replace('\n', ' ')):
            mem.append((int(s), re.sub(r'\s+', '', n), st))
    return mem


def main():
    man = {}
    for l in open(os.path.join(BASE, 'manifest.tsv'), encoding='utf-8').read().splitlines():
        c = l.split('\t')
        man[c[3]] = c
    sess = OrderedDict()
    problems = []
    for f in sorted(os.listdir(os.path.join(BASE, 'pdf'))):
        path = os.path.join(BASE, 'pdf', f)
        try:
            lines = read(path)
        except Exception as e:
            problems.append(f'{f}：読めず {e}')
            continue
        label, date, items = parse(lines)
        if not label:
            problems.append(f'{f}：表紙の会期名が読めず')
            continue
        raw = open(path, 'rb').read()
        s = sess.setdefault(label, {'label': label, 'files': [], 'items': [], 'roster': {}, 'dates': []})
        c = man.get(f, ['', '', '', f])
        s['files'].append({'file': f, 'sha256': hashlib.sha256(raw).hexdigest(), 'page_url': c[1], 'url': c[2], 'date': date})
        for r in roster(lines):
            s['roster'].setdefault(r[0], r[1])
        txt0 = re.sub(r'\s+', '', ''.join(lines))
        got = {i['no'] for i in items}
        miss = [c for c in dict.fromkeys(re.findall(r'よって、?(?:修正部分を除く)?(' + NO + r')', txt0)) if c not in got]
        if miss:
            s.setdefault('unread', []).append(f'{f}：結論の文はあるが採決の記録の形が違い読まなかった（' + '・'.join(miss) + '）')
        for it in items:
            if it['no'] != it['no2']:
                problems.append(f'{label} {f}：番号が合わない {it["no"]} / {it["no2"]}（取り込まない）')
                s.setdefault('unread', []).append(f'{f}：{it["no"]} と {it["no2"]} の採決の記録が続いていて読み分けられなかった')
                continue
            s['items'].append(it)
    sessions = []
    for label, s in sess.items():
        m = re.match(r'(令和|平成)(\d+|元)年', label)
        n = 1 if m.group(2) == '元' else int(m.group(2))
        year = (2018 + n) if m.group(1) == '令和' else (1988 + n)
        items = []
        seen = {}
        for it in s['items']:
            key = it['no']
            if key in seen:
                problems.append(f'{label}：{key} が2回（再議か重複）')
            tally = it['mid'].strip()
            row = {'no': it['no'], 'title': it['title'], 'date': it['date'], 'result_orig': it['result_orig'], 'tally_orig': tally, 'check': None}
            seen[key] = row
            items.append(row)
        src = s['files'][0]
        sessions.append({'label': label, 'year': year,
                         'source': {'file': ', '.join(x['file'] for x in s['files']), 'format': 'text-pdf-minutes',
                                    'sha256': src['sha256'], 'kind': '度会町議会の定例会・臨時会会議録（採決の記録）', 'fetched_at': '2026-12-07',
                                    'page_url': src['page_url'], 'url': src['url']},
                         'members': [{'seat': k, 'name': v, 'group': None, 'vacant': False} for k, v in sorted(s['roster'].items())],
                         'notes': s.get('unread', []), 'items': items})
    sessions.sort(key=lambda x: (x['year'], x['label']), reverse=True)
    d = {'area_code': '244708', 'council': '度会町議会', 'schema': 'giketsu-v0-draft',
         'granularity': '議案×議決結果のみ（議員別の賛否なし）', 'roster_verified': None,
         'legend_note': '度会町議会の定例会・臨時会の会議録PDFにある採決の記録（「賛成の方の挙手を求めます」「賛成全員であります」「よって、議案第N号は、原案どおり可決されました」）から作った。議員別の賛否は会議録に名前が出ないため付けていない。tally_orig は挙手の記録と議長の宣告。',
         'sessions': sessions}
    json.dump(d, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    open(OUT, 'a', encoding='utf-8').write('\n')
    print(len(sessions), '会期', sum(len(s['items']) for s in sessions), '件')
    for p in problems:
        print(p)
    from collections import Counter
    print(Counter(i['result_orig'] for s in sessions for i in s['items']).most_common())
    print(Counter(i['tally_orig'] for s in sessions for i in s['items']).most_common(12))


if __name__ == '__main__':
    main()
