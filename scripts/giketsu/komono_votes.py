"""菰野町（243418）：広報こものの賛否表（画像の誌面）を目で読んで書き写したものを、議決結果の会期に付ける（2026-12-07）。
前提：先に `python -X utf8 -I scripts/giketsu/komono_build.py` で会期を作ってある（再実行すると賛否は消えるので、この順で実行する）。
書き写した表（各号の2ページ目）：広報こもの 第193号（令和8年第3回定例会）／第180号（令和5年第3回定例会）／第175号（令和4年第2回定例会）。
 - 議席番号は誌面に無い。seat は表の議員名の並び（誌面の左から）の通し番号。最後は議長（採決に加わらない。記号「−」）。
 - 凡例：○賛成、×反対、△退席、欠は欠席。
 - 他の号に表があるかは、2ページ目以外は確認していない。
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PATH = os.path.join(ROOT, 'data', 'giketsu', '24', '243418.json')
STD = {'○': '賛成', '×': '反対', '△': '退席', '欠': '欠席'}
TABLES = [
    {'label': '令和8年第3回定例会', 'src': '広報こもの 第193号（令和8年10月30日発行）p2「議案等に対する議員の賛否」',
     'members': ['伊藤敦', '鈴木かがり', '山崎美智子', '山岡和男', '柴田孝之', '羽間透', '加藤大輝', '諸岡雅樹', '矢田富男', '内田親根', '稲垣啓二', '福田雅文', '大橋克哉', '横山円吉', '土井美穂子', '中山文夫', '廣田直己'],
     'chair': '藤田賢吾',
     'rows': {'議案第68号': '○○○○×○○○○○○○○○○○○'}},
    {'label': '令和5年第3回定例会', 'src': '広報こもの 第180号（令和5年10月31日発行）p2「議案等に対する議員の賛否」',
     'members': ['石田昌宏', '大橋克哉', '伊藤敦', '横山円吉', '稲垣啓二', '廣田直己', '藤田賢吾', '千賀優子', '内田親根', '近藤信弘', '加藤大輝', '諸岡雅樹', '福田雅文', '中山文夫', '加藤昌行', '中川哲雄', '矢田富男'],
     'chair': '益田和代',
     'rows': {'議案第67号': '△' + '○' * 16,
              '請願第1号': '×' * 7 + '○' * 3 + '×' * 4 + '○' * 3,
              '請願第2号': '×' * 7 + '○' * 3 + '×' * 4 + '○' * 3,
              '請願第3号': '×○×' + '○' * 14,
              '発議第2号': '×○×' + '○' * 14}},
    {'label': '令和4年第2回定例会', 'src': '広報こもの 第175号（令和4年8月2日発行）p2「議案等に対する議員の賛否」',
     'members': ['矢田富男', '近藤信弘', '横山円吉', '藤田賢吾', '廣田直己', '稲垣啓二', '福田雅文', '千賀優子', '伊藤敦', '内田親根', '益田和代', '伊藤雅慶', '諸岡雅樹', '加藤大輝', '加藤昌行', '中川哲雄'],
     'chair': '中山文夫',
     'rows': {'請願第2号': '○' * 8 + '△' + '○' * 7}},
]


def main():
    d = json.load(open(PATH, encoding='utf-8'))
    for tb in TABLES:
        s = next(x for x in d['sessions'] if x['label'] == tb['label'])
        names = tb['members'] + [tb['chair']]
        s['members'] = [{'seat': i + 1, 'name': n, 'group': None, 'vacant': False} for i, n in enumerate(names)]
        s['chair_seats'] = [len(names)]
        s['source']['votes_source'] = {'kind': tb['src'], 'format': 'image-transcribed', 'fetched_at': '2026-12-07', 'page_url': None, 'url': None}
        nm = len(tb['members'])
        for no, sym in tb['rows'].items():
            it = next(i for i in s['items'] if i['no'] == no)
            assert len(sym) == nm, (tb['label'], no, len(sym), nm)
            votes = {str(i + 1): {'orig': c, 'std': STD[c]} for i, c in enumerate(sym)}
            votes[str(nm + 1)] = {'orig': '−', 'std': '議長'}
            it['votes'] = votes
            cnt = {}
            for v in votes.values():
                cnt[v['std']] = cnt.get(v['std'], 0) + 1
            it['counts'] = cnt
            print(tb['label'], no, it['result_orig'], cnt)
        s['notes'].append(f'議員別の賛否は{tb["src"]}を目で読んで書き写した（議席番号は誌面に無く、seat は表の議員名の並びの通し番号）。議長（{tb["chair"]}）は採決に加わらない。')
    d['legend_note'] = d['legend_note'].replace('（広報こもののページにある賛否表を読んだ会期だけ付けた）', '（広報こものの「議案等に対する議員の賛否」の表がある3会期＝令和4年第2回・令和5年第3回・令和8年第3回定例会は、その表を目で読んで付けた）')
    json.dump(d, open(PATH, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    open(PATH, 'a', encoding='utf-8').write('\n')


if __name__ == '__main__':
    main()
