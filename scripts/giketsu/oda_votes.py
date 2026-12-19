"""大台町（244431）：広報おおだいの「各議員の賛否」の表（画像の誌面）を目で読んで書き写したものを、議決結果の会期に付ける（2026-12-07）。
前提：先に `python -X utf8 -I scripts/giketsu/result_pdf_build.py 244431` で議決結果の会期を作ってある（再実行すると賛否は消えるので、この順で実行する）。
書き写した表：令和8年11月号 p15（令和8年第3回定例会）／令和8年5月号 p10（令和8年第1回定例会）／令和8年2月号（後半）p15（令和7年第4回定例会）。
 - 議席番号は誌面に無い。seat は表の「議員名（議席順）」の左からの通し番号（1から）。
 - 「上記以外の全議案」の行は、表に載った議案を除く、その会期の議案・認定・承認・同意・諮問の全件に同じ記号を付ける（資料の文のとおり。請願・発議は含めない）。
 - 議長：表の最後の列（「議長」と縦書き、または斜線）。採決に加わらない（注記「議長は採決に加わらない」）。
 - 凡例：〇は賛成、×は反対、欠は欠席。
 - 表の下の「予算決算常任委員会」の賛否の表（令和7年第4回）は、本会議ではないので取り込まない。
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PATH = os.path.join(ROOT, 'data', 'giketsu', '24', '244431.json')
STD = {'○': '賛成', '×': '反対', '欠': '欠席'}
CATS = ('議案', '認定', '承認', '同意', '諮問')

TABLES = [
    {'label': '令和8年第3回定例会', 'src': '広報おおだい 令和8年11月号 p15「各議員の賛否 令和8年 第3回定例会」',
     'members': ['堀江洋子', '小野恵司', '坂東千晴', '米森清裕', '小林保男', '元坂正人', '宮田明彦', '細渕元彦', '前納太輔', '古家大輔'], 'chair': '岸良隆',
     'rows': {'議案第49号': '○○○○○○○欠○○', '議案第50号': '○○○○○○○欠○○', '議案第51号': '○○○○○○○欠○○', '議案第52号': '○○○○○○○欠○○',
              '議案第53号': '○○○○○○○欠○○', '議案第54号': '○○○○○○○欠○○', '議案第55号': '○○○○○○○欠○○'},
     'rest': '○○○○○○○○○○'},
    {'label': '令和8年第1回定例会', 'src': '広報おおだい 令和8年5月号 p10「各議員の賛否 令和8年 第1回定例会」',
     'members': ['堀江洋子', '小野恵司', '坂東千晴', '米森清裕', '小林保男', '元坂正人', '宮田明彦', '細渕元彦', '前納太輔', '古家大輔'], 'chair': '岸良隆',
     'rows': {'議案第29号': '○○○×○○○○○○'},
     'rest': '○○○○○○○○○○'},
    {'label': '令和7年第4回定例会', 'src': '広報おおだい 令和8年2月号（後半）p15「各議員の賛否 令和7年 第4回定例会」',
     'members': ['古田廣幸', '宮田明彦', '中道剛士', '岸良隆', '米森清裕', '古家大輔', '小野惠司', '元坂正人'], 'chair': '小林保男',
     'rows': {'議案第62号': '××○×○○○○', '議案第80号': '○○○○×○○○'},
     'rest': '○○○○○○○○'},
]


def main():
    d = json.load(open(PATH, encoding='utf-8'))
    out = []
    for tb in TABLES:
        s = next((x for x in d['sessions'] if x['label'] == tb['label']), None)
        if s is None:
            out.append(f'会期が無い：{tb["label"]}')
            continue
        names = tb['members'] + [tb['chair']]
        s['members'] = [{'seat': i + 1, 'name': n, 'group': None, 'vacant': False} for i, n in enumerate(names)]
        s['chair_seats'] = [len(names)]
        s['source']['votes_source'] = {'kind': tb['src'], 'format': 'image-transcribed', 'fetched_at': '2026-12-07', 'page_url': None, 'url': None}
        nm = len(tb['members'])
        listed = set(tb['rows'])
        n_votes = 0
        for it in s['items']:
            sym = tb['rows'].get(it['no'])
            rest = False
            if sym is None:
                if it['no'] in listed or not it['no'].startswith(CATS):
                    continue
                sym, rest = tb['rest'], True
            assert len(sym) == nm, (tb['label'], it['no'], sym)
            votes = {str(i + 1): {'orig': c, 'std': STD[c]} for i, c in enumerate(sym)}
            votes[str(nm + 1)] = {'orig': None, 'std': '議長'}
            it['votes'] = votes
            cnt = {}
            for v in votes.values():
                cnt[v['std']] = cnt.get(v['std'], 0) + 1
            it['counts'] = cnt
            if rest:
                it['votes_note'] = '表の「上記以外の全議案」の行（全員の記号が同じ）から付けた'
            n_votes += 1
        missing = [n for n in listed if not any(i['no'] == n for i in s['items'])]
        s['notes'] = [n for n in s['notes'] if not n.startswith('議員別の賛否は広報おおだい')] + [
            f'議員別の賛否は{tb["src"]}を目で読んで書き写した（議席番号は誌面に無く、seat は表の左からの通し番号）。「上記以外の全議案」の行は、表に載った議案を除く議案・認定・承認・同意・諮問の全件に付けた（請願・発議は含めない）。議長（{tb["chair"]}）は採決に加わらない。']
        out.append(f'{tb["label"]}：賛否を付けた議案 {n_votes}／会期の議案 {len(s["items"])}／表にあって結果PDFに無い {missing}')
    d['legend_note'] = d['legend_note'].replace('（広報おおだいの「各議員の賛否」の表がある会期は、その表から付ける）', '（広報おおだいの「各議員の賛否」の表がある3会期＝令和7年第4回・令和8年第1回・第3回定例会は、その表を目で読んで付けた）')
    json.dump(d, open(PATH, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    open(PATH, 'a', encoding='utf-8').write('\n')
    print('\n'.join(out))


if __name__ == '__main__':
    main()
