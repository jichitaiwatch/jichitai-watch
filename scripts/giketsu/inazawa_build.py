"""稲沢市議会（232203）の議決結果と賛否を取り込む（2026-12-06）。

資料：市議会サイトの会期ごとの2種類のページ。
  ①「令和N年第M回稲沢市議会X月定例会議決結果」＝表「市長提出一覧」「請願一覧」「意見書一覧」「決議一覧」「発議一覧」「同意案一覧」など
     （議案番号・件名・議決年月日・議決結果。結果は「全会一致 可決」「賛成多数 可決」「賛成少数 不採択」「継続審査」「報告」など）
  ②「…議決結果 賛否表」＝議員名の行 × 議案番号の列の表（賛成・反対・欠席・「ー」）。ページ冒頭の注記
     「※全員が賛成した議案は記載を省略しています。※○○議員は議長職のため、採決には加わりません。」
     → 賛否表に載るのは賛否が分かれた議案だけ（全員賛成の議案は載らない）。「ー」は注記の議長の議員の列のとき「議長」とする。
読み方：
  - 結果の語は先頭の「全会一致／全員賛成／賛成多数／賛成少数」を vote_form_orig に、残りを result_orig に分ける（空白の有無の違いは同じものとして扱う）。
  - 賛否表の列見出し「議案第N号」「議案第N号～第M号」「認定第 NーM号」「議案第N～M号」は番号を展開し、（種別，番号）で結果の表の行に結び付ける。
    範囲の列は、範囲の中の議案すべてに同じ賛否を付け、item.notes に「賛否表は範囲で1列」と書く。
  - 賛否表の議員の並び（行の順）を席の番号とする（会派の情報は資料に無いので group は空）。議員名の空白の違いは同じ人とする。
  - 結びつかなかった列・賛否が分かれたはずの議案（賛成多数・賛成少数）に賛否が付かなかったものは report.txt と check に出す（D-25）。
使い方（リポジトリ直下）: python -X utf8 -I scripts\\giketsu\\inazawa_build.py
"""
import glob
import hashlib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from aichipref_build import html_tables, nf, nsp  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CFG = json.load(open(os.path.join(ROOT, 'scripts', 'giketsu', 'cfg', 'inazawa_232203.json'), encoding='utf-8'))
BASE = os.path.join(ROOT, CFG['dir'])
ERA = {'平成': 1988, '令和': 2018}
FORMS = ('全会一致', '全員賛成', '賛成多数', '賛成少数')
PFX = {'意見書': '意見書案'}


def title_of(h):
    m = re.search(r'<title>(.*?)</title>', h, re.S)
    return re.sub(r'\s+', ' ', m.group(1)).strip() if m else ''


def key_of(no):
    """「議案第98号」→('議案',98)。範囲は展開して列で返す。"""
    s = nsp(no)
    s = s.replace('ー', '-').replace('～', '~').replace('〜', '~').replace('―', '-').replace('－', '-')
    m = re.match(r'^([^\d第]*)第?(\d+)(?:号)?(?:[~-]第?(\d+)号?)$', s)
    if m:
        pfx = PFX.get(m.group(1), m.group(1))
        return [(pfx, n) for n in range(int(m.group(2)), int(m.group(3)) + 1)], True
    m = re.match(r'^([^\d第]*)第(\d+)号$', s)
    if m:
        return [(PFX.get(m.group(1), m.group(1)), int(m.group(2)))], False
    return [], False


def split_result(cell):
    c = nsp(cell)
    for f in FORMS:
        if c.startswith(f):
            return f, c[len(f):] or None
    return None, c or None


