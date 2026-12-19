"""幸田町議会（235016）の「賛否の分かれた議案」の議員別の賛否を取り込む（2026-12-06）。

資料：議会だより（号ごと・ページ範囲ごとのPDF）の議会の報告ページの表「賛否の分かれた議案（議案・請願・陳情）」。
  表＝1行目の見出し（議席番号 1…15・議長・議決結果（賛成：反対））、2行目の議員名（縦書き。セルの中が改行で1字ずつ）、
  3行目以降＝議案番号・件名・各議員の記号（〇賛成・×反対・ー議長）・結果「可決（14：1）」。賛否が分かれなかった議案は表に載らない。
読み方：
  - 会期名は、同じページの「12月議会のあらまし」の月と、ページ末の発行日（「2025. 1. 28発行」）から決める
    （発行月より後の月なら前年。例：2025年1月発行の「12月議会」＝2024年12月）。年は西暦で year に、名前は「令和6年12月議会」。
  - 議席の番号は見出しの番号（欠員などで飛ぶ号がある）。議長の列は議席番号の欄が「議長」。
  - 記号の意味はページに凡例が無いため、結果の括弧（賛成：反対）の数と記号の数が合うときだけ ○＝賛成・×＝反対 とする（合わなければ統一語なし・check）。
  - 件名の頭の「※１」「議員提出」は番号の欄の字（資料のまま no に残す）。
  - 見出しの形が違う号（古い号の表・文字が縦書きで崩れた号・表が取れない号）は取り込まず report.txt に出す（D-25）。
使い方（リポジトリ直下）: python -X utf8 -I scripts\\giketsu\\kota_build.py
"""
import hashlib
import json
import os
import re
import sys

import pdfplumber

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from aichipref_build import nf, nsp  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CFG = json.load(open(os.path.join(ROOT, 'scripts', 'giketsu', 'cfg', 'kota_235016.json'), encoding='utf-8'))
BASE = os.path.join(ROOT, CFG['dir'])
SYM = {'〇': '賛成', '○': '賛成', '×': '反対', '✕': '反対'}
DASH = ('ー', '−', '－', '―', '-')


def c(x):
    return re.sub(r'\s*\n\s*', '', nf(x or '')).strip()


def transcribed(fn, man):
    """data/giketsu/transcribe/235016/<PDF名>.tsv（画像を目で読んで書き写した表）から会期を作る。"""
    tp = os.path.join(ROOT, 'data', 'giketsu', 'transcribe', CFG['area_code'], fn.replace('.pdf', '.tsv'))
    head, rows = {}, []
    for l in open(tp, encoding='utf-8').read().splitlines():
        if l.startswith('#'):
            k, v = l[1:].split('\t', 1)
            head[k] = v
        elif l and not l.startswith('番号\t'):
            rows.append(l.split('\t'))
    seats = [(int(a), b) for a, b in (x.split('|') for x in head['seats'].split(','))]
    cs, cname, crole = head['chair'].split('|')
    members = [{'seat': s, 'name': n, 'group': None, 'vacant': False} for s, n in seats]
    members.append({'seat': int(cs), 'name': cname, 'group': None, 'vacant': False, 'role_orig': crole})
    items = []
    for no, title, res, tally, sym in rows:
        assert len(sym) == len(seats), (fn, no, len(sym), len(seats))
        votes, cnt = {}, {}
        for (s, _), o in zip(seats, sym):
            votes[str(s)] = {'orig': o, 'std': SYM[o]}
            cnt[SYM[o]] = cnt.get(SYM[o], 0) + 1
        votes[cs] = {'orig': 'ー', 'std': '議長'}
        a, b = (int(x) for x in tally.split(':'))
        assert (cnt.get('賛成', 0), cnt.get('反対', 0)) == (a, b), (fn, no, cnt, tally)
        items.append({'no': no, 'title': title, 'category': None, 'result_orig': res, 'check': None,
                      'tally_orig': f'{a}：{b}', 'votes': votes, 'counts': cnt})
    path = os.path.join(BASE, 'pdf', fn)
    r0 = man.get(fn, ['', '', '', fn])
    fmt = 'image-transcribed'
    return {'label': head['label'], 'year': int(head['year']), 'chair_seats': [int(cs)],
            'source': {'file': fn, 'format': fmt, 'sha256': hashlib.sha256(open(path, 'rb').read()).hexdigest(),
                       'kind': f'幸田町議会だより{head["issue"]}の「賛否の分かれた議案」の表（目で読んで書き写した）', 'fetched_at': CFG['fetched_at'],
                       'page_url': r0[1], 'url': r0[2], 'issue': head['issue'], 'issued': head['issued']},
            'members': members,
            'notes': ['議会だよりの「賛否の分かれた議案」の表。賛否が分かれなかった議案は表に載らない。', head['note'] + '。', f'会期の月：{head["month_src"]}。'],
            'items': items}


