"""大口町議会（233617）の議決結果を取り込む（2026-12-06）。

資料：町議会サイトの「議案、議決結果一覧」（2739.htm＝現在の年）と年ごとのページ「令和N年議決結果一覧」。
  ページに「令和８年第６回大口町議会定例会」の見出しがあり、その下の表＝議案番号・提出日・件名・提案者・議決日・審議結果・備考。
  議員別の賛否・会派別の態度は資料に無い。件名の末尾の「（58KB）」は議案本文PDFのファイルの大きさで、件名から外す。
  議決日・審議結果の欄が空の議案は会期が進行中で議決前の可能性があり、結果を空にして check に書く（推定で埋めない。D-25）。
使い方（リポジトリ直下）: python -X utf8 -I scripts\giketsu\oguchi_build.py
"""
import glob
import hashlib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from amacity_build import grid  # noqa: E402
from aichipref_build import nf, nsp  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CFG = json.load(open(os.path.join(ROOT, 'scripts', 'giketsu', 'cfg', 'oguchi_233617.json'), encoding='utf-8'))
BASE = os.path.join(ROOT, CFG['dir'])
ERA = {'平成': 1988, '令和': 2018}
HEAD = re.compile(r'(令和|平成)([０-９0-9]+|元)年第([０-９0-9]+)回大口町議会(定例会|臨時会)')


def main():
    report, sessions = [], {}
    for path in sorted(glob.glob(os.path.join(BASE, 'pages', '*.htm'))):
        fn = os.path.basename(path)
        raw = open(path, 'rb').read().decode('utf-8', errors='replace')
        if len(raw) < 1000:
            continue
        marks = [(m.start(), 'H', m) for m in HEAD.finditer(raw)] + [(m.start(), 'T', m) for m in re.finditer(r'<table[^>]*>.*?</table>', raw, re.S)]
        cur = None
        for _, kind, m in sorted(marks, key=lambda x: x[0]):
            if kind == 'H':
                cur = m
                continue
            g = grid(m.group(0))
            if cur is None or not g or not g[0] or not nsp(g[0][0]).startswith('議案番号') or len(g[0]) < 6:
                continue
            e, y, n, k = cur.group(1), nf(cur.group(2)), nf(cur.group(3)), cur.group(4)
            year = ERA[e] + (1 if y == '元' else int(y))
            label = f'{e}{y}年第{n}回{k}'
            if label in sessions:
                report.append(f'同じ会期の表が複数\t{label}\t{fn}')
                continue
            items = []
            for r in g[1:]:
                if len(r) < 6 or not nsp(r[0]):
                    continue
                title = re.sub(r'[（(]\s*\d+\s*KB\s*[）)]\s*$', '', nf(r[2]).strip()).strip()
                res = nf(r[5]).strip() or None
                it = {'no': nsp(r[0]), 'title': title, 'category': None, 'proposer': nf(r[3]).strip() or None, 'result_orig': res, 'check': None}
                for key, col in (('introduced_orig', 1), ('date_orig', 4)):
                    v = nsp(r[col])
                    if v:
                        it[key] = v
                dm = re.match(r'^(\d+)月(\d+)日$', nsp(r[4]))
                if dm:
                    it['date'] = f'{year:04d}-{int(dm.group(1)):02d}-{int(dm.group(2)):02d}'
                if len(r) > 6 and nf(r[6]).strip():
                    it['remarks_orig'] = nf(r[6]).strip()
                if res is None:
                    it['check'] = '機械が審議結果を見つけられなかった（資料の審議結果の欄が空。会期が進行中で議決前の可能性）'
                items.append(it)
            sessions[label] = {'label': label, 'year': year, 'source': {'file': fn, 'format': 'html-table', 'sha256': hashlib.sha256(raw.encode('utf-8')).hexdigest(),
                               'kind': '町議会公表「議案、議決結果一覧」の表（議案番号・提出日・件名・提案者・議決日・審議結果・備考）', 'fetched_at': CFG['fetched_at'],
                               'page_url': CFG['site'] + fn, 'url': CFG['site'] + fn},
                               'members': [], 'notes': ['議員別の賛否・会派別の態度は資料に無い。'], 'items': items}
    out = sorted(sessions.values(), key=lambda s: (s['year'], int(re.search(r'第(\d+)回', s['label']).group(1))), reverse=True)
    data = {'area_code': CFG['area_code'], 'council': CFG['council'], 'schema': 'giketsu-v0-draft', 'granularity': CFG['granularity'],
            'roster_verified': None, 'legend_note': CFG['legend_note'], 'sessions': out}
    open(os.path.join(ROOT, CFG['out']), 'w', encoding='utf-8').write(json.dumps(data, ensure_ascii=False, indent=1) + '\n')
    open(os.path.join(BASE, 'report.txt'), 'w', encoding='utf-8').write('\n'.join(report) + '\n')
    print('\n'.join(report))
    print('会期', len(out), '件', sum(len(s['items']) for s in out), 'check', sum(1 for s in out for it in s['items'] if it['check']))


if __name__ == '__main__':
    main()
