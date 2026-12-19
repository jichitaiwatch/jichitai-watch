"""北名古屋市議会（232343）：年ごとの「議案・請願とその審議結果」のページ（HTML）から、議案×議決結果を取り込む（2026-12-04）。
議員別・会派別の賛否は資料に無い。
資料：https://www.city.kitanagoya.lg.jp/gikai/kekka/1005493/index.html の年ごとのページ（調査用の UA で取得。`_ai-out/giketsu-batch/aichi/232343/`）。
会期名は表の caption（または直前の h2）の「第4回定例会(11月30日)」の「第4回定例会」に、ページの題の年（「令和8年」）を付けた。
議決日・議決結果が空の議案（会期の途中で、まだ議決していない）は入れない（件数を notes に書く）。
使い方（リポジトリ直下）: python -X utf8 -I scripts\\giketsu\\kitanagoya_build.py
"""
import glob
import hashlib
import html
import json
import os
import re
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE = os.path.join(ROOT, '_ai-out', 'giketsu-batch', 'aichi', '232343')
OUT = os.path.join(ROOT, 'data', 'giketsu', '23', '232343.json')


def tx(s):
    return re.sub(r'\s+', '', html.unescape(re.sub(r'<[^>]+>', '', s or '')))


def year_of(y):
    m = re.match(r'(平成|令和)(\d+|元)', y)
    return (1988 if m.group(1) == '平成' else 2018) + (1 if m.group(2) == '元' else int(m.group(2)))


def main():
    man = {l.split('\t')[1]: l.split('\t') for l in open(os.path.join(BASE, 'manifest.tsv'), encoding='utf-8').read().splitlines()}
    sessions, report = [], []
    for f in sorted(glob.glob(os.path.join(BASE, 'pages', '*.html'))):
        fn = os.path.basename(f)
        h = open(f, encoding='utf-8').read()
        title = tx(re.search(r'<h1[^>]*>(.*?)</h1>', h, re.S).group(1))
        yname = re.match(r'(.+?)年', title).group(1)          # 「令和8」「令和元(平成31)」
        year = year_of(yname.split('(')[-1] if yname.startswith('令和元') else yname)
        cur, by = None, {}
        orphan = {'period': '', 'items': [], 'pending': 0}
        for m in re.finditer(r'<h2[^>]*>(.*?)</h2>|<table.*?</table>', h, re.S):
            if m.group(1) is not None:
                t = tx(m.group(1))
                if re.match(r'第\d+回(定例会|臨時会)', t):
                    cur = t
                continue
            tb = m.group(0)
            cap = re.search(r'<caption[^>]*>(.*?)</caption>', tb, re.S)
            if cap and re.match(r'第\d+回(定例会|臨時会)', tx(cap.group(1))):
                cur = tx(cap.group(1))
            trs = re.findall(r'<tr.*?</tr>', tb, re.S)
            head = [tx(c) for c in re.findall(r'<t[hd][^>]*>(.*?)</t[hd]>', trs[0], re.S)]
            if head[-1] != '議決結果':
                report.append(f'表の形が違う\t{fn}\t{head}')
                continue
            if cur:
                ses = re.match(r'(第\d+回(?:定例会|臨時会))(.*)', cur)
                s = by.setdefault(ses.group(1), {'period': ses.group(2), 'items': [], 'pending': 0})
            else:
                s = orphan          # 会期名の見出しより前にある表（平成29年の請願）。あとで議決日で会期に入れる
            for tr in trs[1:]:
                c = [tx(x) for x in re.findall(r'<t[hd][^>]*>(.*?)</t[hd]>', tr, re.S)]
                if len(c) != len(head):
                    report.append(f'列の数が違う行\t{fn}\t{c[:2]}')
                    continue
                no = unicodedata.normalize('NFKC', re.sub(r'（PDF[^）]*）|\(PDF[^)]*\)', '', c[0]))
                if not c[3] and not c[5]:
                    s['pending'] += 1
                    continue
                items = {'no': no, 'title': c[1], 'date': c[3] or None, 'committee': None if c[4] in ('', '－', '-') else c[4],
                         'result_orig': c[5] or None, 'check': None if c[5] else '議決結果の欄が空'}
                s['items'].append(items)
        for it in orphan['items']:
            md = lambda x: tuple(map(int, re.findall(r'\d+', x)))
            hit = [k for k, s in by.items() if re.fullmatch(r'\(\d+月\d+日～\d+月\d+日\)', s['period'])
                   and md(s['period'][1:].split('～')[0]) <= md(it['date']) <= md(s['period'].split('～')[1])]
            if it['date'] and len(hit) == 1:
                it['check'] = f'ページで会期名の見出しより前にある表。議決日（{it["date"]}）が会期の期間に入る {hit[0]} に入れた'
                by[hit[0]]['items'].append(it)
            else:
                report.append(f'会期を決められない表の行	{fn}	{it["no"]}')
        for k, s in by.items():
            if not s['items']:
                report.append(f'議決済みの議案が無い会期\t{yname}年{k}\t{fn}')
                continue
            notes = [f'会期の期間（資料の字）：{s["period"]}'] + ([f'議決前の議案{s["pending"]}件は入れていない（{man[fn][0]} の時点）'] if s['pending'] else [])
            sessions.append({'label': f'{yname}年{k}', 'year': year,
                             'source': {'file': fn, 'format': 'html-table', 'sha256': hashlib.sha256(open(f, 'rb').read()).hexdigest(),
                                        'kind': '市公表「議案・請願とその審議結果」（年ごとのページ。議案番号・件名・上程日・議決日・付託委員会・議決結果）',
                                        'fetched_at': '2026-12-04', 'page_url': man[fn][0], 'url': man[fn][0]},
                             'members': [], 'notes': notes, 'items': s['items']})
    key = lambda s: (s['year'], int(re.search(r'第(\d+)回', s['label']).group(1)))
    sessions.sort(key=key, reverse=True)
    data = {'area_code': '232343', 'council': '北名古屋市議会', 'schema': 'giketsu-v0-draft',
            'granularity': '議案×議決結果のみ（議員別の賛否なし）', 'roster_verified': None,
            'legend_note': '市公表の年ごとのページ「議案・請願とその審議結果」（議案番号・件名・上程日・議決日・付託委員会・議決結果）。議員別・会派別の賛否は資料に無い。ページの注記「個人の住所・生年月日が含まれる議案は、原則として掲載していません」。',
            'sessions': sessions}
    open(OUT, 'w', encoding='utf-8').write(json.dumps(data, ensure_ascii=False, indent=1) + '\n')
    print('会期', len(sessions), '議案', sum(len(s['items']) for s in sessions), sessions[-1]['label'], '〜', sessions[0]['label'])
    print('\n'.join(report))


if __name__ == '__main__':
    main()
