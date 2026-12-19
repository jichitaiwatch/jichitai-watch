"""高山市（212032）の「ぎかいだより」のうち、文字として読めない表を、ページ画像から書き写して足す（2026-12-13）。

  - 第4・13・14・59号：表が画像または字形の番号だけで、文字として取り出せない。
    第21号：番号の間に字形の番号が混じり、takayama_text_build.py では取り込めなかった。
  - 扱いは takayama_text_build.py に合わせる。件名・結果は誌面の字（同じく NFKC にして空白を除く）。
    賛否の表は「その行で多い記号」と「違う記号の議員」で持つ。「〃」は上の欄の記号に置き換えた。
    凡例は号ごとの脚注（第4・21・59号は ○賛成 ●反対、第13・14号は ○賛成 ×反対。休・欠=欠席、除=除斥）。
  - 恵那市の第63・83号（議決結果の表は全会一致分だけ）と、富加町の No.203（議員別の賛否の表が無い。
    定例会の記事の印はすべて「全員」）は、ページ画像を確かめた結果、足すものが無い。
点検：議員の氏名の並びが、同じ顔ぶれの取り込み済みの号（文字の表）と同じこと。第21・59号は、
      PDF の文字層で取り出せる部分と書き写しを突き合わせる。請願は結果と記号の多い側が合うこと。
使い方（リポジトリ直下）: python -X utf8 -I scripts\\giketsu\\gifu_image_news_build.py [--write]
"""
import collections
import csv
import glob
import hashlib
import json
import os
import re
import sys
import unicodedata

import pdfplumber

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DIR = os.path.join(ROOT, '_ai-out', 'gifu-new-20261212-grok', '212032')
CSV = os.path.join(ROOT, '_ai-out', 'gifu-new-20261212-grok.csv')
OUT = os.path.join(ROOT, 'data', 'giketsu', '21', '212032.json')
STD = {'○': '賛成', '●': '反対', '×': '反対', '欠': '欠席', '休': '欠席', '除': '除斥'}

# 表の議員の並び（誌面の左から）
M2011 = ('山腰恵一 渡辺甚一 北村征男 若山加代子 岩垣和彦 中筬博之 倉田博之 松山篤夫 車戸明良 佐竹稔 松葉晴彦 木本新一 '
         '溝端甚一郎 水門義昭 村瀬祐治 橋本正彦 中田清介 藤江久子 谷澤政司 松本紀史 今井武男 小井戸真人 島田政吾 杉本健三').split()
M2015 = ('伊東寿充 谷村昭次 西田稔 沼津光夫 榎隆司 山腰恵一 渡辺甚一 北村征男 岩垣和彦 中筬博之 倉田博之 松山篤夫 '
         '上嶋希代子 車戸明良 松葉晴彦 木本新一 溝端甚一郎 水門義昭 橋本正彦 中田清介 藤江久子 谷澤政司 今井武男 牛丸尋幸').split()
M2025 = ('丸山純平 中村匠郎 戸田柳平 益田大輔 坂下美千代 平戸芳文 片野晶子 水野千惠子 石原正裕 西本泰輝 伊東寿充 西田稔 '
         '沼津光夫 榎隆司 山腰恵一 渡辺甚一 岩垣和彦 中筬博之 倉田博之 松山篤夫 上嶋希代子 車戸明良 水門義昭 小井戸真人').split()

