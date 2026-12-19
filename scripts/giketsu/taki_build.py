"""多気町議会（244414）：会期ごとの「定例会報告」「臨時会報告」PDF（議案番号・件名・議決年月日・結果の表）から、議案×議決結果を取り込む（2026-12-04）。
議員別・会派別の賛否は資料に無い。
資料：町のサイトの定例会・臨時会の年ごとのページ（調査用の UA で取得。`_ai-out/giketsu-batch/mie/244414/`。manifest.tsv）。
会期名は PDF の冒頭の行（文書番号・日付・宛名の後にある号は、その行）（例「令和８年第３回多気町議会定例会報告」→「令和8年第3回定例会」）。
議決年月日の「〃」は上の行と同じ日（資料の記号の意味のまま）として日付を入れた。
使い方（リポジトリ直下）: python -X utf8 -I scripts\\giketsu\\taki_build.py
"""
import hashlib
import json
import os
import re
import unicodedata

import pdfplumber

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE = os.path.join(ROOT, '_ai-out', 'giketsu-batch', 'mie', '244414')
OUT = os.path.join(ROOT, 'data', 'giketsu', '24', '244414.json')


def nf(s):
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', s or ''))


def year_of(label):
    m = re.search(r'(平成|令和)(\d+|元)年', label)
    return (1988 if m.group(1) == '平成' else 2018) + (1 if m.group(2) == '元' else int(m.group(2)))


def main():
    rows = [l.split('\t') for l in open(os.path.join(BASE, 'manifest.tsv'), encoding='utf-8').read().splitlines() if l]
    sessions, report = [], []
    for r in rows:
        kind, ytitle, ltext, page_url, url, fn, sha = r[:7]
        f = os.path.join(BASE, 'pdf', fn)
        with pdfplumber.open(f) as pdf:
            lines = [nf(x) for x in (pdf.pages[0].extract_text() or '').split('\n')[:8]]
            head = next((x for x in lines if re.match(r'(平成|令和)(\d+|元)年(度)?第\d+回多気町議会(定例会|臨時会)', x)), lines[0])
            m = re.match(r'((?:平成|令和)(?:\d+|元)年)(?:度)?第(\d+)回多気町議会(定例会|臨時会)', head)
            if not m:
                report.append(f'1行目に会期名が無い\t{fn}\t{head}')
                continue
            label = f'{m.group(1)}第{m.group(2)}回{m.group(3)}'
            items, last_date = [], None
            for page in pdf.pages:
                for tb in page.extract_tables():
                    for c in tb:
                        c = [nf(x) for x in c]
                        if not c or not re.match(r'^(議案|請願|陳情|発議|意見書案|同意|諮問|報告|承認|選挙)第\d+号', c[0]):
                            continue
                        date = c[2] if len(c) > 2 else ''
                        if date == '〃':
                            date = last_date
                        elif date:
                            last_date = date
                        res = c[3] if len(c) > 3 else ''
                        items.append({'no': c[0], 'title': c[1], 'date': date or None, 'result_orig': res or None,
                                      'check': None if res else '結果の欄が空'})
        if not items:
            report.append(f'表を読めない\t{label}\t{fn}')
            continue
        notes = [] if '年度' not in head else [f'PDF の1行目は「{head}」（「年度」の字のまま。会期名は年の字にした）']
        sessions.append({'label': label, 'year': year_of(label),
                         'source': {'file': fn, 'format': 'text-pdf-table', 'sha256': sha,
                                    'kind': f'町公表「{ltext.split("(PDF")[0]}」（議案番号・件名・議決年月日・結果）', 'fetched_at': '2026-12-04',
                                    'page_url': page_url, 'url': url},
                         'members': [], 'notes': notes, 'items': items})
    labels = [s['label'] for s in sessions]
    dup = {x for x in labels if labels.count(x) > 1}
    if dup:
        report.append(f'同じ会期名が複数\t{sorted(dup)}')
    sessions.sort(key=lambda s: (s['year'], s['label'].endswith('定例会'), int(re.search(r'第(\d+)回', s['label']).group(1))), reverse=True)
    data = {'area_code': '244414', 'council': '多気町議会', 'schema': 'giketsu-v0-draft',
            'granularity': '議案×議決結果のみ（議員別の賛否なし）', 'roster_verified': None,
            'legend_note': '町公表の会期ごとの「定例会報告」「臨時会報告」PDF（議案番号・件名・議決年月日・結果）。議員別・会派別の賛否は資料に無い。議決年月日の「〃」は上の行と同じ日として入れた。',
            'sessions': sessions}
    open(OUT, 'w', encoding='utf-8').write(json.dumps(data, ensure_ascii=False, indent=1) + '\n')
    print('会期', len(sessions), '議案', sum(len(s['items']) for s in sessions))
    for s in sessions:
        print(s['label'], len(s['items']), s['source']['file'], s['notes'])
    print('\n'.join(report))


if __name__ == '__main__':
    main()
