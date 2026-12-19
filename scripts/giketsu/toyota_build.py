"""豊田市議会（232114）：「議決結果一覧」の会期ごとのページ（ポップアップの HTML）から、議案×議決結果を取り込む（2026-12-04）。
議員別の賛否は資料に無い。会派ごとの「賛成/反対」の人数（例「26/0」）は、岐阜県議会と同じ形の votes に入れる（字は orig に資料のまま・std は全員が同じ側のときだけ。議員ごとには分けない。group_votes.py）。
資料：https://www.toyota-shigikai.jp/result.html の「過去の議案」の会期ごとのリンク（調査用の UA で取得。`_ai-out/giketsu-batch/aichi/232114/`）。
会期名は索引の年（「令和8年」）とリンクの文字（「9月定例会」）。
議案番号の欄の数字だけの行（「9」）は、上の行の番号の語（「報告第」）に続く番号として「報告第9号」とした（資料の並びのまま）。「議案5」のように「第・号」の無い番号は「議案第5号」の形にそろえた。
議決結果・議決年月日の「〃」は上の行と同じ（資料の記号の意味のまま）として値を入れた。
使い方（リポジトリ直下）: python -X utf8 -I scripts\\giketsu\\toyota_build.py
"""
import hashlib
import html
import json
import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from group_votes import from_ratio  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE = os.path.join(ROOT, '_ai-out', 'giketsu-batch', 'aichi', '232114')
OUT = os.path.join(ROOT, 'data', 'giketsu', '23', '232114.json')


def tx(s):
    return re.sub(r'\s+', '', html.unescape(re.sub(r'<[^>]+>', '', s or '')))


def nf(s):
    return unicodedata.normalize('NFKC', s)


def year_of(y):
    m = re.match(r'(平成|令和)(\d+|元)', nf(y))
    return (1988 if m.group(1) == '平成' else 2018) + (1 if m.group(2) == '元' else int(m.group(2)))


def main():
    rows = [l.split('\t') for l in open(os.path.join(BASE, 'manifest.tsv'), encoding='utf-8').read().splitlines() if l]
    sessions, report = [], []
    for yr, kai, page, pop, fn, sha in rows:
        f = os.path.join(BASE, 'pages', fn)
        h = open(f, 'rb').read().decode('utf-8', 'ignore')
        tb = next(t for t in re.findall(r'<table[^>]*>.*?</table>', h, re.S) if '議決' in t)
        trs = re.findall(r'<tr.*?</tr>', tb, re.S)
        cells = [[tx(c) for c in re.findall(r'<td[^>]*>(.*?)</td>', tr, re.S)] for tr in trs]
        gnote = re.sub(r'^会派別賛否', '', cells[0][-1]) if len(cells[0]) > 5 else ''
        groups = cells[1] if len(cells[0]) > 5 else []          # 会派別賛否の欄がある形（見出し3行）。古い形は見出し1行
        body = cells[3:] if groups else cells[1:]
        items, prev, pfx = [], {}, ''
        for c in body:
            if len(c) < 5:
                report.append(f'列の数が足りない行\t{fn}\t{c[:2]}')
                continue
            no = nf(c[0]).replace(' ', '')
            m = re.match(r'^(\D*?)第?(\d+)号?$', no)
            ck = []
            if m and m.group(1):
                pfx = m.group(1)
                no = f'{pfx}第{m.group(2)}号'
            elif m and pfx:
                no = f'{pfx}第{m.group(2)}号'
            elif no:
                ck.append('番号に議案の種類の語が無い・形が違う（資料の字のまま）')
            res, date = nf(c[2]).replace(' ', ''), nf(c[3]).replace(' ', '')
            res = prev.get('res', '') if res == '〃' else res
            date = prev.get('date', '') if date == '〃' else date
            prev = {'res': res, 'date': date}
            gt = {g: v for g, v in zip(groups, c[5:]) if v}
            items.append({'no': no, 'title': c[1], 'date': date or None, 'committee': None if c[4] in ('―', '-', '－', '') else c[4],
                          'result_orig': res or None, 'votes': from_ratio(gt) if gt else None, 'check': '／'.join(ck) or None})
        label = f'{nf(yr)}{nf(kai)}'
        sessions.append({'label': label, 'year': year_of(yr),
                         'source': {'file': fn, 'format': 'html-table', 'sha256': sha,
                                    'kind': '市議会公表「議決結果一覧」の会期ごとのページ（議案番号・案件・議決結果・議決年月日・付託委員会・会派別賛否）',
                                    'fetched_at': '2026-12-04', 'page_url': page, 'url': pop},
                         'members': [], 'notes': ([f'会派別賛否の見出しの注記（資料の字）：{gnote}'] if gnote else []), 'items': items})
    sessions.sort(key=lambda s: (s['year'], int(re.search(r'(\d+)月', s['label'][4:]).group(1))), reverse=True)
    data = {'area_code': '232114', 'council': '豊田市議会', 'schema': 'giketsu-v0-draft',
            'granularity': '議案×会派（会派ごとの賛否。議員ごとの記録なし）。議決結果は資料の字のまま', 'roster_verified': None,
            'vote_object': '資料に明記なし（見出しは「会派別賛否」で、各欄は賛成人数/反対人数）。不採択の請願で自民クラブ・市民フォーラム・公明党が0/人数（反対）となっており、議決結果ではなく議案・請願そのものへの態度と読める',
            'legend_note': '市議会公表の「議決結果一覧」（会期ごとのページ）。議員個人の賛否は資料に無い。会派ごとの「賛成/反対」の人数（見出しは会派名と人数。例「自民クラブ26名」→「26/0」）を votes に入れた：全員が賛成なら std＝賛成・全員が反対なら std＝反対（orig は資料の字のまま）。議員ごとの賛否には分けていない。賛成・反対の対象は資料に明記が無い（vote_object）。「〃」は上の行と同じとして値を入れた。',
            'sessions': sessions}
    open(OUT, 'w', encoding='utf-8').write(json.dumps(data, ensure_ascii=False, indent=1) + '\n')
    print('会期', len(sessions), '議案', sum(len(s['items']) for s in sessions), sessions[-1]['label'], '〜', sessions[0]['label'])
    print('\n'.join(report))


if __name__ == '__main__':
    main()