# 賛否の行：(番号の書き方, 多い記号, {違う記号の議員: 記号})。議長の列は斜線。
ISSUES = [
    {'issue': 4, 'file': 'gikaidayori4p7.pdf', 'year': 2011, 'meet': 6, 'kind': '議会だより「議案賛否表」',
     'members': M2011, 'same_as': 5, 'chair': '車戸明良', 'listed': [],
     'votes': [('議第45号', '○', {'若山加代子': '●', '松本紀史': '休'}),
               *[(f'議第{n}号', '○', {'松本紀史': '休'}) for n in (46, 47, 48)],
               ('議第49号', '○', {}),
               ('議第50号', '○', {'松本紀史': '休'}),
               ('議第51号', '○', {}),
               *[(f'議第{n}号', '○', {'松本紀史': '休'}) for n in range(52, 59)],
               ('意見書', '○', {'松本紀史': '休'}),
               ('請願第2号', '●', {'若山加代子': '○', '松本紀史': '休'})],
     'notes': ['請願第2号は、議決結果が取得した資料に無いため、記号と結果の照合はしていない。']},
    {'issue': 13, 'file': '13-8.pdf', 'year': 2013, 'meet': 9, 'kind': '議会だより「上程議案一覧表」「議案賛否一覧」',
     'members': M2011, 'same_as': 15, 'chair': '中田清介',
     'listed': [('報第9号', '損害賠償の額の決定の専決処分について', '報告終了'),
                ('報第10号', '継続費精算報告書（一般会計）について', '報告終了'),
                ('報第11号', '継続費精算報告書（下水道事業特別会計）について', '報告終了'),
                ('発議第9号', 'ホテル・旅館等建築物の耐震化の促進に関する意見書', '原案可決'),
                ('発議第10号', '「森林吸収源対策及び地球温暖化対策に関する地方の財源確保」のための意見書', '原案可決'),
                ('発議第11号', '地方税財源の充実確保を求める意見書', '原案可決'),
                ('請願第1号', '消費税増税の見送りを求める意見書に関する請願書', '不採択（賛成少数）')],
     'votes': [('請願第1号', '×', {'若山加代子': '○'}),
               ('認第1号', '○', {'若山加代子': '×'}),
               ('認第2号', '○', {'若山加代子': '×'}),
               ('認第10号', '○', {'若山加代子': '×'}),
               ('議第78号', '○', {'木本新一': '除'})],
     'notes': []},
    {'issue': 14, 'file': '14-6.pdf', 'year': 2013, 'meet': 12, 'kind': '議会だより「上程議案一覧表」「議案賛否一覧」',
     'members': M2011, 'same_as': 15, 'chair': '中田清介',
     'listed': [('報第12号', '損害賠償の額の決定の専決処分について', '報告終了'),
                ('発議第12号', '軽油引取税の課税免除制度の継続を求める意見書', '原案可決'),
                ('発議第13号', '積雪寒冷地域対策の推進を求める意見書', '原案可決')],
     'votes': [('議第82号', '○', {'若山加代子': '×', '今井武男': '欠'})],
     'notes': []},
    {'issue': 21, 'file': '15110106.pdf', 'year': 2015, 'meet': 9, 'kind': '議会だより「上程議案一覧表」「議案賛否一覧」',
     'members': M2015, 'same_as': 22, 'chair': '中田清介',
     'listed': [*[(f'認第{n}号', f'平成26年度高山市{t}歳入歳出決算について', '認定') for n, t in enumerate(
                    ['一般会計', '国民健康保険事業特別会計', '下水道事業特別会計', '地方卸売市場事業特別会計', '学校給食費特別会計',
                     '簡易水道事業特別会計', '農業集落排水事業特別会計', '介護保険事業特別会計', '観光施設事業特別会計',
                     '後期高齢者医療事業特別会計'], 1)],
                ('認第11号', '平成26年度高山市水道事業会計利益の処分及び決算について', '認定'),
                ('議第81号', '高山市個人情報保護条例の一部を改正する条例について', '原案可決'),
                ('議第82号', '戸籍書類の無料証明に関する条例等の一部を改正する条例について', '原案可決'),
                ('議第83号', '高山市手数料条例の一部を改正する条例について', '原案可決'),
                ('議第84号', '高山市指定地域密着型介護予防サービスの事業の人員、設備及び運営並びに指定地域密着型介護予防サービスに係る'
                            '介護予防のための効果的な支援の方法に関する基準を定める条例の一部を改正する条例について', '原案可決'),
                ('議第85号', '高山市分担金徴収条例の一部を改正する条例について', '原案可決'),
                ('議第86号', '市道路線の変更について', '原案可決'),
                ('議第87号', '平成27年度高山市一般会計補正予算（第3号）', '原案可決'),
                ('議第88号', '平成27年度高山市介護保険事業特別会計補正予算（第1号）', '原案可決'),
                ('議第89号', '教育長の任命について', '同意'),
                ('議第90号', '教育委員会委員の任命について', '同意'),
                ('報第7号', '損害賠償の額の決定の専決処分について', '報告終了'),
                ('報第8号', '継続費精算報告書（一般会計）について', '報告終了'),
                ('報第9号', '継続費精算報告書（下水道事業特別会計）について', '報告終了'),
                ('発議第4号', '地方創生に係る新型交付金等の財源確保を求める意見書', '原案可決'),
                ('発議第5号', '森林整備に係る安定財源の確保と山村振興対策の推進を求める意見書', '原案可決'),
                ('発議第6号', '平和安全法制整備の廃止を求める意見書', '否決')],
     'votes': [('認第1号', '○', {'上嶋希代子': '●', '牛丸尋幸': '●'}),
               ('認第2号', '○', {'上嶋希代子': '●', '牛丸尋幸': '●'}),
               ('発議第6号', '●', {'岩垣和彦': '○', '上嶋希代子': '○', '牛丸尋幸': '○'})],
     'notes': []},
    {'issue': 59, 'file': '59-10.pdf', 'year': 2025, 'meet': 3, 'kind': '議会だより「議案賛否一覧」',
     'members': M2025, 'same_as': 58, 'chair': '渡辺甚一', 'listed': [],
     'votes': [(f'議第{n}号', '○', {'坂下美千代': '●', '上嶋希代子': '●'}) for n in (14, 40, 41, 43)],
     'notes': []},
]


