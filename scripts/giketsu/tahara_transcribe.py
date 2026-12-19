"""田原市議会（232319）：tahara_build.py が読めなかった議会だより5本の表を、画像で読んで書き写した分を足す（2026-12-13）。

5本は、文字の層が無いか、表が tahara_build の型に合わない。既にある会期は変えない（同じ資料の sha256 があれば足さない）。
件名・結果は、同じ会期の「会議の結果」PDF（kekka）に同じ番号の行があれば、tahara_build と同じ扱いで件名を置き換える。
使い方（リポジトリ直下）: python -X utf8 -I scripts\\giketsu\\tahara_transcribe.py
"""
import hashlib
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'giketsu'))
import tahara_build as tb  # noqa: E402

BASE = os.path.join(ROOT, '_ai-out', 'am-new-input', '232319', 'base')
NEW = os.path.join(ROOT, '_ai-out', 'am-new-20261212-grok', '232319')
OUT = os.path.join(ROOT, 'data', 'giketsu', '23', '232319.json')
tb.BASE, tb.PDF = BASE, os.path.join(BASE, 'pdf')
PDF_URL = 'https://www2.city.tahara.aichi.jp/gikai/katsudou/2/pdf/'

H27 = ['中神靖典', '仲谷政弘', '渡会清継', '赤尾昌昭', '河邉正男', '廣中清介', '森下田嘉治', '岡本禎稔', '平松昭徳', '杉浦文平',
       '小川貴夫', '大竹正章', '長神隆士', '荒木茂', '彦坂久伸', '辻史子', '古川美栄']
H28 = H27 + ['太田由紀夫']
R8 = ['小川金一', '内藤浩', '村上誠', '辻史子', '柳元浩幸', '山上勝由', '真野尚功', '古川美栄', '中神靖典', '鈴木和基', '小川貴夫',
      '中村健太郎', '岡本重明', '古川幸宏', '中野哲伸', '平松昭徳', '内藤喜久枝', '岡本禎稔']
STD = {'○': '賛成', '×': '反対', '退': '退席'}


def marks(n, against=(), other=None):
    """○を並べ、反対の席番号は×、other={席: (記号, 区分)} はその記号にする。"""
    v = {str(i): {'orig': '○', 'std': '賛成'} for i in range(1, n + 1)}
    for s in against:
        v[str(s)] = {'orig': '×', 'std': '反対'}
    for s, (o, std) in (other or {}).items():
        v[str(s)] = {'orig': o, 'std': std}
    return v


def item(no, title, res, votes, yes, no_):
    c = tb.counts(votes)
    assert (c.get('賛成', 0), c.get('反対', 0)) == (yes, no_), (no, title, c, yes, no_)
    return {'no': no, 'title': title, 'result_orig': res, 'check': None, 'counts': c, 'votes': votes}


def ka(no, title, against=()):
    n = 17 - len(against)
    return item(no, title, f'可決（賛{n}・否{len(against)}）', marks(17, against), n, len(against))


