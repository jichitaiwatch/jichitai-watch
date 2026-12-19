"""南伊勢町議会（244724）：平成17〜25年の「審議結果」のHTMLページ（PDFでない会期）から議決結果を読む（2026-12-12）。
ページの形は2つ：①「【可決】議案第 7号 件名」の行（日付は「12月14日（水曜日）の審議結果」の見出し）
②表（番号・議案番号・件名・議決年月日・議決結果）。議案番号の無い行（選挙・推薦）は、PDF の会期と同じく取り込まない。
会期名は町の一覧のリンクの文字。ページの本文の回の番号が違うときは note に残す。議員別の賛否はページに無い。
入力：_ai-out/am-new-input/inventory.json　出力：_ai-out/am-new-input/244724/out_html.json（会期の一覧）
使い方（リポジトリ直下）: python -X utf8 -I scripts\\giketsu\\minamiise_html_build.py
"""
import html
import json
import os
import re
import unicodedata

KINDS = r'(?:議員提出議案|議案|同意|諮問|発議|発委|承認|認定|請願|陳情|報告|決議|意見書案|意見書|選挙)'
NO = re.compile(r'^' + KINDS + r'第\d+号$')
KIND = '町公表の年ごとの「審議結果」のページ（HTML）'


def nf(s):
    return unicodedata.normalize('NFKC', s)


def squash(s):
    return re.sub(r'\s+', '', nf(s))


def plain(s):
    return html.unescape(re.sub(r'<[^>]+>', '', s))


def lines_of(t):
    t = re.sub(r'<br[^>]*>|</(tr|p|h\d|li|div|table|caption)>', '\n', t)
    return [x.strip() for x in plain(t).split('\n') if x.strip()]


def read(t, year_label):
    t = re.sub(r'(?s)<(script|style|head)\b.*?</\1>', '', t)
    items, skipped, date = [], [], None
    for table in re.findall(r'(?is)<table.*?</table>', t):
        for tr in re.findall(r'(?is)<tr.*?</tr>', table):
            c = [re.sub(r'\s+', ' ', plain(x)).strip() for x in re.findall(r'(?is)<t[dh][^>]*>(.*?)</t[dh]>', tr)]
            k = next((i for i, x in enumerate(c) if NO.match(squash(x))), None)
            if k is None:
                continue
            rest = c[k + 1:]
            if len(rest) < 3:
                skipped.append(' | '.join(c))
                continue
            d = squash(rest[-2])
            if d and '年' not in d:
                d = year_label + d
            items.append({'no': squash(c[k]), 'title': nf(''.join(rest[:-2])).strip(), 'date': d or None,
                          'result_orig': squash(rest[-1]) or None, 'check': None if squash(rest[-1]) else '結果の欄が空'})
    if items:
        return items, skipped
    for line in lines_of(t):
        s = nf(line)
        h = re.search(r'((?:平成|令和)\d+年)?\s*(\d+月\d+日)(?:\s*\([^)]*\))?.*(?:審議結果|結果について)', s)
        if h and '【' not in s:
            date = (h.group(1) or year_label) + h.group(2)
        h = re.match(r'^((?:平成|令和)\d+年)\s*(\d+月\s*\d+日)\s*(?:\(.|に|$)', s)   # 「平成19年3月30日(金)に…開催されました」の行
        if h:
            date = h.group(1) + squash(h.group(2))
        m = re.match(r'^【\s*(.+?)\s*】\s*(.*)$', s)
        if not m:
            continue
        res, body = squash(m.group(1)), m.group(2).strip()
        n = re.match(r'^(' + KINDS + r'\s*第\s*\d+\s*号)\s*(.*)$', body)
        if not n:
            skipped.append(s)
            continue
        items.append({'no': squash(n.group(1)), 'title': n.group(2).strip(), 'date': date,
                      'result_orig': res, 'check': None})
    return items, skipped


def main():
    inv = json.load(open('_ai-out/am-new-input/inventory.json', encoding='utf-8'))
    out, report = [], []
    for o in inv:
        if o['area_code'] != '244724' or o['ftype'] != 'html':
            continue
        m = re.match(r'((?:平成|令和)(\d+)年)\s*(第\d+回).*?(定例会|臨時会)', nf(o['label']))
        label = m.group(1) + m.group(3) + m.group(4)
        year = int(m.group(2)) + (1988 if m.group(1).startswith('平成') else 2018)
        t = open(o['path'], 'rb').read().decode('utf-8', 'replace')
        items, skipped = read(t, m.group(1))
        fn = os.path.basename(o['path'])
        if not items:
            report.append(f'取り込まず：議決案件が読めない・無い\t{label}\t{fn}')
            continue
        notes = []
        body = ' '.join(lines_of(re.sub(r'(?s)<(script|style|head)\b.*?</\1>', '', t)))
        heads = {a + b for a, b in re.findall(r'(第\d+回)(?:南伊勢町)?(?:議会)?(定例会|臨時会)(?:議決案件|\s*審議\s*結果)', nf(body))}
        if heads and m.group(3) + m.group(4) not in heads:
            notes.append(f'会期名：町の一覧のリンクは「{label}」だが、ページの本文は「{"・".join(sorted(heads))}」。'
                         '資料どうしの食い違いで、会期名はリンクの文字のまま。')
        out.append({'label': label, 'year': year,
                    'source': {'file': fn, 'format': 'html', 'sha256': o['sha256'], 'kind': KIND,
                               'fetched_at': '2026-12-12', 'page_url': o['page_url'], 'url': o['url']},
                    'members': [], 'notes': notes, 'items': items})
        report.append(f'{label}\t{fn}\t{len(items)}件\t番号が無く除いた行 {len(skipped)}\t'
                      f'議決日なし {sum(1 for i in items if not i["date"])}\t{" ".join(notes)[:40]}')
    json.dump(out, open('_ai-out/am-new-input/244724/out_html.json', 'w', encoding='utf-8'), ensure_ascii=False)
    print('\n'.join(report))
    print('会期', len(out), '件', sum(len(s['items']) for s in out))
    for s in (out[0], out[10]):
        for i in s['items'][:3] + s['items'][-2:]:
            print(' ', i)


main()