def sq(s):
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', s or ''))


def symbols(spec, base, other):
    assert set(other) <= set(spec['members']), other
    assert spec['chair'] not in other
    return ['／' if n == spec['chair'] else other.get(n, base) for n in spec['members']]


def check_text_layer(spec, path):
    """文字層で取り出せる部分との突き合わせ。第21号は一覧表と賛否、第59号は記号の位置（字形の番号）"""
    with pdfplumber.open(path) as pdf:
        tables = [tb.extract() for tb in pdf.pages[0].find_tables()]
    want = [symbols(spec, b, o) for _, b, o in spec['votes']]
    grid = next(t for t in tables if len(t[0]) == 25)
    if spec['issue'] == 21:
        clean = lambda x: sq(re.sub(r'\(cid:\d+\)', '', x or ''))
        got = [(clean(r[0]), clean(r[1]), clean(r[3])) for t in tables if len(t[0]) == 4 for r in t[1:]]
        assert got == [tuple(sq(x) for x in row) for row in spec['listed']], '一覧表が文字層と違う'
        assert [sq(x) for x in grid[0][1:]] == spec['members'], '氏名が文字層と違う'
        assert [[sq(x) or '／' for x in r[1:]] for r in grid[1:]] == want, '賛否が文字層と違う'
    else:
        cid = {'(cid:723)': '○', '(cid:724)': '●', '': '／'}
        assert [sq(x) for x in grid[0][1:]] == spec['members'], '氏名が文字層と違う'
        assert [[cid[x] for x in r[1:]] for r in grid[1:]] == want, '賛否が文字層と違う'


