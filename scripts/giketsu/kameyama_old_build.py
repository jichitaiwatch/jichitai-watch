"""亀山市議会（242101）：平成28〜令和2年の「議員別表決結果一覧表」の抜け会期を読む（2026-12-12）。
cell_symbol_import.py の設定の形に合わない表（左端に空の列があり、議席番号の行と氏名の行が分かれる）用。
表の形：氏名の行＝2列目が「議員名議案名／請願名」。議案の行＝2列目が議案番号、3列目が件名、右端の氏名の数だけが賛否。
修正案の採決は、番号の無い行に区分（修正部分を除く 等）が入る。番号・件名は上の行のもので、区分は note に残す。
入力：_ai-out/am-new-input/242101/manifest.tsv と pdf/　出力：同じ場所の out_old.json（会期の一覧）
使い方（リポジトリ直下）: python -X utf8 -I scripts\\giketsu\\kameyama_old_build.py
"""
import json
import os
import re
import unicodedata

import pdfplumber

BASE = os.path.join('_ai-out', 'am-new-input', '242101')
FILES = ['hyouketukekka280926.pdf', 'hyouketukekka3003.pdf', 'hyouketukekka3006.pdf',
         'hyouketukekka3103.pdf', 'hyouketu_r0106.pdf', 'hyouketu_r0203-hogo.pdf']
STD = {'賛': '賛成', '反': '反対', '欠': '欠席', '除': '除斥', '棄': '棄権', '退': '退席'}
NO = re.compile(r'^(議案|認定|委員会提出議案|議員提出議案|同意|諮問|請願|発議|報告|承認|選挙|決議)第\d+号')


def squash(s):
    return re.sub(r'\s+', '', s or '')


def main():
    rows = [l.split('\t') for l in open(os.path.join(BASE, 'manifest.tsv'), encoding='utf-8').read().split('\n') if l]
    by_file = {r[3]: r for r in rows}
    sessions = []
    for fn in FILES:
        label, page_url, url, _, sha = by_file[fn][:5]
        members, items, chair, notes, text = [], [], None, [], ''
        with pdfplumber.open(os.path.join(BASE, 'pdf', fn)) as pdf:
            for pno, page in enumerate(pdf.pages, 1):
                text += page.extract_text() or ''
                for table in page.extract_tables():
                    head = squash(table[0][0])
                    m = re.search(r'なお、(.+?)議長は採決に加わっていません', head)
                    if m:
                        chair = m.group(1)
                    names, last = [], None
                    for r in table:
                        if len(r) > 3 and squash(r[1]) in ('議員名議案名', '議員名請願名'):
                            names = [squash(x) for x in r[3:] if squash(x)]
                            if not members:
                                members = names
                            elif names != members:
                                raise SystemExit(f'{fn} p{pno}: 氏名の並びがページで違う {names}')
                            continue
                        if not names:
                            continue
                        n = len(names)
                        cells = [squash(x) for x in r[-n:]]
                        if not all(c in STD or c in ('―', '－') for c in cells):
                            continue
                        no = unicodedata.normalize('NFKC', squash(r[1]))
                        sub = squash(r[3]) if len(r) > 3 + n else ''
                        if NO.match(no):
                            last = (no, squash(r[2]))
                        elif not no and sub and last:
                            no = last[0]
                        else:
                            raise SystemExit(f'{fn} p{pno}: 番号を決められない行 {r}')
                        votes, counts = {}, {}
                        for seat, (name, c) in enumerate(zip(names, cells), 1):
                            std = STD.get(c)
                            if std is None and chair and squash(chair) == name:
                                std = '議長'
                            votes[str(seat)] = {'orig': c, 'std': std}
                            if std:
                                counts[std] = counts.get(std, 0) + 1
                        item = {'no': no, 'title': last[1], 'result_orig': None, 'votes': votes,
                                'counts': counts, 'check': None}
                        if sub:
                            item['note'] = f'表の区分：{sub}'
                        items.append(item)
        # 点検：本文に出る議案番号が、すべて項目にあるか
        found = {re.sub(r'\s', '', unicodedata.normalize('NFKC', x)) for x in
                 re.findall(r'(?:議案|認定|同意|諮問|請願|報告)第\s*[0-9０-９]+\s*号', text)}
        have = {i['no'] for i in items}
        miss = sorted(x for x in found if not any(h.endswith(x) for h in have)
                      and not any(x in i['title'] for i in items))
        year = re.match(r'(平成|令和)(元|\d+|[０-９]+)年', unicodedata.normalize('NFKC', label))
        y = 1 if year.group(2) == '元' else int(year.group(2))
        y += 1988 if year.group(1) == '平成' else 2018
        sessions.append({'label': label, 'year': y,
                         'source': {'file': fn, 'format': 'pdf-table', 'sha256': sha,
                                    'kind': '議員別表決結果一覧表（全議案）', 'url': url, 'page_url': page_url,
                                    'fetched_at': '2026-12-12'},
                         'members': [{'seat': i, 'name': x} for i, x in enumerate(members, 1)],
                         'items': items, 'notes': notes})
        print(label, y, '議員', len(members), '件', len(items), '議長', chair, '本文にあって項目に無い番号', miss)
    json.dump(sessions, open(os.path.join(BASE, 'out_old.json'), 'w', encoding='utf-8'), ensure_ascii=False)


main()
