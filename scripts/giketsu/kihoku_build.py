"""紀北町（245437）：定例会・臨時会の会議録PDF（採決の日のもの）の本会議の採決の記録から議決結果を作る（2026-12-07）。
入力：_ai-out/giketsu-batch/mie/245437/（manifest.tsv と pdf/）。町の「会議録」年ページ（令和4年〜令和8年）。
 - 取り込んだのは、各会期の「委員長報告、質疑、討論、採決、閉会」の日のPDFと、1日だけの臨時会のPDF。
 - 本会議の採決の記録：「日程第N 議案第M号 件名を議題といたします。…日程第N 議案第M号については、委員長報告のとおり決定することに賛成の方は起立を願います。（全員起立／多数起立）議長 起立全員です。したがって、本案は委員長報告のとおり可決することに決定いたしました。」
   これを1件として読み、件名・採決の方法（tally_orig＝起立の記録と議長の宣告）・結果（result_orig）を付ける。
 - 議員別の賛否は会議録に名前が出ない（全員起立・多数起立。多数のときも起立した人数・氏名は書かれない）。
 - 令和3年以前の会議録は町のページに無い（年ページは令和4年〜令和8年）。
"""
import hashlib
import json
import os
import re
import unicodedata

import pdfplumber

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE = os.path.join(ROOT, '_ai-out', 'giketsu-batch', 'mie', '245437')
OUT = os.path.join(ROOT, 'data', 'giketsu', '24', '245437.json')
NOP = r'(?:意見書案第\d+号|決議案第\d+号|議員提出議案第\d+号|議案第\d+号|発議第\d+号|認定第\d+号|諮問第\d+号|請願第\d+号|陳情第\d+号|同意第\d+号|報告第\d+号|選挙第\d+号|発委第\d+号)'


def nf(s):
    return unicodedata.normalize('NFKC', s)


def read(path):
    with pdfplumber.open(path) as p:
        pages = [nf(pg.extract_text() or '') for pg in p.pages]
    lines = []
    for t in pages:
        for l in t.split('\n'):
            if re.fullmatch(r'\s*\d+\s*', l):
                continue
            lines.append(l.strip())
    return lines


def head_info(lines):
    t = '\n'.join(lines[:12])
    m = re.search(r'((?:令和|平成)(?:\d+|元)年?)\s*\(\d{4}年\)\s*(\d+)月\s*紀北町議会\s*(定例会|臨時会)', t)
    label = None
    if m:
        label = f'{m.group(1).rstrip("年")}年{m.group(2)}月{m.group(3)}'
    else:
        m = re.search(r'((?:令和|平成)(?:\d+|元)年)\s*(?:\(\d{4}年\))?\s*(?:第\d+回)?\s*紀北町議会\s*(臨時会|定例会)', t)
        if m:
            label = f'{m.group(1)}{m.group(2)}'
    jd = re.search(r'開\s*会\s*((?:令和|平成)(?:\d+|元)年\d+月\d+日)', t.replace(' ', ''))
    return label, (jd.group(1) if jd else None), t


def roster(t):
    mem = []
    t2 = t.replace('\n', ' ')
    mm = re.search(r'出\s*席\s*議\s*員(.*?)欠\s*席\s*議\s*員(.*?)(?:地方自治法|$)', t2)
    if not mm:
        return mem
    for blk, st in ((mm.group(1), 'present'), (mm.group(2), 'absent')):
        for s, n in re.findall(r'(\d+)番\s*((?:[^\d番]|番(?!\s*\d))+?)(?=\s*\d+番|$)', blk):
            mem.append((int(s), re.sub(r'\s+', '', n), st))
    return mem


def parse(lines):
    txt = re.sub(r'\s+', '', '\n'.join(lines))
    items = []
    titles, tpos = {}, []
    for m in re.finditer(r'(?:追加)?日程第(\d+)(' + NOP + r')((?:(?!日程第).){1,200}?)を議題と?いたします。', txt):
        titles[(m.group(1), m.group(2))] = m.group(3)
        tpos.append((m.start(), m.group(1), m.group(2), m.group(3)))
    END = r'(?:決定いたしました|決定しました|決しました|いたしました|しました)'
    ask = re.compile(r'(?:追加)?日程第(\d+)(' + NOP + r')([^。]{0,200}?)賛成の方は起立を?(?:お)?願い(?:ます|いたします|します)。(.{0,160}?)(?:したがって|よって)、([^。]{1,80}?)' + END + '。')
    for m in ask.finditer(txt):
        n, no, between, mid, res = m.groups()
        vm = re.match(r'\(([^()]*)\)(.*)', mid)
        vote, decl = (vm.group(1), vm.group(2)) if vm else ('', mid)
        items.append({'no': no, 'title': titles.get((n, no)) or re.split(r'(?:について|につき)?(?:、|は、)?(?:委員長報告|原案)のとおり', between)[0], 'title_from_ask': (n, no) not in titles, 'vote': vote, 'decl': re.sub(r'^[^起]{0,14}議長', '', decl), 'result_orig': re.sub(r'^本案は', '', res), 'pos': m.start()})
    amend = re.compile(r'修正案[^。]{0,30}?採決いたします。(?:お諮りします。)?[^。]{0,30}?賛成の方は起立を?(?:お)?願い(?:ます|いたします|します)。\(([^()]*)\)(?:[^()]{0,14}議長)?(起立[^。]{0,8}。)したがって、修正案は(否決|可決)されました。'
                       r'次に、原案について採決いたします。(?:お諮りします。)?原案について[^。]{0,20}?賛成の方は起立を?(?:お)?願い(?:ます|いたします|します)。\(([^()]*)\)(?:[^()]{0,14}議長)?(起立[^。]{0,8}。)(?:したがって|よって)、([^。]{1,80}?)' + END + '。')
    for m in amend.finditer(txt):
        prev = [t for t in tpos if t[0] < m.start()]
        if not prev:
            continue
        _, n, no, title = prev[-1]
        v1, d1, r1, v2, d2, res = m.groups()
        items.append({'no': no, 'title': title, 'vote': f'修正案：{v1} {d1}（{r1}）／原案：{v2}', 'decl': d2, 'result_orig': re.sub(r'^本案は', '', res), 'pos': m.start(), 'amend': True})
    items.sort(key=lambda x: x['pos'])
    return items, txt


