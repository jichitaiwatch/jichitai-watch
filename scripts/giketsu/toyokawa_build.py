"""豊川市議会（232076）の議決結果を取り込む（2026-12-06）。

資料：市議会サイトの会期ごとのページ（例 .../shigikai/1_2/16001.html）にある表「令和N年第M回定例会審議状況一覧」
  列＝議案番号・件名・上程日・付託委員会（審査結果）・議決年月日・議決結果。議員別の賛否・会派別の態度は無い。
  議案番号は「1」「報告24」「認定1」「同意8」「諮問2」「請願10」「議発1」「決議1」「意見1」「追加議案」など資料の字のまま。
  件名のセルには議案本文のPDFへのリンク名「(PDFファイル:396.8KB)」が付く。件名はその前まで（決算は「…の認定について」まで）。
  議決結果の欄が空の行（会期が進行中で議決前）は結果を空にして check に書く（推定で埋めない。D-25）。
保存物の PDF（議案本文・予算書・陳情の取り扱いと審査結果）は読まない。陳情は各派交渉会が「聞きおく」と決める扱いで議決ではないため。
使い方（リポジトリ直下）: python -X utf8 -I scripts\\giketsu\\toyokawa_build.py
"""
import glob
import hashlib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from aichipref_build import html_tables, nf, nsp  # 同じ置き場の部品（表の結合セルを展開する）

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CFG = json.load(open(os.path.join(ROOT, 'scripts', 'giketsu', 'cfg', 'toyokawa_232076.json'), encoding='utf-8'))
BASE = os.path.join(ROOT, CFG['dir'])
ERA = {'平成': 1988, '令和': 2018}
CAT = [('報告', '報告'), ('認定', '決算認定'), ('同意', '同意'), ('諮問', '諮問'), ('請願', '請願'), ('議発', '議員発議'), ('決議', '決議'), ('意見', '意見書'), ('追加議案', '追加議案')]


def title_of(cell):
    t = nf(cell)
    part = re.sub(r'\s*\(PDF[^)]*\)', '', t.split('(PDFファイル')[0]).strip()
    if t.count('(PDFファイル') >= 2:           # 決算：「…の認定について 令和7年度…決算書(PDFファイル…) 1号（3～15ページ）…」
        m = re.match(r'^(.*?について)', part)
        if m:
            part = m.group(1)
    return part


def jdate(s):
    m = re.match(r'^(令和|平成)(\d+|元)年(\d+)月(\d+)日', nf(s).strip())
    if not m:
        return None
    y = ERA[m.group(1)] + (1 if m.group(2) == '元' else int(m.group(2)))
    return f'{y:04d}-{int(m.group(3)):02d}-{int(m.group(4)):02d}'


def main():
    man = {}
    for l in open(os.path.join(BASE, 'manifest.tsv'), encoding='utf-8').read().splitlines():
        if l.strip():
            p = l.split('\t')
            man.setdefault(os.path.basename(p[1]), p[1])
    sessions, report = [], []
    for path in sorted(glob.glob(os.path.join(BASE, 'pages', '*.html'))):
        pname = os.path.basename(path)
        tabs = [(c, g) for c, g in html_tables(path) if '審議状況' in c]
        if not tabs:
            continue
        cap, grid = tabs[0]
        m = re.match(r'^(令和|平成)(\d+)年第(\d+)回(定例会|臨時会)', cap)
        if not m:
            report.append(f'会期名が読めない\t{pname}\t{cap}')
            continue
        label = m.group(0)
        year = ERA[m.group(1)] + int(m.group(2))
        items = []
        for r in grid[1:]:
            if len(r) < 6 or not r[1]:
                report.append(f'行が6列に満たない\t{label}\t{r}')
                continue
            no = nf(r[0]).strip()
            cat = '議案' if re.fullmatch(r'\d+', no) else next((c for p, c in CAT if no.startswith(p)), None)
            if cat is None:
                report.append(f'種別の分からない番号（そのまま取り込む）\t{label}\t{no}')
            com = nf(r[3]).strip()
            cm = re.match(r'^(.*?)\s*[（(]\s*(.*?)\s*[）)]\s*$', com)
            committee, comres = (cm.group(1).strip(), cm.group(2).strip()) if cm else (com or None, None)
            res = nf(r[5]).strip() or None
            it = {'no': no, 'title': title_of(r[1]), 'category': cat, 'committee': committee, 'result_orig': res,
                  'check': None}
            if comres:
                it['committee_result_orig'] = comres
            d = jdate(r[4])
            if d:
                it['date_orig'] = nf(r[4]).strip()
                it['date'] = d
            u = nf(r[2]).strip()
            if u:
                it['introduced_orig'] = u
            if res is None:
                it['check'] = '機械が議決結果を見つけられなかった（資料の議決結果の欄が空。会期が進行中で議決前の可能性）'
            items.append(it)
        raw = open(path, 'rb').read()
        notes = ['議決結果の欄は資料の字のまま。議員別の賛否・会派別の態度は資料に無い。']
        if any('※' in (it['result_orig'] or '') for it in items):     # 結果の欄の「※」は表の下の注記（資料の文）を付ける
            for mm in re.finditer(r'※([^<]{10,400})', raw.decode('utf-8')):
                if '議案' in mm.group(1) and '特別多数' in mm.group(1):
                    notes.append('結果の欄の「※」の注記（資料の文）：※' + nf(mm.group(1)).strip())
                    nn = re.match(r'第(\d+)号議案', nf(mm.group(1)))
                    for it in items:
                        if '※' in (it['result_orig'] or '') and nn and it['no'] != nn.group(1):
                            it['check'] = f'結果の欄の「※」は番号「{it["no"]}」の行に付くが、表の下の注記の文は「第{nn.group(1)}号議案」について書いている（資料の字のまま。どちらが正しいかは機械では決めない）'
        sessions.append({'label': label, 'year': year,
                         'source': {'file': pname, 'format': 'html-table', 'sha256': hashlib.sha256(raw).hexdigest(),
                                    'kind': '市議会公表の会期ごとのページ「提出議案の審議状況」の表（議案番号・件名・上程日・付託委員会（審査結果）・議決年月日・議決結果）',
                                    'fetched_at': CFG['fetched_at'], 'page_url': man.get(pname), 'url': man.get(pname)},
                         'members': [], 'notes': notes,
                         'items': items})
    sessions.sort(key=lambda s: (s['year'], int(re.search(r'第(\d+)回', s['label']).group(1))), reverse=True)
    data = {'area_code': CFG['area_code'], 'council': CFG['council'], 'schema': 'giketsu-v0-draft', 'granularity': CFG['granularity'],
            'roster_verified': None, 'legend_note': CFG['legend_note'], 'sessions': sessions}
    open(os.path.join(ROOT, CFG['out']), 'w', encoding='utf-8').write(json.dumps(data, ensure_ascii=False, indent=1) + '\n')
    open(os.path.join(BASE, 'report.txt'), 'w', encoding='utf-8').write('\n'.join(report) + '\n')
    print('\n'.join(report))
    print('会期', len(sessions), '件', sum(len(s['items']) for s in sessions), 'check', sum(1 for s in sessions for it in s['items'] if it['check']))


if __name__ == '__main__':
    main()
