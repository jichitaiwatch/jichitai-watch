"""豊山町議会（233421）：会期ごとの「議案審査結果」「議案審議結果」「提出議案等議決結果」PDF から、議案×議決結果を取り込む（2026-12-04）。
議員別の賛否は資料に無い（「全員賛成」「賛成6 反対3」の人数だけ）。人数は資料の字のまま tally_orig に残す。
資料：町のサイトの「提出議案・一般質問・意見書」の年ごとのページ（`_ai-out/giketsu-batch/aichi/233421/`。manifest.tsv＝リンクの文字・ページ・PDF の URL・ファイル名・sha256）。
会期名は manifest のリンクの文字（例「令和8年第3回定例会」）。
点検：人数のある議案は、結果の語（可決など）と賛成・反対の多少が合うか。
使い方（リポジトリ直下）: python -X utf8 -I scripts\\giketsu\\toyoyama_build.py
"""
import hashlib
import json
import os
import re
import unicodedata

import pdfplumber

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE = os.path.join(ROOT, '_ai-out', 'giketsu-batch', 'aichi', '233421')
OUT = os.path.join(ROOT, 'data', 'giketsu', '23', '233421.json')
KINDS = ('提出議案等議決結果', '議案審議結果', '議案審査結果')
RES = r'(同意しない|原案可決|修正可決|可決|否決|不同意|同意|不承認|承認|不認定|認定|不採択|一部採択|趣旨採択|採択|継続審査|撤回|報告)'
POS = {'原案可決', '修正可決', '可決', '同意', '承認', '認定', '採択'}


def nf(s):
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', s or ''))


def year_of(label):
    m = re.search(r'(平成|令和)(\d+|元)年', label)
    n = 1 if m.group(2) == '元' else int(m.group(2))
    return (1988 if m.group(1) == '平成' else 2018) + n


def parse(no, cols):
    """1件の議案の列（続きの行を列ごとにつないだもの）→ 件名・人数・結果"""
    rest = ''.join(cols)[len(no):]
    ys, ns = re.search(r'賛成(\d+)', rest), re.search(r'反対(\d+)', rest)
    tally = None
    s = rest
    if '全員賛成' in s:
        tally, s = '全員賛成', s.replace('全員賛成', '', 1)
    elif ys or ns:
        tally = '・'.join(x.group(0) for x in (ys, ns) if x)
        for x in (ys, ns):
            if x:
                s = s.replace(x.group(0), '', 1)
    elif re.search('賛成多数|賛成少数', s):
        tally = re.search('賛成多数|賛成少数', s).group(0)
        s = s.replace(tally, '', 1)
    mr = re.search(RES + '$', s)
    res = mr.group(1) if mr else None
    title = s[:mr.start()] if mr else s
    ck = []
    if not res:
        m2 = re.search(r'(継続審議|継続審査)$', title)
        if m2:
            res, title = m2.group(1), title[:m2.start()]
        else:
            ck.append('結果の語を読めない（行の終わりに無い）')
    if ys and ns and res:
        a, b = int(ys.group(1)), int(ns.group(1))
        if (res in POS) != (a > b):
            ck.append(f'結果の語と人数が合わない（{tally}）')
    if title.endswith('―'):
        title = title[:-1]
    return {'no': no if not no.startswith('第') else '議案' + no, 'title': title, 'result_orig': res, 'tally_orig': tally, 'check': '／'.join(ck) or None}


def read_pdf(path):
    items = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            for tb in page.extract_tables():
                cur = None
                for row in tb:
                    c = [nf(x) for x in row]
                    m = re.match(r'^((?:議案|承認|認定|報告|諮問|請願|陳情|発議|意見書案|議員提出議案|同意)?第\d+号)', c[0]) if c else None
                    if m:
                        if cur:
                            items.append(parse(*cur))
                        cur = (m.group(1), c)
                    elif cur and any(c):
                        if c[0] and not re.fullmatch(r'番号|議案番号', c[0]):
                            items.append(parse(*cur)); cur = None   # 見出しの行など
                            continue
                        cur = (cur[0], [a + b for a, b in zip(cur[1], c)] if len(c) == len(cur[1]) else cur[1] + c)
                    else:
                        if cur:
                            items.append(parse(*cur)); cur = None
                if cur:
                    items.append(parse(*cur))
    return items


def main():
    rows = [l.split('\t') for l in open(os.path.join(BASE, 'manifest.tsv'), encoding='utf-8').read().splitlines()]
    sessions, report = [], []
    for r in rows:
        kind = next((k for k in KINDS if r[0].endswith(k)), None)
        if not kind:
            continue
        label = r[0].split(' ')[-2] if ' ' in r[0] else r[0]
        f = os.path.join(BASE, 'pdf', r[3])
        items = read_pdf(f)
        if not items:
            report.append(f'表を読めない\t{label}\t{r[3]}')
            continue
        notes = []
        with pdfplumber.open(f) as pdf:                 # リンクの文字とPDFの見出しの会期名を照らす（2026-12-07 点検。違えばPDFの見出しを採る）
            t0 = unicodedata.normalize('NFKC', pdf.pages[0].extract_text() or '')
        hm = re.search(r'(令和|平成)(元|\d+)年\s*豊山町議会\s*第(\d+)回\s*(定例会|臨時会)', t0)
        if hm and f'{hm.group(1)}{hm.group(2)}年第{hm.group(3)}回{hm.group(4)}' != label:
            h = f'{hm.group(1)}{hm.group(2)}年第{hm.group(3)}回{hm.group(4)}'
            notes.append(f'会期名：町のページのリンクの文字は「{label}」だが、PDFの見出しは「{hm.group(0)}」。PDFの見出しの会期名にした（2026-12-07 点検）。')
            report.append(f'リンクの文字とPDFの見出しの会期名が違う（PDFを採る）	{label}	{h}	{r[3]}')
            label = h
        sessions.append({'label': label, 'year': year_of(label),
                         'source': {'file': r[3], 'format': 'text-pdf-table', 'sha256': hashlib.sha256(open(f, 'rb').read()).hexdigest(),
                                    'kind': f'町公表「{kind}」（議案番号・件名・賛否の人数・結果）', 'fetched_at': '2026-12-03',
                                    'page_url': r[1], 'url': r[2]},
                         'members': [], 'notes': notes, 'items': items})
    sessions.sort(key=lambda s: (s['year'], int(re.search(r'第(\d+)回', s['label']).group(1)) if re.search(r'第(\d+)回', s['label']) else 0), reverse=True)
    data = {'area_code': '233421', 'council': '豊山町議会', 'schema': 'giketsu-v0-draft',
            'granularity': '議案×議決結果のみ（議員別の賛否なし）', 'roster_verified': None,
            'legend_note': '町公表の会期ごとの「議案審査結果」「議案審議結果」「提出議案等議決結果」（議案番号・件名・結果）。議員別・会派別の賛否は資料に無く、「全員賛成」「賛成6 反対3」の人数だけ（資料の字のまま tally_orig）。',
            'sessions': sessions}
    open(OUT, 'w', encoding='utf-8').write(json.dumps(data, ensure_ascii=False, indent=1) + '\n')
    ni = sum(len(s['items']) for s in sessions)
    nc = sum(1 for s in sessions for it in s['items'] if it['check'])
    print('会期', len(sessions), '議案', ni, 'check', nc)
    print('\n'.join(report))


if __name__ == '__main__':
    main()