def sessions():
    a = []
    a.append(('H27_3giinbetu.pdf', '平成27年第3回定例会', 2015, H27, [], [
        ka('議案第57号', '個人情報保護条例の一部改正', (5,)),
        ka('議案第58号', '市税条例の一部改正', (5,)),
        ka('議案第59号', '使用料及び手数料条例の一部改正', (5,)),
        ka('議案第70号', '議会の議員その他非常勤職員の公務災害補償等に関する条例の一部改正'),
        ka('議案第60号', '平成27年度一般会計補正予算（第2号）'),
        ka('議案第71号', '平成27年度一般会計補正予算（第3号）'),
        ka('議案第61号', '平成27年度介護保険特別会計補正予算（第2号）'),
        ka('', '定数改善計画の早期策定・実施と義務教育費国庫負担制度の堅持及び拡充を求める意見書'),
        ka('', '安全保障関連法案の慎重審議を求める意見書'),
    ], []))
    a.append(('H27_4giinbetu.pdf', '平成27年第4回定例会', 2015, H27, [], [
        ka('議案第73号', '行政手続における特定の個人を識別するための番号の利用に関する条例', (5,)),
        ka('議案第74号', '特別用途地区建築条例'),
        ka('議案第75号', '部設置条例の一部改正', (4, 5, 15)),
        ka('議案第76号', '職員の勤務時間、休暇等に関する条例等の一部改正'),
        ka('議案第77号', '市税条例等の一部改正'),
        ka('議案第78号', '市立学校設置条例の一部改正'),
        ka('議案第79号', '市民館の設置及び管理に関する条例の一部改正'),
        ka('議案第80号', '市民協働まちづくり条例の一部改正'),
        ka('議案第82号', '平成27年度一般会計補正予算（第4号）'),
        ka('議案第83号', '平成27年度公共下水道事業特別会計補正予算（第1号）'),
        item('議案第72号', '固定資産評価審査委員会委員の選任', '同意（賛17・否0）', marks(17), 17, 0),
        ka('議案第81号', '公共下水道田原浄化センターの建設工事委託に関する協定の変更について'),
    ], ['資料の注記「議長は議決には加わりません」。表に議長の列は無い']))
    chair18 = {18: ('ー', '議長')}
    a.append(('H28_3giinbetu.pdf', '平成28年第3回定例会', 2016, H28, [18], [
        item(no, t, '認定（16：1）', marks(18, (5,), chair18), 16, 1) for no, t in (
            ('議案第76号', '平成27年度歳入歳出決算認定 一般会計'),
            ('議案第77号', '平成27年度歳入歳出決算認定 国民健康保険特別会計'),
            ('議案第81号', '平成27年度歳入歳出決算認定 介護保険特別会計'))
    ], ['凡例「－…議長は議決に加わらない」により、「－」を議長とした']))
    a.append(('R08_080127_sanpi.pdf', '令和8年第1回臨時会', 2026, R8, [18], [
        item('議案第5号', '令和7年度田原市一般会計補正予算（第6号）', '可決（11：6）',
             marks(18, (1, 6, 7, 11, 14, 17), {18: ('ー', '議長')}), 11, 6),
    ], ['凡例「－…議長は議決に加わらない」により、「－」を議長とした',
        '表の上の注記は「議案第5号」。同じページの討論の見出しは「議案No.6」と書いているが、表の字を使った']))
    a.append(('R08_080629_sanpi.pdf', '令和8年第2回定例会', 2026, R8, [18], [
        item('決議案第1号', '小川貴夫議員に対する問責決議', '可決（11：4）',
             marks(18, (1, 7, 14, 17), {6: ('退', '退席'), 11: ('ー', '除斥'), 18: ('ー', '議長')}), 11, 4),
    ], ['凡例「－…議長、小川貴夫議員は議決に加わらない」「退…採決時、退席していた議員」。小川貴夫議員の「－」は除斥とした']))
    return a


def main():
    d = json.load(open(OUT, encoding='utf-8'))
    have = {s['source']['sha256'] for s in d['sessions']}
    kekka = {}
    for head, sess, k, fn, _h, _t in tb.index_rows():
        kekka[fn] = k
    add = 0
    for fn, label, year, names, chair, items, notes in sessions():
        sha = hashlib.sha256(open(os.path.join(NEW, fn), 'rb').read()).hexdigest()
        if sha in have:
            continue
        k = kekka.get(fn)
        kt = tb.kekka_titles(k)
        for it in items:
            if it['no'] in kt and kt[it['no']][0]:
                it['title_dayori'], it['title'] = it['title'], kt[it['no']][0]
        d['sessions'].append({
            'label': label, 'year': year,
            'source': {'file': fn, 'format': 'cell-pdf-table', 'sha256': sha,
                       'kind': '議会だよりの「賛否が分かれた議案」「審議結果」（市のサイトのPDF）', 'fetched_at': '2026-12-12',
                       'page_url': tb.INDEX, 'url': PDF_URL + fn, 'kekka_file': k},
            'chair_seats': chair, 'notes': notes + ['表は画像で読んで書き写した（2026-12-13）。賛成・反対の数は資料に刷られた数と一致することを確かめた'],
            'members': [{'seat': i, 'name': n, 'group': None, 'vacant': False} for i, n in enumerate(names, 1)],
            'items': items,
        })
        add += 1
        print(label, len(items), '件', 'kekka:', k, '件名置換', sum('title_dayori' in i for i in items))
    import re
    d['sessions'].sort(key=lambda s: (s['year'], int(re.search(r'第(\d+)回', s['label']).group(1)), '臨時' in s['label']))
    open(OUT, 'w', encoding='utf-8', newline='\n').write(json.dumps(d, ensure_ascii=False, indent=1) + '\n')
    print('足した会期', add, '→', len(d['sessions']))


main()
