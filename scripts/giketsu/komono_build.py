"""菰野町（243418）：町議会サイトの「議決事件一覧」ページ（会期ごと・HTML）から議決結果を作る（2026-12-07）。
入力：_ai-out/giketsu-batch/mie/243418/sess_manifest.tsv（名前・URL・保存ファイル・HTTP状態）と sess/*.html。
出力：data/giketsu/24/243418.json（議員別賛否は無し。広報の賛否表を読んだ3会期は komono_votes.py で後から付ける）。
 - 表は「報告番号／事件名／議決結果」と「議案番号／事件名／議決結果」。報告は結果が空（結果なし＝報告のみ）。
 - 事件名の改行以降の「<…>」は事件名に含める（専決処分の件名など）。
 - 番号の無い行（閉会中の継続審査の申し出など）は、番号なしの項目として残す。
"""
import hashlib
import html
import json
import os
import re
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE = os.path.join(ROOT, '_ai-out', 'giketsu-batch', 'mie', '243418')
OUT = os.path.join(ROOT, 'data', 'giketsu', '24', '243418.json')


def nf(s):
    return re.sub(r'\s+', ' ', unicodedata.normalize('NFKC', html.unescape(s or ''))).strip()


def cell_text(c):
    c = re.sub(r'<br\s*/?>', ' ', c)
    return nf(re.sub(r'<[^>]+>', '', c))


def main():
    mf = [l.split('\t') for l in open(os.path.join(BASE, 'sess_manifest.tsv'), encoding='utf-8').read().splitlines()]
    sessions, problems = [], []
    for name, url, fn, st in mf:
        if st != '200':
            problems.append(f'{nf(name)}：取得できず（HTTP {st}）')
            continue
        path = os.path.join(BASE, fn)
        raw = open(path, 'rb').read()
        h = raw.decode('utf-8', 'replace')
        txt = nf(re.sub(r'<[^>]+>', ' ', h))
        m = re.search(r'((?:令和|平成)(?:\d+|元)年\s*第\d+回(?:定例会|臨時会))\s*(?:議決事件一覧)?\s*[（(]([^）)]*)[）)]', txt)
        if m:
            label, span = m.group(1).replace(' ', ''), m.group(2)
        else:
            label, span = nf(name).replace(' 議決事件一覧', ''), None
            problems.append(f'{nf(name)}：見出しの会期名が読めず、ページ名を使った')
        ym = re.match(r'(令和|平成)(\d+|元)年', label)
        yr = None
        if ym:
            n = 1 if ym.group(2) == '元' else int(ym.group(2))
            yr = (2018 + n) if ym.group(1) == '令和' else (1988 + n)
        items = []
        for tb in re.findall(r'<table.*?</table>', h, re.S):
            rows = re.findall(r'<tr.*?</tr>', tb, re.S)
            for r in rows:
                cs = [cell_text(c) for c in re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>', r, re.S)]
                if len(cs) < 3:
                    if cs:
                        problems.append(f'{label}：3列でない行 {cs}')
                    continue
                if cs[0] in ('報告番号', '議案番号', '番号'):
                    continue
                no, title, res = cs[0], cs[1], cs[2]
                mm = re.match(r'((?:議案|報告|請願|発議|同意|認定|承認|諮問)第[\d]+号)\s*(.+)', title) if not no else None
                if mm:
                    no, title = mm.group(1), mm.group(2)
                it = {'no': no or None, 'title': title, 'result_orig': res or None, 'check': None}
                if not res:
                    it['check'] = '結果の欄が空（報告のみ、または未記載）'
                items.append(it)
        fnote = re.search(r'※\s*(「[^※]*?(?:否決されました|ました)。)', txt)
        if fnote and any('※' in (i['result_orig'] or '') for i in items):
            s_note = '資料の脚注：※' + fnote.group(1)
        else:
            s_note = None
        sessions.append({
            'label': label, 'year': yr,
            'source': {'file': fn, 'format': 'html-table', 'sha256': hashlib.sha256(raw).hexdigest(),
                       'kind': '町議会サイトの「議決事件一覧」ページ（会期ごと。番号・事件名・議決結果）',
                       'fetched_at': '2026-12-07', 'page_url': url, 'url': url},
            'members': [], 'notes': ([f'会期：{span}'] if span else []) + ([s_note] if s_note else []), 'items': items})
    d = {'area_code': '243418', 'council': '菰野町議会', 'schema': 'giketsu-v0-draft',
         'granularity': '議案×議決結果のみ（議員別の賛否なし）', 'roster_verified': None,
         'legend_note': '町議会サイトの会期ごとの「議決事件一覧」ページ（番号・事件名・議決結果）。報告は結果の欄が空。議員別の賛否はこの資料に無い（広報こもののページにある賛否表を読んだ会期だけ付けた）。',
         'sessions': sessions}
    json.dump(d, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    open(OUT, 'a', encoding='utf-8').write('\n')
    print(len(sessions), '会期', sum(len(s['items']) for s in sessions), '件')
    for p in problems:
        print(p)
    from collections import Counter
    print(Counter(i['result_orig'] for s in sessions for i in s['items']).most_common())
    print(Counter(re.sub(r'第.*', '', i['no'] or '(なし)') for s in sessions for i in s['items']).most_common())


if __name__ == '__main__':
    main()
