"""恵那: 議案名を文字情報から読めなかった行を、議会だより画像で読んだ議案名で補う（賛否は文字情報から読めたもの）。
python3 -I ena_patch_titles.py data/giketsu/21/212105.json  （冪等: 既に補った号は変更しない）"""
import sys, json, re
STD = {'○': '賛成', '×': '反対', '議長': '議長', '長議': '議長', '除斥': '除斥', '欠': '欠席', '－': '棄権'}
def votes_of(members, s):
    tok = re.findall(r'議長|長議|除斥|[○×欠－]', s)
    assert len(tok) == len(members), (len(tok), len(members), s)
    v = {}; c = {}
    for m, t in zip(members, tok):
        std = STD[t]; v[m['name']] = {'orig': t if t not in ('議長', '長議') else '議長', 'std': std}; c[std] = c.get(std, 0) + 1
    return {'no': None, 'title': None, 'result_orig': None, 'counts': c, 'votes': v, 'check': 'title:image'}
A = '○○○議長○○○○○○○○××○○○○'
SP = {  # (号, ページ): [('keep', 既存の並び順の添字, 直す題名|None) | ('new', 題名, 賛否列[, 結果])]
 (80, 5): [('keep', 0, None), ('keep', 1, None), ('new', '令和５年度恵那市介護保険事業特別会計歳入歳出決算の認定について', A), ('keep', 2, None), ('new', '令和６年度恵那市一般会計補正予算（第６号）', A), ('keep', 3, None)],
 (79, 5): [('keep', 0, None), ('keep', 1, None), ('keep', 2, None), ('new', '令和６年度恵那市一般会計補正予算（第２号）', '○○○議長欠○○○○○○○××○○○○'), ('new', '令和６年度恵那市一般会計補正予算（第３号）', '○○○議長欠○○○○○○○××○○○○'),
           ('new', '恵那南地区中学校統合に関する請願（31件）', '×××議長欠×××××××○○××××'), ('keep', 3, None), ('new', '平林多津子議員に対する問責決議について', '○○○議長欠○○○○○○○×除斥○×○○')],
 (79, 6): [('keep', 0, None), ('new', '令和６年度恵那市一般会計補正予算（第４号）', A)],
 (78, 5): [('keep', 0, None), ('keep', 1, None), ('keep', 2, '恵那市基金条例の一部改正について'), ('new', '恵那市介護保険条例の一部改正について', A), ('keep', 3, None), ('keep', 4, None), ('keep', 5, None), ('keep', 6, None)],
 (77, 7): [('new', '恵那市常勤の特別職職員の給与に関する条例の一部改正について', A), ('keep', 0, None), ('keep', 1, '令和５年度恵那市一般会計補正予算（第７号）'), ('keep', 2, None)],
 (76, 5): [('keep', 0, None), ('keep', 1, None), ('keep', 2, None), ('keep', 3, None), ('new', '（修正動議：安藤直実議員ほか２名提出分）※', '×××議長×××××××○○×○×××')],
 (73, 7): [('new', '恵那市個人情報の保護に関する法律施行条例の制定について', '○○○長議欠○○○○○○××○○○○○'), ('new', '恵那市情報公開・個人情報保護審査会条例の制定について', '○○○長議欠○○○○○○××○○○○○'), ('new', '恵那市議会個人情報保護条例の制定について', '○○○長議欠○○○○○○××○○○○○'), ('keep', 0, None)],
 (68, 4): [('new', '恵那市個人情報保護条例の一部改正について', '○○議長○○○○○○○○××○○○○○'),
           ('new', '恵那市行政手続における特定の個人を識別するための番号の利用等に関する法律に基づく個人番号の利用及び特定個人情報の提供に関する条例の一部改正について', '○○議長○○○○○○○○××○○○○○'),
           ('keep', 0, '恵那市手数料条例の一部改正について'), ('keep', 1, '令和２年度恵那市一般会計歳入歳出決算の認定について'), ('keep', 2, '令和２年度恵那市国民健康保険事業特別会計歳入歳出決算の認定について'),
           ('keep', 3, '令和２年度恵那市介護保険事業特別会計歳入歳出決算の認定について'), ('keep', 4, None)],
 (66, 5): [('new', '恵那市介護保険条例の一部改正について', '○○議長○○○○○○○○××○○○○○'), ('new', '令和３年度恵那市一般会計予算', '○○議長○○○○○○○○××○○○○○'), ('keep', 0, '令和３年度恵那市介護保険事業特別会計予算')],
 (65, 9): [('new', '恵那市職員の給与に関する条例の一部改正について', '○○議長○○○○○○○○××○○○○○')] + [('keep', i, None) for i in range(6)] + [('new', '令和２年度恵那市国民健康保険診療所事業会計補正予算（第２号）', '○○議長○○○○○○○○××○○○○○')],
}
d = json.load(open(sys.argv[1], encoding='utf-8')); done = 0
for s in d['sessions']:
    key = (s['issue'], s['source'].get('page'))
    if key not in SP: continue
    if any((it.get('check') or '').count('title:image') and False for it in s['items']): continue
    spec = SP[key]; old = s['items']
    if len(spec) == len(old): continue                       # 補い済み
    assert sum(1 for x in spec if x[0] == 'keep') == len(old), (key, len(old))
    new = []
    for x in spec:
        if x[0] == 'keep':
            it = old[x[1]]
            if x[2]: it['title'] = x[2]; it['check'] = ((it.get('check') or '').replace('title:text-layer', '') + ' title:image').strip()
            new.append(it)
        else:
            it = votes_of(s['members'], x[2]); it['title'] = x[1]; new.append(it)
    s['items'] = new; done += 1
json.dump(d, open(sys.argv[1], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('patched', done)
