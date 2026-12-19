"""愛知・三重の新しい資料（2026-12-12 の収集）を読み取った結果を、data/giketsu に足す。
既存の会期は書き換えない（同じ会期名があれば足さずに報告する）。
読み取りは先に済ませておく：cell_symbol_import.py・result_pdf_build.py・watarai_build.py の出力を
_ai-out/am-new-input/<code>/out.json に、kameyama_old_build.py と minamiise_html_build.py の出力を同じ場所に置く。
使い方（リポジトリ直下）: python -X utf8 -I scripts\\giketsu\\am_new_20261212_merge.py [--write]
"""
import json
import os
import re
import sys
import unicodedata

IN = os.path.join('_ai-out', 'am-new-input')
INV = json.load(open(os.path.join(IN, 'inventory.json'), encoding='utf-8'))


def load(code, name='out.json'):
    d = json.load(open(os.path.join(IN, code, name), encoding='utf-8'))
    return d['sessions'] if isinstance(d, dict) else d


def key(s):
    t = unicodedata.normalize('NFKC', s['label'])
    y = s.get('year')
    if not y:
        m = re.search(r'(平成|令和)(元|\d+)年', t)
        y = (1 if m.group(2) == '元' else int(m.group(2))) + (1988 if m.group(1) == '平成' else 2018)
    m = re.search(r'(\d+)月', t.split('年', 1)[-1])
    if m:
        return (y, int(m.group(1)))
    m = re.search(r'第(\d+)回', t)
    return (y, int(m.group(1)) * 3 if m else 0)


def norm(label):
    return re.sub(r'\s+|議員別審議結果', '', unicodedata.normalize('NFKC', label))


def kisosaki_h30():
    """町の PDF（1議案）。氏名の行が3段で cell_symbol_import の形に合わないので、PDF の文字を書き写した。"""
    o = next(x for x in INV if x['area_code'] == '243035' and x['path'].endswith('30.1.r.betu.pdf'))
    names = ['鎌田鷹介', '伊藤厚紀', '加藤眞人', '服部芙二夫', '三輪一雅', '伊藤律雄', '中川和子', '伊藤好博']
    marks = ['○', '×', '○', '○', '○', '○', '×', 'ー']
    std = {'○': '賛成', '×': '反対'}
    votes = {str(i): {'orig': m, 'std': std.get(m)} for i, m in enumerate(marks, 1)}
    return {'label': o['label'], 'year': 2018,
            'source': {'file': '30.1.r.betu.pdf', 'format': 'pdf-text-transcribed', 'sha256': o['sha256'],
                       'kind': '議決結果（議員別賛否つき）', 'url': o['url'], 'page_url': o['page_url'], 'fetched_at': '2026-12-12'},
            'members': [{'seat': i, 'name': n} for i, n in enumerate(names, 1)],
            'items': [{'no': '議案第1号', 'title': '木曽岬町北部地区津波避難タワー建築工事変更契約について', 'result_orig': '原案可決',
                       'votes': votes, 'counts': {'賛成': 5, '反対': 2}, 'check': None}],
            'notes': ['表の形が他の会期と違うため、PDF の文字を書き写した（2026-12-12）。「ー」は資料の注記では議長が採決に加わらない欄。']}


def nagoya():
    out = load('231002')
    assert len(out) == 1 and len(out[0]['items']) == 1
    it = out[0]['items'][0]
    # 同じページの日程の表（月日・会議）の3行が議員として読まれるので外し、議席を振り直す
    schedule = [m for m in out[0]['members'] if re.match(r'5月\d+日$', m.get('group') or '')]
    assert len(schedule) == 3 and all(it['votes'][str(m['seat'])]['orig'] is None for m in schedule)
    keep = [m for m in out[0]['members'] if m not in schedule]
    it['votes'] = {str(i): it['votes'][str(m['seat'])] for i, m in enumerate(keep, 1)}
    for i, m in enumerate(keep, 1):
        m['seat'] = i
    out[0]['members'] = keep
    it['title'] = '監査委員選任について（第2号）・監査委員選任について（第3号）'
    it['note'] = '資料の表は、この2件をまとめた1つの賛否の欄（本文「次の市長提出案件2件については、いずれも賛成多数により、同意しました」）。'
    out[0]['notes'] = (out[0].get('notes') or []) + [
        '同じ号の本文は、ほかに「市税条例の一部を改正する条例の制定に関する専決処分について」「監査委員選任について（第4号）」を'
        '全会一致で承認または同意したと書いている（表は無いので議案の行にしていない）。']
    return out


plan = {
    '231002': ('23', nagoya()),
    '242039': ('24', load('242039')),
    '242055': ('24', load('242055')),
    '242101': ('24', load('242101', 'out_2019.json') + load('242101', 'out_old.json')),
    '242161': ('24', load('242161')),
    '243035': ('24', [s for s in load('243035') if '第4回' in s['label']] + [kisosaki_h30()]),
    '243434': ('24', load('243434')),
    '244708': ('24', load('244708')),
    '244724': ('24', load('244724') + load('244724', 'out_html.json')),
}

total = [0, 0]
for code, (pref, new) in plan.items():
    path = os.path.join('data', 'giketsu', pref, f'{code}.json')
    raw = open(path, 'rb').read().decode('utf-8')
    data = json.loads(raw)
    old = data['sessions']
    have = {norm(s['label']) for s in old}
    ascending = key(old[0]) < key(old[-1])
    added = []
    for s in sorted(new, key=key):
        if norm(s['label']) in have:
            print(code, '同じ会期名があるので足さない', s['label'])
            continue
        have.add(norm(s['label']))
        k = key(s)
        pos = next((i for i, o in enumerate(old) if (key(o) > k if ascending else key(o) < k)), len(old))
        old.insert(pos, s)
        added.append(s)
    n = sum(len(s['items']) for s in added)
    if code == '244724':
        for s in added:
            for i in s['items']:
                if i.get('result_orig') == '中山盛':
                    i['check'] = '資料の結果の欄に、選任された人の氏名（中山 盛）が書かれている'
        note = '平成17〜21年の一部の会期は、PDF でなく町のサイトのページ（HTML）に載った審議結果から取った。'
        if added and note not in data['legend_note']:
            data['legend_note'] += note
    total[0] += len(added)
    total[1] += n
    print(code, data['council'], f'+{len(added)}会期 +{n}件', f'→ {len(old)}会期', '昇順' if ascending else '降順')
    if '--write' in sys.argv:
        indent = len(re.match(r'\{\r?\n( *)', raw).group(1)) if raw.startswith('{\n') or raw.startswith('{\r\n') else None
        text = json.dumps(data, ensure_ascii=False, indent=indent, separators=None if indent is not None else (',', ':'))
        open(path, 'w', encoding='utf-8', newline='\n').write(text + ('\n' if raw.endswith('\n') else ''))
print('合計', f'+{total[0]}会期 +{total[1]}件')