def main():
    sess = {}
    for path in sorted(glob.glob(os.path.join(BASE, 'pages', '0*.html'))):
        h = open(path, encoding='utf-8').read()
        t = title_of(h)
        m = re.match(r'^(令和|平成)(\d+)年第(\d+)回稲沢市議会(\d+)月(定例会|臨時会)議決結果(\s*賛否表)?', t)
        if not m:
            continue
        label = f'{m.group(1)}{m.group(2)}年第{m.group(3)}回{m.group(4)}月{m.group(5)}'
        s = sess.setdefault(label, {'year': ERA[m.group(1)] + int(m.group(2)), 'res': [], 'vote': []})
        s['vote' if m.group(6) else 'res'].append(path)
    report, sessions = [], []
    for label, s in sess.items():
        if not s['res']:
            report.append(f'結果のページが無い会期（賛否表だけ・取り込まず）\t{label}')
            continue
        if len(s['res']) > 1 or len(s['vote']) > 1:
            report.append(f'同じ会期のページが複数\t{label}\t{[os.path.basename(p) for p in s["res"] + s["vote"]]}')
        items = []
        for path in s['res']:
            for cap, grid in html_tables(path):
                if not grid or len(grid[0]) != 4:
                    continue
                for r in grid[1:]:
                    if len(r) < 4 or not r[1]:
                        continue
                    form, res = split_result(r[3])
                    it = {'no': nsp(r[0]), 'title': nf(r[1]), 'category': cap.replace('一覧', '') or None, 'result_orig': res, 'check': None}
                    if form:
                        it['vote_form_orig'] = form
                    d = re.match(r'^(\d+)月(\d+)日$', nsp(r[2]))
                    if d:
                        it['date_orig'] = nsp(r[2])
                        it['date'] = f'{s["year"]:04d}-{int(d.group(1)):02d}-{int(d.group(2)):02d}'
                    elif nsp(r[2]) not in ('', 'ー', '－', '-', '―'):
                        it['check'] = f'議決年月日の欄が日付として読めない（資料の字：{nf(r[2])}）'
                    elif nsp(r[2]):
                        it['date_orig'] = nsp(r[2])
                    if res is None or res not in ('可決', '否決', '不採択', '採択', '認定', '同意', '承認', '継続審査', '報告', 'ー', '－', '-', '―', '不認定', '不同意', '不承認'):
                        it['check'] = (it['check'] + '／' if it['check'] else '') + f'結果の語が見慣れない字のまま（資料の字：{nf(r[3])}）'
                    items.append(it)
        members, chair, vcols = [], None, {}
        votes_src = None
        if s['vote']:
            vp = s['vote'][0]
            vh = open(vp, encoding='utf-8').read()
            cm = re.search(r'※\s*([^※。、]{1,12}?)議員は[^※。]{0,20}?議長[^※。]{0,12}?採決には加わり', nf(re.sub(r'<[^>]+>', ' ', vh)))
            chair = nsp(cm.group(1)) if cm else None
            for cap, grid in html_tables(vp):
                if '賛否表' not in cap or not grid:
                    continue
                for i, r in enumerate(grid[1:]):
                    members.append({'seat': i + 1, 'name': nsp(r[0]), 'group': None, 'vacant': False})
                for ci, hd in enumerate(grid[0][1:], start=1):
                    keys, rng = key_of(hd)
                    if not keys:
                        report.append(f'賛否表の列見出しが読めない\t{label}\t{hd}')
                        continue
                    col = {str(i + 1): r[ci] for i, r in enumerate(grid[1:])}
                    for k in keys:
                        vcols[k] = (col, hd, rng)
            votes_src = {'file': os.path.basename(vp), 'format': 'html-table', 'sha256': hashlib.sha256(open(vp, 'rb').read()).hexdigest(),
                         'page_url': CFG['site'] + os.path.basename(vp), 'url': CFG['site'] + os.path.basename(vp), 'fetched_at': CFG['fetched_at'],
                         'kind': '市議会公表「議決結果 賛否表」（議員名×議案番号。賛否が分かれた議案のみ）'}
        chair_seats = [m['seat'] for m in members if m['name'] == chair] if chair else []
        used = set()
        for it in items:
            k = key_of(it['no'])[0]
            k = k[0] if k else None
            if k in vcols:
                col, hd, rng = vcols[k]
                used.add(k)
                v, cnt = {}, {}
                for seat, val in col.items():
                    o = nsp(val)
                    std = {'賛成': '賛成', '反対': '反対', '欠席': '欠席'}.get(o)
                    if o in ('ー', '-', '―', '－') and int(seat) in chair_seats:
                        std = '議長'
                    v[seat] = {'orig': o or None, 'std': std}
                    if std:
                        cnt[std] = cnt.get(std, 0) + 1
                it['votes'], it['counts'] = v, cnt
                if rng:
                    it['notes'] = [f'賛否表の列見出し「{nf(hd)}」は範囲で1列。範囲の中の議案に同じ賛否を付けた。']
                for seat, val in v.items():
                    if val['std'] is None and val['orig']:
                        it['check'] = (it['check'] + '／' if it['check'] else '') + f'賛否表の席{seat}の字「{val["orig"]}」は統一語にしていない'
                        break
            elif it.get('vote_form_orig') in ('賛成多数', '賛成少数'):
                why = '機械が賛否表に該当の列を見つけられなかった' if s['vote'] else '保存した資料にこの会期の賛否表のページが無い（機械が探せた範囲に無い）'
                it['check'] = (it['check'] + '／' if it['check'] else '') + why + '（結果が賛成多数・賛成少数だが賛否が付いていない）'
                report.append(f'賛否が分かれたはずの議案に賛否が付かない\t{label}\t{it["no"]}')
        for k in vcols:
            if k not in used:
                report.append(f'賛否表の列に対応する結果の行が無い\t{label}\t{k}')
        p0 = s['res'][0]
        src = {'file': os.path.basename(p0), 'format': 'html-table', 'sha256': hashlib.sha256(open(p0, 'rb').read()).hexdigest(),
               'kind': '市議会公表「議決結果」（議案番号・件名・議決年月日・議決結果）', 'fetched_at': CFG['fetched_at'],
               'page_url': CFG['site'] + os.path.basename(p0), 'url': CFG['site'] + os.path.basename(p0)}
        if votes_src:
            src['votes_source'] = votes_src
        sessions.append({'label': label, 'year': s['year'], 'source': src, 'chair_seats': chair_seats, 'members': members,
                         'notes': ['賛否表に載るのは賛否が分かれた議案のみ（資料の注記「全員が賛成した議案は記載を省略しています」）。' + (f'議長職の議員（資料の注記）：{chair}。' if chair else '')],
                         'items': items})
    sessions.sort(key=lambda x: (x['year'], int(re.search(r'第(\d+)回', x['label']).group(1))), reverse=True)
    data = {'area_code': CFG['area_code'], 'council': CFG['council'], 'schema': 'giketsu-v0-draft', 'granularity': CFG['granularity'],
            'roster_verified': False, 'legend_note': CFG['legend_note'], 'sessions': sessions}
    open(os.path.join(ROOT, CFG['out']), 'w', encoding='utf-8').write(json.dumps(data, ensure_ascii=False, indent=1) + '\n')
    open(os.path.join(BASE, 'report.txt'), 'w', encoding='utf-8').write('\n'.join(report) + '\n')
    print('\n'.join(report))
    print('会期', len(sessions), '件', sum(len(x['items']) for x in sessions), 'check', sum(1 for x in sessions for it in x['items'] if it['check']),
          '賛否つき', sum(1 for x in sessions for it in x['items'] if it.get('votes')))


if __name__ == '__main__':
    main()
