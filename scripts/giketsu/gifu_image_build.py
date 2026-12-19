"""岐阜の画像PDF（文字の層が無い）を、外部AIが書き写したCSVから取り込む（2026-12-12）。
入力：_ai-out/gifu-image-input/files.tsv（元のURL・sha256・会期の手がかり）と
      _ai-out/gifu-image-20261212-gemini.csv（書き写しの基）。Grok の同じ書き写しと突き合わせ済みのファイルだけを取り込む。
      食い違いは画像で確かめた（Gemini が誌面どおり。Grok は件名の「所管」を「所掌」に、「第1号」を「第2号」に直す癖があった）。
使い方（リポジトリ直下）: python -X utf8 -I scripts\\giketsu\\gifu_image_build.py <ファイル名の接頭 例 212199> [--write]
"""
import csv
import json
import os
import re
import sys
import unicodedata

CSV = os.path.join('_ai-out', 'gifu-image-20261212-gemini.csv')
FILES = os.path.join('_ai-out', 'gifu-image-input', 'files.tsv')
OK = {   # 突き合わせ済みのファイル（Grok と重なった30本）
    '212199': [f'212199-{i:02d}.pdf' for i in range(1, 18)],
    '212067': [f'212067-{i:02d}.pdf' for i in range(1, 52)],
    '214213': [f'214213-{i:02d}.pdf' for i in range(1, 7)],
    '215031': [f'215031-{i:02d}.pdf' for i in range(1, 6)],
    '212211': [f'212211-{i:02d}.pdf' for i in range(1, 4)],
}
STD = {'○': '賛成', '〇': '賛成', '×': '反対', '欠': '欠席', '棄': '棄権', '除': '除斥', '議長': '議長'}
CHAIR_DASH = {'212199'}      # 郡上市：凡例「－…議長の採決不参加」


GROK = {r['ファイル'] for r in csv.DictReader(open(os.path.join('_ai-out', 'gifu-image-20261212-grok.csv'), encoding='utf-8-sig'))}
NOTE2 = '資料は画像のPDF（文字の層が無い）。2つのAIが別々に目で書き写し、食い違いを画像で確かめた（2026-12-12）。'
NOTE1 = ('資料は画像のPDF（文字の層が無い）。1つのAI（Gemini）が目で書き写した（2026-12-12）。別のAIとの突き合わせはまだ。'
         '代わりに、記号の数と資料に刷られた賛成・反対の数の照合、議長の欄が1つであることの点検をした。')


def nf(s):
    return unicodedata.normalize('NFKC', s or '')


def era_year(label):
    m = re.search(r'(平成|令和)(元|\d+)', nf(label))
    return (1 if m.group(2) == '元' else int(m.group(2))) + (1988 if m.group(1) == '平成' else 2018)


def key(s):
    t = nf(s['label'])
    y = s.get('year') or era_year(t)
    m = re.search(r'(\d+)月', t.split('年', 1)[-1])
    if m:
        return (y, int(m.group(1)))
    m = re.search(r'第(\d+)回', t)
    return (y, int(m.group(1)) * 3 if m else 0)


def canon(name, roster):
    """既存の名簿に、旧字体（﨑／崎）の違いだけの氏名があれば、その書き方に揃える。"""
    k = lambda s: nf(s).replace('﨑', '崎')
    for r in roster:
        if r and k(r) == k(name):
            return r
    return name