def main():
    man = {l.split('\t')[3]: l.split('\t') for l in open(os.path.join(BASE, 'manifest.tsv'), encoding='utf-8').read().splitlines() if l.strip()}
    report, sessions = [], {}
    for fn in CFG.get('transcribed', []):              # 目で読んで書き写した号（2026-12-10）
        s = transcribed(fn, man)
        if s['label'] in sessions:
            report.append(f'同じ会期が複数の号に出る（先の号を残す）\t{s["label"]}\t{s["source"]["issue"]}')
            continue
        sessions[s['label']] = s
    for fn in CFG['files']:
        path = os.path.join(BASE, 'pdf', fn)
        if not os.path.exists(path):
            report.append(f'PDFが無い\t{fn}')
            continue
        if fn in CFG.get('transcribed', []):
            continue
        r0 = man.get(fn, ['', '', '', fn])
        issue = re.search(r'議会だよ(?:り)?(\d+)号', nf(r0[0]))
        issue = ('議会だより' + issue.group(1) + '号') if issue else fn
        with pdfplumber.open(path) as pdf:
            text = nf('\n'.join(pg.extract_text() or '' for pg in pdf.pages))
            tabs = [t for pg in pdf.pages for t in pg.extract_tables() if len(t) >= 3 and len(t[0]) >= 16 and '議席番号' in nsp(t[0][2] or '')]
            if not tabs:
                report.append(f'取り込まず：見出し（議席番号）の形の表が取れない\t{issue}\t{fn}')
                continue
            t = tabs[0]
            pm = re.search(r'(\d{4})\.\s*(\d+)\.\s*(\d+)\s*発行', text)
            sm = re.search(r'(\d+)月議会', text)
            mh = CFG.get('month_heading', {}).get(fn)   # 見出しの月が文字の改行・画像で読めない号（根拠は設定に書く）
            if mh and not sm:
                sm = re.match(r'(\d+)', str(mh[0]))
            if not (pm and sm):                      # 同じ号の別のページのPDFから探す
                mi = re.search(r'議会だよ(?:り)?(\d+)号', nf(r0[0]))
                for o in man.values():
                    if mi and re.search(r'議会だよ(?:り)?' + mi.group(1) + r'号', nf(o[0])) and o[3] != fn and os.path.exists(os.path.join(BASE, 'pdf', o[3])):
                        try:
                            with pdfplumber.open(os.path.join(BASE, 'pdf', o[3])) as q:
                                tt = nf(chr(10).join(pg.extract_text() or '' for pg in q.pages))
                        except Exception:
                            continue
                        pm = pm or re.search(r'(\d{4})\.\s*(\d+)\.\s*(\d+)\s*発行', tt)
                        sm = sm or re.search(r'(\d+)月議会', tt)
                        if pm and sm:
                            break
            if not (pm and sm):
                report.append(f'取り込まず：会期の月または発行日が読めない\t{issue}\t{fn}')
                continue
            py, pmn, smn = int(pm.group(1)), int(pm.group(2)), int(sm.group(1))
            sy = py if smn <= pmn else py - 1
            ry = sy - 2018
            label = f'令和{ry}年{smn}月議会' if ry > 1 else f'令和元年{smn}月議会'
            head = [nsp(x) for x in t[0]]
            names = [c(x) for x in t[1]]
            cols = [i for i in range(3, len(head) - 1) if head[i]]
            seats = {i: (int(head[i]) if head[i].isdigit() else None) for i in cols}
            chair_i = next((i for i in cols if head[i] == '議長'), None)
            members, idx = [], {}
            for i in cols:
                if i == chair_i:
                    continue
                members.append({'seat': seats[i], 'name': nsp(names[i]) or None, 'group': None, 'vacant': False})
                idx[i] = seats[i]
            items = []
            for r in t[3:] if nsp(t[2][0]).startswith('議案') else t[2:]:
                if not r or not c(r[1]) or nsp(r[0]) in ('議案', '議案等'):
                    continue
                res = c(r[-1])
                rm = re.match(r'^(.*?)[（(]\s*(\d+)\s*[：:]\s*(\d+)\s*[）)]$', res)
                it = {'no': nsp(r[0].replace('\n', ' ')), 'title': c(r[1]), 'category': None, 'result_orig': re.sub(r'\s+', '',(rm.group(1) if rm else res)) or None,
                      'check': None}
                votes, cnt, other = {}, {}, 0
                for i in cols:
                    o = nsp(r[i]) if i < len(r) else ''
                    if i == chair_i:
                        votes[str(len(members) + 1)] = {'orig': o or None, 'std': '議長' if o in DASH else None}
                        continue
                    s = SYM.get(o)
                    votes[str(seats[i])] = {'orig': o or None, 'std': s}
                    if s:
                        cnt[s] = cnt.get(s, 0) + 1
                    else:
                        other += 1
                if rm:
                    it['tally_orig'] = f'{rm.group(2)}：{rm.group(3)}'
                    if (cnt.get('賛成', 0), cnt.get('反対', 0)) != (int(rm.group(2)), int(rm.group(3))):
                        it['check'] = f'記号の数（賛成{cnt.get("賛成", 0)}・反対{cnt.get("反対", 0)}）が結果の括弧の数（賛成{rm.group(2)}・反対{rm.group(3)}）と合わない'
                        for v in votes.values():
                            if v['std'] in ('賛成', '反対'):
                                v['std'] = None
                        cnt = {}
                else:
                    it['check'] = '機械が結果の括弧（賛成：反対）を読めなかった'
                it['votes'], it['counts'] = votes, cnt
                items.append(it)
            if label in sessions:
                report.append(f'同じ会期が複数の号に出る（先の号を残す）\t{label}\t{issue}')
                continue
            chair_seat = len(members) + 1
            sessions[label] = {'label': label, 'year': sy, 'chair_seats': [chair_seat] if chair_i else [],
                               'source': {'file': fn, 'format': 'text-pdf-table', 'sha256': hashlib.sha256(open(path, 'rb').read()).hexdigest(),
                                          'kind': f'幸田町議会だより{issue}の「賛否の分かれた議案」の表', 'fetched_at': CFG['fetched_at'],
                                          'page_url': r0[1], 'url': r0[2], 'issue': issue, 'issued': f'{pm.group(1)}.{pm.group(2)}.{pm.group(3)}'},
                               'members': members + ([{'seat': chair_seat, 'name': None, 'group': None, 'vacant': False, 'role_orig': '議長（列の見出し「議長」。氏名は表に無い）'}] if chair_i else []),
                               'notes': ['議会だよりの「賛否の分かれた議案」の表。賛否が分かれなかった議案は表に載らない。'] + ([f'会期の月：{mh[1]}'] if mh else []), 'items': items}
    out = sorted(sessions.values(), key=lambda s: (s['year'], int(re.search(r'年(\d+)月', s['label']).group(1))), reverse=True)
    data = {'area_code': CFG['area_code'], 'council': CFG['council'], 'schema': 'giketsu-v0-draft', 'granularity': CFG['granularity'],
            'roster_verified': False, 'legend_note': CFG['legend_note'], 'sessions': out}
    open(os.path.join(ROOT, CFG['out']), 'w', encoding='utf-8').write(json.dumps(data, ensure_ascii=False, indent=1) + '\n')
    open(os.path.join(BASE, 'report.txt'), 'w', encoding='utf-8').write('\n'.join(report) + '\n')
    print('\n'.join(report))
    print('会期', len(out), '件', sum(len(s['items']) for s in out), 'check', sum(1 for s in out for it in s['items'] if it['check']))


if __name__ == '__main__':
    main()
