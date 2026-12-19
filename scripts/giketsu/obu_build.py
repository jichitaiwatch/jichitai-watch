"""大府市議会（232238）：会期ごとの本会議のページ（HTML）の「賛否の状況」の表を取り込む（2026-12-04）。

資料：https://www.city.obu.aichi.jp/gikai/honkaigi/ の会期ごとのページ（運営者側で保存。`_ai-out/giketsu-batch/aichi/232238/pages/`）。
表の形：見出しの行に会派（colspan）、次の行に「議案等の名称」（または「議案番号」）と議員の氏名。行ごとに議案の件名と記号。
凡例は表の上の文「賛否の状況（○：賛成、×：反対、欠：欠席、退：退席）」から読む。「議長」のマスは議長。
議案番号は、同じページの「議案番号・件名・審議結果」の表で、件名が1つだけ一致するときに付ける（一致しなければ空・check）。
会期名はページの題（「令和6年第3回(9月)定例会」）のまま。
使い方（リポジトリ直下）: python -X utf8 -I scripts\\giketsu\\obu_build.py
"""
import glob
import hashlib
import html
import json
import os
import re
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE = os.path.join(ROOT, '_ai-out', 'giketsu-batch', 'aichi', '232238')
OUT = os.path.join(ROOT, 'data', 'giketsu', '23', '232238.json')
STD = ('賛成', '反対', '欠席', '退席', '棄権', '除斥', '議長')


def tx(s):
    return re.sub(r'\s+', '', html.unescape(re.sub(r'<[^>]+>', '', s or '')))


def cells(tr):
    return [(tx(m.group(2)), int(re.search(r'colspan="(\d+)"', m.group(1)).group(1)) if 'colspan' in m.group(1) else 1)
            for m in re.finditer(r'<t([hd][^>]*)>(.*?)</t[hd]>', tr, re.S)]


def year_of(label):
    m = re.search(r'(\d{4})', label)
    if m:
        return int(m.group(1))
    m = re.search(r'令和(\d+|元)年', label)
    return 2018 + (1 if m.group(1) == '元' else int(m.group(1)))


def main():
    sessions, report = [], []
    for f in sorted(glob.glob(os.path.join(BASE, 'pages', '1*.html'))):
        h = open(f, encoding='utf-8', errors='replace').read()
        title = tx(re.search(r'<title>(.*?)</title>', h, re.S).group(1)).split('｜')[0]
        if '議会だより' in title:
            continue
        m = re.search(r'賛否の状況（(.*?)）', tx(h))
        tabs = re.findall(r'<table.*?</table>', h, re.S)
        vt = [t for t in tabs if '会派等' in t]
        if not m or not vt:
            report.append(f'賛否の表が無い（全会一致だけ等）\t{title}\t{os.path.basename(f)}')
            continue
        lg = {}
        for k, w in re.findall(r'([○〇×欠退棄除])：([^、]+)', m.group(1)):
            lg[k.replace('〇', '○')] = (w, w if w in STD else None)
        # 審議結果の表：件名 → [(番号, 結果)]
        res = {}
        for t in tabs:
            if '審議結果' not in t:
                continue
            for tr in re.findall(r'<tr.*?</tr>', t, re.S)[1:]:
                c = [x for x, _ in cells(tr)]
                if len(c) >= 3:
                    res.setdefault(c[1], []).append((unicodedata.normalize('NFKC', c[0]), c[2]))
        t = vt[0]
        trs = re.findall(r'<tr.*?</tr>', t, re.S)
        groups = []
        for name, span in cells(trs[0])[1:]:
            groups += [name] * span
        head = [x for x, _ in cells(trs[1])]
        ncol = 2 if head[0] == '議案番号' else 1
        names = head[ncol:]
        members = [{'seat': i + 1, 'name': n, 'group': groups[i] if i < len(groups) else None, 'vacant': False} for i, n in enumerate(names)]
        items = []
        for tr in trs[2:]:
            c = [x for x, _ in cells(tr)]
            if len(c) != len(head):
                report.append(f'取り込まず：列の数が見出しと違う行\t{title}\t{c[:2]}')
                continue
            ttl = c[ncol - 1]
            no = unicodedata.normalize('NFKC', c[0]) if ncol == 2 else ''
            cand = res.get(ttl, [])
            check = None
            result = None
            if no:
                hit = [r for n, r in cand if n == no]
                result = hit[0] if len(hit) == 1 else None
            elif len({n for n, _ in cand}) == 1:
                no, result = cand[0]
            else:
                check = '議案番号を審議結果の表から1つに決められない（件名が一致しない・複数一致）'
            votes, cnt = {}, {}
            for i, s in enumerate(c[ncol:]):
                k = s.replace('〇', '○')
                if not s:
                    v = {'orig': None, 'std': None}
                elif k in lg:
                    v = {'orig': s, 'std': lg[k][1]}
                elif s == '議長':
                    v = {'orig': s, 'std': '議長'}
                else:
                    v = {'orig': s, 'std': None}
                votes[str(i + 1)] = v
                if v['std']:
                    cnt[v['std']] = cnt.get(v['std'], 0) + 1
            items.append({'no': no or '', 'title': ttl, 'result_orig': result, 'check': check, 'counts': cnt, 'votes': votes})
        sessions.append({
            'label': title, 'year': year_of(title),
            'source': {'file': os.path.basename(f), 'format': 'html-table', 'sha256': hashlib.sha256(open(f, 'rb').read()).hexdigest(),
                       'kind': '市の本会議の会期ごとのページの「賛否の状況」の表（運営者側で保存）', 'fetched_at': '2026-12-03',
                       'page_url': 'https://www.city.obu.aichi.jp/gikai/honkaigi/', 'url': None},
            'chair_seats': sorted({int(k) for it in items for k, v in it['votes'].items() if v['std'] == '議長'}),
            'notes': [f'凡例：{m.group(1)}'], 'members': members, 'items': items})
    sessions.sort(key=lambda s: (s['year'], s['label']))
    data = {'area_code': '232238', 'council': '大府市議会', 'schema': 'giketsu-v0-draft',
            'granularity': '賛否が分かれた議案等のみの議員別賛否（令和6年〜。本会議の会期ごとのページ）',
            'roster_verified': False,
            'legend_note': '会期ごとのページの「賛否の状況（○：賛成、×：反対、欠：欠席、退：退席）」の表。「本表は、賛否が分かれた議案等についてのみ掲載しています」。表の「議長」のマスは議長。議案番号と結果は同じページの審議結果の表から件名の一致で付けた。',
            'sessions': sessions}
    open(OUT, 'w', encoding='utf-8').write(json.dumps(data, ensure_ascii=False, indent=1) + '\n')
    rep = [f'{s["label"]}\t{len(s["items"])}件\t議員{len(s["members"])}\tcheck{sum(1 for it in s["items"] if it["check"])}' for s in sessions] + [''] + report
    open(os.path.join(BASE, 'report.txt'), 'w', encoding='utf-8').write('\n'.join(rep) + '\n')
    print('\n'.join(rep))
    print('会期', len(sessions), '議案', sum(len(s['items']) for s in sessions))


if __name__ == '__main__':
    main()
