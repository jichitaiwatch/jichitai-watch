"""議会だより（全ページ画像）を目で読んで書き写した TSV から議決結果を作る共通部品（2026-12-08・小牧市から）。

岐阜・愛知で使ってきた書き写しの型（data/giketsu/transcribe/<地域コード>/・rowtable_build.py の load_transcribed）を、
「上程議案と審議結果の一覧（全議案）＋表決の分かれた議案の議員別の表」の誌面に広げたもの。
書き写し（データ）と読み取りの部品（コード）を分け、書き写しの誤りを機械で止める点検を持つ。

書き写し：data/giketsu/transcribe/<地域コード>/<号>.tsv（1つの TSV＝1つの号。1つの号に会期が複数あってよい）
  #file	<PDF のファイル名>            号の PDF（manifest.tsv の file 列）
  #issue	<号の表記>                  例「第215号（令和8年8月1日号）」
  #legend	<凡例の原文>                 その号の誌面の凡例（号ごとに読む。手引き §2「凡例は号ごとに読む」）
  #map	<記号>=<統一語>	…            その号の凡例にある記号だけ。統一語（STD）に無い語は std を付けない
  #blank_result	<凡例の文>            結果の欄が空の議案がある号だけ（例「結果の記載がないものについては、全員賛成した議案です」）。result_orig は null、凡例を check に残す
  #result_map	<記号>=<凡例の語>	…    結果の欄が語でなく記号の号だけ（例「◎=全員賛成した議案	●=表決の分かれた議案」）。
                                         result_orig は記号のまま。点検は凡例の語で行う（語は設定の split_results・unanimous_results に入れる）
  @session	<会期名>	<西暦年>          ここから次の @session までが1会期
  #pages	<ページ>                     例「p6〜8」
  #span	<会期の期間>                   誌面にあれば
  #total	<件数>                       誌面に印字された件数（見出しの合計）。無ければ書かない
  #count	<区分>=<件数>	…              誌面に印字された区分ごとの件数。無ければ書かない
  #members	<氏名>/<会派>	…            議員別の表の見出しの順（議席番号は左から）。表が無い会期は書かない
  #note	<文>                          注記（何行でも）
  <区分>	<結果>	<件名>	<件数>	<記号>…   議案の行。件数は誌面で1行に複数件がまとめられたときだけ書く（空＝1）。
                                         記号は議員別の表に載った議案だけ、#members と同じ数を書く。

点検（合わないものは止めて報告に出す。推定で合わせない・D-25）：
 ① 記号の数＝#members の人数　② #map に無い記号　③ 結果が「賛成多数」なのに記号が無い／「全員一致」なのに記号がある
 ④ 記号の賛成・反対の多少と結果の語　⑤ #count・#total と行の件数　⑥ 同じ会期名の重複
使い方（リポジトリ直下）: python -X utf8 -I scripts\\giketsu\\dayori_transcribe_build.py <地域コード>
設定：scripts/giketsu/cfg/dayori_tr_<地域コード>.json（council・pref・base・kind・fetched_at・granularity・legend_note・split_results・unanimous_results）
"""
import glob
import hashlib
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
STD = ('賛成', '反対', '欠席', '退席', '棄権', '除斥', '議長')
PASS = ('可決', '認定', '同意', '承認', '採択', '適任', '賛成多数', '全員一致', '可決（賛成多数）', '原案可決（賛成多数）', '原案可決（全員一致）', '修正可決（全員一致）', '認定（賛成多数）', '可決（出席者賛成多数）', '可決（出席者全員一致）', '可決及び承認')
FAIL = ('否決', '不採択', '不認定', '不同意', '不承認', '否決（賛成少数）', '否決（出席者賛成少数）')


def parse(path):
    """TSV → (号のメタ, [会期])。会期は {'meta': {...}, 'notes': [...], 'rows': [...]}"""
    head, sessions, cur = {}, [], None
    for n, line in enumerate(open(path, encoding='utf-8').read().splitlines(), 1):
        if not line.strip():
            continue
        c = line.split('\t')
        if c[0] == '@session':
            cur = {'label': c[1], 'year': int(c[2]), 'meta': {}, 'notes': [], 'rows': [], 'line': n}
            sessions.append(cur)
        elif c[0] == '#note':
            cur['notes'].append(c[1])
        elif c[0].startswith('#'):
            (cur['meta'] if cur else head)[c[0][1:]] = c[1:]
        elif c[0] == '区分':
            continue
        else:
            if cur is None:
                raise SystemExit(f'{path}:{n} 会期（@session）の前に議案の行がある')
            cur['rows'].append((n, c))
    return head, sessions


