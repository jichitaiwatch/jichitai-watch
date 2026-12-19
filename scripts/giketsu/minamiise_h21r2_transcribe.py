"""南伊勢町議会（244724）：平成21年第2回臨時会の審議結果 PDF（1件・文字の読み取り部品が表を読めない）を、画像で読んで足す（2026-12-13）。

同じ年の第7回臨時会（dai7.pdf）は、議案番号の無い選挙・選任の行だけなので、この議会の扱いどおり取り込まない。
使い方（リポジトリ直下）: python -X utf8 -I scripts\\giketsu\\minamiise_h21r2_transcribe.py
"""
import hashlib
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, '_ai-out', 'am-new-input', '244724', 'pdf', 'H21dai2_rinji.pdf')
OUT = os.path.join(ROOT, 'data', 'giketsu', '24', '244724.json')

d = json.load(open(OUT, encoding='utf-8'))
sha = hashlib.sha256(open(SRC, 'rb').read()).hexdigest()
if not any(s['source']['sha256'] == sha for s in d['sessions']):
    d['sessions'].append({
        'label': '平成21年第2回臨時会', 'year': 2009,
        'source': {'file': 'H21dai2_rinji.pdf', 'format': 'text-pdf-table', 'sha256': sha,
                   'kind': '町公表の年ごとの「審議結果」のページにある会期ごとの審議結果・議決結果 PDF', 'fetched_at': '2026-12-12',
                   'page_url': 'https://www.town.minamiise.lg.jp/admin/shoshiki/gikaijimu/shingikekka/h21/350.html',
                   'url': 'https://www.town.minamiise.lg.jp/material/files/group/16/H21dai2_rinji.pdf'},
        'notes': ['画像で読んで書き写した（2026-12-13）。議案番号の欄は資料で「議案第46番号」と印字されている（そのまま）'],
        'members': [],
        'items': [{'no': '議案第46番号', 'title': '南伊勢町営バス条例の一部を改正する条例について', 'date': '3月30日',
                   'result_orig': '可決', 'check': None}],
    })
    open(OUT, 'w', encoding='utf-8', newline='\n').write(json.dumps(d, ensure_ascii=False, indent=1) + '\n')
    print('足した 1件 →', len(d['sessions']), '会期')
