"""川越町（243442）：議会だよりの「議案のあらまし（賛否が分かれた案件）」の表を目で読んで書き写したものを、議決結果の会期に付ける（2026-12-09）。
前提：先に `python -X utf8 -I scripts/giketsu/result_pdf_build.py 243442` で会期を作ってある（再実行すると賛否は消えるので、この順で実行する）。
書き写した表（議会だより No.168〜190 の23号をすべて確認し、「賛否が分かれた案件」の表があったのは次の4号）：
  No.168（令和3年5月21日発行）PDF 4枚目（誌面p6）  令和3年第1回定例会  議案第8号
  No.169（令和3年8月1日発行）  PDF 2枚目（誌面p3）  令和3年第2回定例会  議案第34号
  No.179（令和6年2月1日発行）  PDF 2枚目（誌面p3）  令和5年第4回定例会  議案第66号
  No.184（令和7年5月23日発行） PDF 4枚目（誌面p6）  令和7年第1回定例会  議案第33号
 - 表の記号は PDF の文字の層から読めない（文字の対応表が無いフォント）ため、画像にして目で読んだ。
 - 議席番号は誌面に無い。seat は表の議員名の並び（誌面の左から）の通し番号。最後は議長（寺本清春・採決に加わらない。記号「※」）。
 - 凡例：○賛成、●反対、※議長のため採決に加わらない、欠席（誌面に「欠席」と書かれた欄）。
 - 表に載るのは「賛否が分かれた案件」だけ。「全会一致」の案件には議員別の表が無く、議員別の欄は付けない（全員賛成とは推定しない）。
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PATH = os.path.join(ROOT, 'data', 'giketsu', '24', '243442.json')
STD = {'○': '賛成', '●': '反対', '欠': '欠席'}
BASE = 'https://www.town.kawagoe.mie.jp/_res/projects/default_project/_page_/001/002/'
TABLES = [
    {'label': '令和3年第1回定例会',
     'src': '川越町議会だより No.168（令和3年5月21日発行）PDF4枚目（誌面p6）「議案のあらまし（賛否が分かれた案件）・議決結果」',
     'page_url': 'https://www.town.kawagoe.mie.jp/gyousei/gikai/1002259/1002260.html', 'url': BASE + '260/168.pdf',
     'members': ['早川茂樹', '早川光男', '杉本雅照', '森英郎', '片山庄平', '松岡正敬', '寺本由美', '栁川平和', '伊藤勝也', '安藤邦晃', '山下裕矢'],
     'chair': '寺本清春',
     'rows': {'議案第8号': '○' * 7 + '●' + '○' * 3}},
    {'label': '令和3年第2回定例会',
     'src': '川越町議会だより No.169（令和3年8月1日発行）PDF2枚目（誌面p3）「議案のあらまし（賛否が分かれた案件）・議決結果」',
     'page_url': 'https://www.town.kawagoe.mie.jp/gyousei/gikai/1002259/1002260.html', 'url': BASE + '260/169.pdf',
     'members': ['早川茂樹', '早川光男', '杉本雅照', '森英郎', '片山庄平', '松岡正敬', '寺本由美', '栁川平和', '伊藤勝也', '安藤邦晃', '山下裕矢'],
     'chair': '寺本清春',
     'rows': {'議案第34号': '○欠' + '○' * 5 + '●' + '○' * 3}},
    {'label': '令和5年第4回定例会',
     'src': '川越町議会だより No.179（令和6年2月1日発行）PDF2枚目（誌面p3）「議案のあらまし（賛否が分かれた案件）・議決結果」',
     'page_url': 'https://www.town.kawagoe.mie.jp/gyousei/gikai/1002259/1002260.html', 'url': BASE + '260/179.pdf',
     'members': ['稲塚利夫', '森本惠幸', '早川茂樹', '杉本雅照', '森英郎', '片山庄平', '松岡正敬', '寺本由美', '栁川平和', '安藤邦晃', '山下裕矢'],
     'chair': '寺本清春',
     'rows': {'議案第66号': '○' * 8 + '●' + '○' * 2}},
    {'label': '令和7年第1回定例会',
     'src': '川越町議会だより No.184（令和7年5月23日発行）PDF4枚目（誌面p6）「議案のあらまし（賛否が分かれた案件）」',
     'page_url': 'https://www.town.kawagoe.mie.jp/gyousei/gikai/1002259/1002832.html', 'url': BASE + '832/184-2.pdf',
     'members': ['稲塚利夫', '森本惠幸', '早川茂樹', '杉本雅照', '片山庄平', '松岡正敬', '寺本由美', '栁川平和', '安藤邦晃', '森英郎'],
     'chair': '寺本清春',
     'rows': {'議案第33号': '●' + '○' * 6 + '●' + '○' * 2}},
]


def main():
    d = json.load(open(PATH, encoding='utf-8'))
    for tb in TABLES:
        s = next(x for x in d['sessions'] if x['label'] == tb['label'])
        names = tb['members'] + [tb['chair']]
        s['members'] = [{'seat': i + 1, 'name': n, 'group': None, 'vacant': False} for i, n in enumerate(names)]
        s['chair_seats'] = [len(names)]
        s['source']['votes_source'] = {'kind': tb['src'], 'format': 'image-transcribed', 'fetched_at': '2026-12-09',
                                       'page_url': tb['page_url'], 'url': tb['url']}
        nm = len(tb['members'])
        for no, sym in tb['rows'].items():
            it = next(i for i in s['items'] if i['no'] == no)
            assert len(sym) == nm, (tb['label'], no, len(sym), nm)
            votes = {str(i + 1): {'orig': ('欠席' if c == '欠' else c), 'std': STD[c]} for i, c in enumerate(sym)}
            votes[str(nm + 1)] = {'orig': '※', 'std': '議長'}
            it['votes'] = votes
            cnt = {}
            for v in votes.values():
                cnt[v['std']] = cnt.get(v['std'], 0) + 1
            it['counts'] = cnt
            print(tb['label'], no, it['result_orig'], cnt)
        s['notes'].append(f'議員別の賛否は{tb["src"]}を目で読んで書き写した（議席番号は誌面に無く、seat は表の議員名の並びの通し番号）。議長（{tb["chair"]}）は採決に加わらない。表に載るのは賛否が分かれた案件だけで、他の案件に議員別の表は無い（全員賛成とは推定しない）。')
    d['legend_note'] = d['legend_note'].replace('別に取り込む）', '別に取り込む）').replace(
        '議員別・会派別の賛否はこの資料に無い（議員別の賛否は議会だよりの「賛否が分かれた案件」にあるが、別に取り込む）。',
        '議員別・会派別の賛否はこの資料に無い。議会だより（No.168〜190）の「議案のあらまし（賛否が分かれた案件）」の表がある4会期＝令和3年第1回・令和3年第2回・令和5年第4回・令和7年第1回定例会は、その表（文字として読めないため画像を目で読んだ）で、賛否が分かれた1議案ずつに議員別の賛否を付けた。')
    json.dump(d, open(PATH, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    open(PATH, 'a', encoding='utf-8').write('\n')


if __name__ == '__main__':
    main()