def result_word(r):
    for w in ('不採択', '採択', '不承認', '承認', '不同意', '同意', '認定', '否決', '可決'):
        if w in r:
            return w
    return r


def main():
    man = {}
    for l in open(os.path.join(BASE, 'manifest.tsv'), encoding='utf-8').read().splitlines():
        c = l.split('\t')
        man[c[3]] = c
    sess, problems = {}, []
    for f in sorted(os.listdir(os.path.join(BASE, 'pdf'))):
        path = os.path.join(BASE, 'pdf', f)
        try:
            lines = read(path)
        except Exception as e:
            problems.append(f'{f}：読めず {e}')
            continue
        label, date, head = head_info(lines)
        if label and label.endswith('臨時会') and date:
            label = date + '臨時会'
        if not label:
            problems.append(f'{f}：表紙の会期名が読めず（{head[:60]!r}）')
            continue
        items, txt = parse(lines)
        raw = open(path, 'rb').read()
        c = man.get(f, ['', '', '', f, ''])
        s = sess.setdefault(label, {'label': label, 'files': [], 'items': [], 'roster': {}})
        s['files'].append({'file': f, 'sha256': hashlib.sha256(raw).hexdigest(), 'page_url': c[1], 'url': c[2], 'date': date})
        for r in roster(head):
            if r[2] == 'present':
                s['roster'].setdefault(r[0], r[1])
        for it in items:
            it['date'] = date
            s['items'].append(it)
        n_hint = len(re.findall(r'賛成の方は起立', txt)) - len(re.findall(r'討論.{0,3}賛成の方は起立', txt))
        if n_hint != len(items):
            problems.append(f'{label} {f}：起立の問い {n_hint} 件に対し読めたのは {len(items)} 件')
            s.setdefault('unread', []).append(f'会議録の起立の問い {n_hint} 件のうち {len(items)} 件を読んだ（残りは修正案・再議・一括採決など形が違う採決で、この取り込みでは読んでいない）')
    sessions = []
    for label, s in sess.items():
        m = re.match(r'(令和|平成)(\d+|元)年', label)
        n = 1 if m.group(2) == '元' else int(m.group(2))
        year = (2018 + n) if m.group(1) == '令和' else (1988 + n)
        items = []
        for it in s['items']:
            items.append({'no': it['no'], 'title': it['title'], 'date': it['date'], 'result_orig': result_word(it['result_orig']),
                          'tally_orig': ((it['vote'] or '').strip() + ' ' + it['decl']).strip(), 'check': ('修正案が出され、修正案の採決のあとに原案を採決した（tally_orig に両方の記録）' if it.get('amend') else None)})
        src = s['files'][0]
        sessions.append({'label': label, 'year': year,
                         'source': {'file': ', '.join(x['file'] for x in s['files']), 'format': 'text-pdf-minutes', 'sha256': src['sha256'],
                                    'kind': '紀北町議会の会議録（採決の日のPDF）の本会議の採決の記録', 'fetched_at': '2026-12-07',
                                    'page_url': src['page_url'], 'url': src['url']},
                         'members': [], 'notes': s.get('unread', []), 'items': items})
    sessions.sort(key=lambda x: x['label'])
    d = {'area_code': '245437', 'council': '紀北町議会', 'schema': 'giketsu-v0-draft',
         'granularity': '議案×議決結果のみ（議員別の賛否なし）', 'roster_verified': None,
         'legend_note': '紀北町議会の会議録（各会期の採決の日のPDF）にある本会議の採決の記録（「委員長報告のとおり決定することに賛成の方は起立を願います」「起立全員です／起立多数です」「したがって、本案は…可決することに決定いたしました」）から作った。議員別の賛否は会議録に名前が出ないため付けていない。tally_orig は起立の記録と議長の宣告。',
         'sessions': sessions}
    json.dump(d, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    open(OUT, 'a', encoding='utf-8').write('\n')
    print(len(sessions), '会期', sum(len(s['items']) for s in sessions), '件')
    for p in problems:
        print(p)
    from collections import Counter
    print(Counter(i['result_orig'] for s in sessions for i in s['items']).most_common(12))
    print(Counter(i['tally_orig'] for s in sessions for i in s['items']).most_common(12))


if __name__ == '__main__':
    main()
