"""名古屋市会：市会だより（Web版）の「提出案件／提出議案の賛否」のページの manifest に会期名を付ける。

ページは市会だよりの「年度」の索引（令和8年度 市会だより など）の下にある。年は索引の年度、月はページの題（「6月定例会」など）から取る。
2月定例会の号は翌年度（5月ごろ）の索引に載るので、年度の数字＝会期の年になる（令和8年度の索引の「2月定例会」＝令和8年2月）。
題に会期の月が無いページ（第171・176・196・201号）は、会期名を付けず号の番号だけを書く（推定しない・D-25）。

入力: _ai-out/giketsu-batch/aichi/231002/html/manifest.tsv（label / url / file / sha256 / size。取得は調査用の UA）
出力: _ai-out/giketsu-batch/aichi/231002/manifest_s.tsv（label / page_url / url / file / sha256 / size）
使い方（リポジトリ直下）: python -X utf8 -I scripts\\giketsu\\manifest_nagoya.py
"""
import os
import re

BASE = os.path.join('_ai-out', 'giketsu-batch', 'aichi', '231002')
FY = {'1051058': '令和8年', '1034675': '令和7年', '1031000': '令和6年', '1031060': '令和5年', '1031136': '令和4年',
      '1031214': '令和3年', '1031285': '令和2年', '1031347': '令和元年', '1031404': '平成30年', '1031461': '平成29年',
      '1031520': '平成28年'}

out = []
for l in open(os.path.join(BASE, 'html', 'manifest.tsv'), encoding='utf-8'):
    lab, url, fn, sha, size = l.rstrip('\n').split('\t')
    era = next((FY[p] for p in url.split('/') if p in FY), None)
    no = re.search(r'第(\d+)号', lab).group(1)
    mm = re.search(r'(\d+)月(定例会|臨時会)', lab)
    if not era:
        print('年度の索引が分からない', lab, url)
        continue
    if mm:
        label = f'{era}{mm.group(0)}（市会だより第{no}号）'
    else:
        label = f'{era}（市会だより第{no}号。ページの題に会期名が無い）'
    if '市長提出議案の賛否について' in lab:
        label += '・市長提出議案の賛否について'
    out.append('\t'.join([label, url, url, fn, sha, size]))
    print(label)
open(os.path.join(BASE, 'manifest_s.tsv'), 'w', encoding='utf-8').write('\n'.join(out) + '\n')