def build(spec, row):
    path = glob.glob(os.path.join(DIR, '**', spec['file']), recursive=True)[0]
    if spec['issue'] in (21, 59):
        check_text_layer(spec, path)
    assert f"第{spec['issue']}号" in row[2], row[2]
    items, seen, notes = [], {}, []
    for no, title, result in spec['listed']:
        assert no not in seen, no
        seen[no] = {'no': no, 'title': sq(title), 'result_orig': sq(result), 'date': None, 'check': None}
        items.append(seen[no])
    for label, base, other in spec['votes']:
        it = seen.get(label)
        if it is None:
            if spec['listed']:
                notes.append(f'賛否一覧の「{label}」は、一覧表に件名が無い。')
            it = seen[label] = {'no': label, 'title': None, 'result_orig': None, 'date': None, 'check': None}
            items.append(it)
        assert 'votes' not in it, label
        v = {str(k + 1): ({'orig': '／', 'std': '議長'} if x == '／' else {'orig': x, 'std': STD[x]})
             for k, x in enumerate(symbols(spec, base, other))}
        if label.startswith('請願') and it['result_orig']:
            yes = sum(1 for x in v.values() if x['std'] == '賛成')
            ng = sum(1 for x in v.values() if x['std'] == '反対')
            if ('不採択' in it['result_orig']) != (ng > yes):
                for x in v.values():
                    if x['std'] in ('賛成', '反対'):
                        x['std'] = None
                notes.append(f'「{label}」は、記号の多い側と結果が合わないため、賛成・反対の統一語を付けていない。')
        it['votes'] = v
        it['counts'] = dict(collections.Counter(x['std'] for x in v.values() if x['std']))
    return {'label': f"ぎかいだより第{spec['issue']}号（{spec['meet']}月定例会）", 'issue': spec['issue'], 'year': spec['year'],
            'year_basis': '発行日と定例会の月から導出',
            'source': {'file': spec['file'], 'format': 'image-pdf-table', 'sha256': hashlib.sha256(open(path, 'rb').read()).hexdigest(),
                       'kind': spec['kind'], 'fetched_at': '2026-12-12', 'page_url': row[6], 'url': row[5]},
            'members': [{'seat': k + 1, 'name': n} for k, n in enumerate(spec['members'])],
            'items': items, 'notes': notes + spec['notes']}


def dump(d, raw):
    """元の書式（1行の詰めた形か、字下げか、末尾の改行）に合わせる"""
    if raw.startswith('{"'):
        return json.dumps(d, ensure_ascii=False, separators=(',', ':')) + raw[len(raw.rstrip('\n')):]
    return json.dumps(d, ensure_ascii=False, indent=1) + raw[len(raw.rstrip('\n')):]


def main():
    raw = open(OUT, encoding='utf-8', newline='').read()
    d = json.loads(raw)
    assert dump(d, raw) == raw, '書式を保てない'
    before = json.dumps(d['sessions'], ensure_ascii=False, sort_keys=True)
    have = {s['issue']: s for s in d['sessions']}
    meta = {os.path.basename(r[4]): r for r in csv.reader(open(CSV, encoding='utf-8-sig')) if r and r[0] == '212032' and r[4]}
    new = []
    for spec in ISSUES:
        if spec['issue'] in have:
            print('取り込み済み', spec['issue'])
            continue
        assert [m['name'] for m in have[spec['same_as']]['members']] == spec['members'], ('氏名が取り込み済みの号と違う', spec['issue'])
        new.append(build(spec, meta[spec['file']]))
    for s in new:
        v = [i for i in s['items'] if 'votes' in i]
        total = collections.Counter(x['std'] for i in v for x in i['votes'].values())
        print(s['label'], s['year'], '議案', len(s['items']), '賛否', len(v), '反対あり', sum(1 for i in v if i['counts'].get('反対')),
              '件名なし', sum(1 for i in s['items'] if not i['title']), dict(total))
        for i in v:
            odd = [f"{s['members'][int(k) - 1]['name']}{x['orig']}" for k, x in i['votes'].items()
                   if x['std'] != '議長' and x['std'] != max(i['counts'], key=i['counts'].get)]
            if odd:
                print('   ', i['no'], ' '.join(odd))
        for n in s['notes']:
            print('  注', n)
    d['sessions'] = sorted(d['sessions'] + new, key=lambda s: -s['issue'])
    old = [s for s in d['sessions'] if s['issue'] in have]
    assert json.dumps(old, ensure_ascii=False, sort_keys=True) == json.dumps(sorted(json.loads(before), key=lambda s: -s['issue']), ensure_ascii=False, sort_keys=True)
    print('212032 会期', len(have), '→', len(d['sessions']), '・足す議案', sum(len(s['items']) for s in new))
    print('212105・215023 は足す会期なし')
    if '--write' in sys.argv and new:
        open(OUT, 'w', encoding='utf-8', newline='').write(dump(d, raw))
        print('書き込んだ')


main()