def build_session(path, head, s, cfg, problems):
    rel = os.path.relpath(path, ROOT).replace('\\', '/')
    where = f'{os.path.basename(path)} {s["label"]}'
    smap = {}
    for kv in head.get('map', []):
        k, v = kv.split('=', 1)
        smap[k] = v
    members = []
    for k, mg in enumerate(s['meta'].get('members', [])):
        name, _, group = mg.partition('/')
        members.append({'seat': k + 1, 'name': name, 'group': group or None, 'vacant': False})
    # 結果の欄が記号の号（例：小牧市 第196号「◎全員賛成した議案　●表決の分かれた議案」）は、
    # #result_map で記号→誌面の凡例の語を引いて点検に使う。result_orig は記号のまま残す
    rmap = dict(kv.split('=', 1) for kv in head.get('result_map', []))
    items, counted, by_cat = [], 0, {}
    for n, c in s['rows']:
        c = c + [''] * (4 - len(c)) if len(c) < 4 else c
        cat, res, title, mult, syms = c[0], c[1], c[2], c[3], [x for x in c[4:]]
        while syms and syms[-1] == '':
            syms.pop()
        k = int(mult) if mult else 1
        counted += k
        by_cat[cat] = by_cat.get(cat, 0) + k
        it = {'no': None, 'category': cat, 'title': title, 'result_orig': res, 'check': None}
        words = set(PASS) | set(FAIL) | set(cfg.get('split_results', [])) | set(cfg.get('unanimous_results', []))
        if res and rmap and res not in rmap and res not in words:  # 同じ号の臨時会の記事は語で書かれる
            problems.append(f'{where} 行{n}: 結果の記号の凡例（#result_map）に無い「{res}」')
        res = rmap.get(res, res)
        if not res and head.get('blank_result'):
            # 結果の欄が空の議案（小牧市 第186号：「結果の記載がないものについては、全員賛成した議案です」）。語は書かず、凡例を check に残す
            it['result_orig'] = None
            it['check'] = '結果の欄は空（誌面の凡例：' + head['blank_result'][0] + '）'
        if k > 1:
            it['bundled_count_orig'] = k
        if syms:
            if len(syms) != len(members):
                problems.append(f'{where} 行{n}「{title[:24]}」: 記号 {len(syms)} 個（名簿 {len(members)} 人）')
                continue
            votes, cnt = {}, {'賛成': 0, '反対': 0}
            for i, sym in enumerate(syms):
                if sym not in smap:
                    problems.append(f'{where} 行{n}: 凡例（#map）に無い記号「{sym}」')
                std = smap.get(sym)
                std = std if std in STD else None
                votes[str(i + 1)] = {'orig': sym, 'std': std}
                if std in cnt:
                    cnt[std] += 1
            it['votes'], it['counts'] = votes, cnt
            if (res in PASS and cnt['賛成'] <= cnt['反対']) or (res in FAIL and cnt['賛成'] > cnt['反対']):
                problems.append(f'{where} 行{n}: 結果「{res}」と記号の数（賛成{cnt["賛成"]}・反対{cnt["反対"]}）が合わない')
            if res not in PASS and res not in FAIL and cnt['賛成'] <= cnt['反対']:
                # 結果の欄が記号だけで可否の語が無い号（小牧市 第195号の修正案）。可否は推定で書かない（D-25）
                it['check'] = f'結果の欄に可否の語が無い。表の記号は賛成{cnt["賛成"]}・反対{cnt["反対"]}（誌面のまま）'
            if res in cfg.get('unanimous_results', []):
                # 「出席者全員一致」でも退席・除斥のある議案は表に載ることがある（小牧市 第200号の決議案）。反対があれば止める
                if cnt['反対']:
                    problems.append(f'{where} 行{n}: 結果「{res}」なのに反対の記号がある')
                else:
                    it['check'] = f'一覧の結果は「{res}」で、議員別の表にも載る（誌面のまま）'
        elif res in cfg.get('split_results', []) and members:
            it['check'] = '議員別の表にこの議案が見つからない（誌面のまま）'
        items.append(it)
    tot = s['meta'].get('total')
    if tot and int(tot[0]) != counted:
        problems.append(f'{where}: 誌面の件数 {tot[0]} と書き写した件数 {counted} が違う')
    for kv in s['meta'].get('count', []):
        k, v = kv.split('=', 1)
        if by_cat.get(k, 0) != int(v):
            problems.append(f'{where}: 区分「{k}」誌面 {v} 件・書き写し {by_cat.get(k, 0)} 件')
    notes = [f'「{cfg["dayori"]}」{head["issue"][0]}の議決結果（{s["meta"]["pages"][0]}）を、画像にして目で読んで書き写した（{rel}）。議案番号は誌面に無い。']
    if s['meta'].get('span'):
        notes.append('会期：' + s['meta']['span'][0])
    if head.get('legend'):
        notes.append('凡例（誌面の文）：' + head['legend'][0])
    if any(len(c) > 1 and c[1] in rmap for _, c in s['rows']):
        notes.append('結果の欄は記号のまま（誌面の凡例：' + '／'.join(f'{k}＝{v}' for k, v in rmap.items()) + '）')
    notes += s['notes']
    return {'label': s['label'], 'year': s['year'],
            'source': {'file': head['file'][0], 'format': 'image-transcribed', 'sha256': None,
                       'kind': f'{cfg["dayori"]}{head["issue"][0]}の議決結果と賛否の表', 'fetched_at': cfg['fetched_at'],
                       'page_url': None, 'url': None, 'transcription': rel},
            'chair_seats': sorted({int(k) for it in items for k, v in it.get('votes', {}).items() if v['std'] == '議長'}),
            'notes': notes, 'members': members, 'items': items}