def build(code):
    files = {l.split('\t')[0]: l.split('\t') for l in open(FILES, encoding='utf-8').read().split('\n') if l}
    rows = [r for r in csv.DictReader(open(CSV, encoding='utf-8-sig')) if r['ファイル'] in OK[code]]
    path = os.path.join('data', 'giketsu', '21', f'{code}.json')
    data = json.load(open(path, encoding='utf-8'))
    roster = [m['name'] for s in data['sessions'] for m in s.get('members', [])]
    groups = {}
    for r in rows:
        fl = files[r['ファイル']]
        label = r['会期名'].strip()
        if code == '212067':
            label = fl[3]                                       # 誌面に会期名が無い。中津川市の一覧のリンクの文字
        if label.startswith('第'):
            label = '令和' + str(int(re.search(r'\((\d{4})年', nf(fl[3])).group(1)) - 2018) + '年' + label   # 海津：「第2回臨時会」は誌面の号の年
        label = re.sub(r'(郡上市|北方町)議会', '', label)
        label = re.sub(r'\s+', '', label)
        if code == '214213':
            label += '（全議案と議決結果）'
        groups.setdefault((r['ファイル'], label), []).append(r)
    sessions, seen = [], set()
    for (fn, label), rs in groups.items():
        fl = files[fn]
        names, items, flags = None, [], []
        for r in rs:
            it = {'no': nf(r['議案番号']).replace(' ', '') or None, 'title': r['件名'].strip(),
                  'date': nf(r['議決日']).strip() or None}
            res = r['結果'].strip()
            m = re.search(r'\s*賛\s*(\d+)\s*[　 ]*反\s*(\d+)\s*$', nf(res))
            if m:
                it['printed_yes'], it['printed_no'] = m.group(1), m.group(2)
                res = re.sub(r'\s*賛.*$', '', res)
            it['result_orig'] = res or None
            vs = [x for x in r['議員別の賛否'].split(';') if x.strip()]
            if r['賛否表'] == '有' and vs:
                pairs = [x.rsplit('=', 1) for x in vs]
                nm = [canon(a.strip(), roster) for a, _ in pairs]
                if names is None:
                    names = nm
                elif nm != names:
                    flags.append((fn, label, it['no'], '氏名の並びが違う'))
                votes, counts = {}, {}
                for seat, (_, mk) in enumerate(pairs, 1):
                    mk = mk.strip()
                    std = STD.get(mk)
                    if std is None and code in CHAIR_DASH and mk in ('－', '―', '-', 'ー', '—'):
                        std = '議長'
                    votes[str(seat)] = {'orig': mk or None, 'std': std}
                    if std:
                        counts[std] = counts.get(std, 0) + 1
                it['votes'], it['counts'] = votes, counts
                chk = None
                if 'printed_yes' in it and (counts.get('賛成'), counts.get('反対', 0)) != (int(it['printed_yes']), int(it['printed_no'])):
                    chk = f'記号の数（賛成{counts.get("賛成", 0)}・反対{counts.get("反対", 0)}）が、資料に刷られた数（賛{it["printed_yes"]}・反{it["printed_no"]}）と合わない。資料のまま残した'
                if not any(v['std'] == '議長' for v in votes.values()):
                    chk = (chk + '。' if chk else '') + '議長の欄が見当たらない（資料の記号のまま）'
                it['check'] = chk
            else:
                it['check'] = None if res else '結果の欄が空'
            items.append(it)
        year = era_year(label)
        sess = {'label': label, 'year': year,
                'source': {'file': fn, 'format': 'image-pdf-transcribed', 'sha256': fl[7], 'kind': fl[4],
                           'url': fl[6], 'fetched_at': '2026-12-12'},
                'members': [{'seat': i, 'name': n} for i, n in enumerate(names or [], 1)],
                'items': items,
                'notes': [NOTE2 if fn in GROK else NOTE1]}
        if code == '212067':
            sess['notes'].append('会期名：誌面に会期名の記載が無い。町の一覧のリンクの文字（' + label + '）のまま。')
        sessions.append((sess, flags))
    return data, path, sessions


def main():
    code = sys.argv[1]
    data, path, sessions = build(code)
    have = {re.sub(r'\s', '', nf(s['label'])) for s in data['sessions']}
    ascending = key(data['sessions'][0]) < key(data['sessions'][-1]) if len(data['sessions']) > 1 else False
    added = 0
    for sess, flags in sorted(sessions, key=lambda t: key(t[0])):
        for f in flags:
            print('要確認', f)
        if re.sub(r'\s', '', nf(sess['label'])) in have:
            print('同じ会期名があるので足さない', sess['label'])
            continue
        k = key(sess)
        pos = next((i for i, o in enumerate(data['sessions']) if (key(o) > k if ascending else key(o) < k)), len(data['sessions']))
        data['sessions'].insert(pos, sess)
        added += 1
        nv = sum(1 for i in sess['items'] if 'votes' in i)
        print(sess['label'], '議員', len(sess['members']), '件', len(sess['items']), '議員別あり', nv,
              '要点検', sum(1 for i in sess['items'] if i['check']))
    print(code, data['council'], f'+{added}会期', f'→ {len(data["sessions"])}会期')
    if '--write' in sys.argv:
        open(path, 'w', encoding='utf-8', newline='\n').write(json.dumps(data, ensure_ascii=False, indent=1) + '\n')


main()