def issue_key(path):
    """ファイル名の先頭の数字（号）で並べる（新しい号が先）。会期は号の中の書き写しの順。"""
    m = re.match(r'\d+', os.path.basename(path))
    return int(m.group()) if m else -1


def main():
    area = sys.argv[1]
    cfg = json.load(open(os.path.join(ROOT, 'scripts', 'giketsu', 'cfg', f'dayori_tr_{area}.json'), encoding='utf-8'))
    base = os.path.join(ROOT, cfg['base'])
    man = {}
    for l in open(os.path.join(base, 'manifest.tsv'), encoding='utf-8-sig').read().splitlines():
        c = l.split('\t')
        if len(c) > 3:
            man[c[3]] = c
    sessions, problems = [], []
    for path in sorted(glob.glob(os.path.join(ROOT, 'data', 'giketsu', 'transcribe', area, '*.tsv')), key=issue_key, reverse=True):
        head, ss = parse(path)
        fn = head['file'][0]
        if fn not in man:
            problems.append(f'{os.path.basename(path)}: manifest.tsv に {fn} が無い')
            continue
        sha = hashlib.sha256(open(os.path.join(base, 'pdf', fn), 'rb').read()).hexdigest()
        for s in ss:
            x = build_session(path, head, s, cfg, problems)
            x['source'].update(sha256=sha, page_url=man[fn][1], url=man[fn][2])
            sessions.append(x)
    labels = [x['label'] for x in sessions]
    for l in sorted({l for l in labels if labels.count(l) > 1}):
        problems.append(f'会期名の重複：{l}')
    d = {'area_code': area, 'council': cfg['council'], 'schema': 'giketsu-v0-draft', 'granularity': cfg['granularity'],
         'roster_verified': False, 'legend_note': cfg['legend_note'], 'sessions': sessions}
    out = os.path.join(ROOT, 'data', 'giketsu', cfg['pref'], f'{area}.json')
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
        f.write('\n')
    print(len(sessions), '会期', sum(len(x['items']) for x in sessions), '項目',
          sum(it.get('bundled_count_orig', 1) for x in sessions for it in x['items']), '件',
          '議員別', sum(1 for x in sessions for it in x['items'] if it.get('votes')), '件')
    print('\n'.join(problems) or '点検：問題なし')


if __name__ == '__main__':
    main()
