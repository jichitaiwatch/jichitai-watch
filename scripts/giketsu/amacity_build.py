"""あま市議会（232378）の議決結果と議員別の賛否を取り込む（2026-12-06）。

資料：市議会サイトの会期ごとのページ（例 .../gikai/1003997/1010745/1010749.html。ページ題「令和8年9月定例会」）。
  ①結果の表＝議案番号・件名・付託先委員会・委員会の審査結果・本会議の審議結果（「全員賛成 原案可決」「賛成多数 原案可決」「賛成少数 不採択」「継続審査※1」「－」）
  ②賛否の表（「議案に対する賛否一覧」。全員賛成の議案は載らない）＝1行目「議員名」、2行目「会派名」（colspan で複数の議員にまたがる）、
     以降は議案番号の行で議員の列ごとの記号。記号の意味は表の前の文「※表示について ○：賛成、×：反対、－：議長（…）、欠：欠席、退：退席、除：除斥」。
読み方：
  - 記号の意味はページごとの凡例の文から読む。凡例にある記号だけ統一語にする（凡例に無い記号は統一語なし。元の字は orig に残す）。
  - 賛否の表が会期内で複数あるときは、議員の名前でそろえた1つの名簿（席の番号は初出の順）にして、それぞれの議案に付ける。
  - 結果の語は先頭の「全員賛成／賛成多数／賛成少数／賛成者なし」を vote_form_orig に、「※1」「※2」の印は result_mark_orig に分け、残りを result_orig にする。
  - 賛否の表に行が無い賛成多数・賛成少数の議案、結果の表に行が無い賛否の行は report.txt と check に出す（D-25）。
使い方（リポジトリ直下）: python -X utf8 -I scripts\\giketsu\\amacity_build.py
"""
import glob
import hashlib
import html
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from aichipref_build import nf, nsp, tx  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CFG = json.load(open(os.path.join(ROOT, 'scripts', 'giketsu', 'cfg', 'amacity_232378.json'), encoding='utf-8'))
BASE = os.path.join(ROOT, CFG['dir'])
ERA = {'平成': 1988, '令和': 2018}
FORMS = ('全員賛成', '賛成多数', '賛成少数', '賛成者なし', '全会一致')
STD = {'賛成': '賛成', '反対': '反対', '議長': '議長', '欠席': '欠席', '退席': '退席', '除斥': '除斥'}
SYM = {'〇': '○', '◯': '○', '○': '○', '×': '×', '✕': '×', '―': '－', '－': '－', '‐': '－', 'ー': '－', '-': '－'}


def grid(t):
    """colspan・rowspan を展開した行の表。"""
    g, span = [], {}
    for tr in re.findall(r'<tr.*?</tr>', t, re.S):
        cells = re.findall(r'<t[hd]([^>]*)>(.*?)</t[hd]>', tr, re.S)
        row, ci, it = [], 0, iter(cells)
        while True:
            if ci in span and span[ci][1] > 0:
                row.append(span[ci][0])
                span[ci][1] -= 1
                ci += 1
                continue
            try:
                a, c = next(it)
            except StopIteration:
                break
            cs = re.search(r'colspan="(\d+)"', a)
            rs = re.search(r'rowspan="(\d+)"', a)
            v = tx(c)
            for k in range(int(cs.group(1)) if cs else 1):
                if rs and int(rs.group(1)) > 1:
                    span[ci] = [v, int(rs.group(1)) - 1]
                row.append(v)
                ci += 1
        g.append(row)
    return g


def legend_of(text):
    m = re.search(r'※表示について(.{0,300})', text)
    if not m:
        return {}, ''
    s = nf(m.group(1))
    s = re.split(r'本会議における|議員名|\s[^\s：:]\s[^\s：:]\s[^\s：:]\s', s)[0]
    lg = {}
    for sym, word in re.findall(r'([○◯〇×\-－―‐ー欠退除])\s*(?:[（(]注[）)])?\s*[：:]\s*(議長|賛成|反対|欠席|退席|除斥|[（(]採決に加わらない[）)])', s):
        lg[SYM.get(sym, sym)] = word
    for sym, word in re.findall(r'([欠退除])\s*[（(]注[）)]\s*[：:]\s*(欠席|退席|除斥)', s):
        lg[sym] = word
    return lg, s.strip()


def split_result(cell):
    c = nsp(cell)
    mark = None
    m = re.match(r'^(※\d*)', c)
    if m:
        mark, c = m.group(1), c[len(m.group(1)):]
    m2 = re.search(r'(※\d*)$', c)
    if m2:
        mark, c = m2.group(1), c[:-len(m2.group(1))]
    form = None
    for f in FORMS:
        if c.startswith(f):
            form, c = f, c[len(f):]
            break
    return form, (c or None), mark


def main():
    report, sessions = [], []
    for path in sorted(glob.glob(os.path.join(BASE, 'pages', '1*.html'))):
        raw = open(path, 'rb').read().decode('utf-8')
        mt = re.search(r'<title>(.*?)</title>', raw, re.S)
        label = re.sub(r'\s*[｜|].*$', '', re.sub(r'\s+', ' ', mt.group(1))).strip() if mt else ''
        ym = re.match(r'^(令和|平成)(\d+|元)年', label)
        if not ym:
            report.append(f'会期名が読めない\t{os.path.basename(path)}\t{label}')
            continue
        year = ERA[ym.group(1)] + (1 if ym.group(2) == '元' else int(ym.group(2)))
        tabs = [grid(m.group(0)) for m in re.finditer(r'<table[^>]*>.*?</table>', raw, re.S)]
        res = [g for g in tabs if g and g[0] and nsp(g[0][0]).startswith('議案番号') and len(g[0]) >= 5]
        mat = [g for g in tabs if g and len(g[0]) >= 10 and (nsp(g[0][0]).startswith('議員名') or (len(g) > 1 and nsp(g[1][0]).startswith('会派名')))]   # 見出しのセルが空の会期もある
        if not res:
            report.append(f'結果の表が無い会期（取り込まず）\t{label}\t{os.path.basename(path)}')
            continue
        text = nf(re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', re.sub(r'<script.*?</script>|<style.*?</style>', '', raw, flags=re.S)))))
        lg, lg_text = legend_of(text)
        # 名簿（議員名でそろえる）
        roster, groups = [], {}
        for g in mat:
            gr = next((r for r in g[1:3] if nsp(r[0]).startswith('会派名')), None)
            for i, n in enumerate(g[0][1:], start=1):
                nm = nsp(n)
                if not nm:
                    continue
                if nm not in roster:
                    roster.append(nm)
                if gr and i < len(gr):
                    groups.setdefault(nm, re.sub(r'\s+', '', nf(gr[i])))
        seat = {n: i + 1 for i, n in enumerate(roster)}
        members = [{'seat': i + 1, 'name': n, 'group': groups.get(n) or None, 'vacant': False} for i, n in enumerate(roster)]
        votes, extra = {}, {}                       # 議案番号 → {席: 字}、基の番号 → [(括弧の中, 賛否, 元の行の番号)]
        for g in mat:
            names = [nsp(n) for n in g[0][1:]]
            for r in g[1:]:
                k0 = nsp(r[0])
                if k0.startswith('会派名') or not k0:
                    continue
                k = re.sub(r'※\d*', '', k0).replace('号号', '号')       # 「請願第1号※3」「議案第17号号」は番号の字を整える
                vs = {seat[n]: nsp(c) for n, c in zip(names, r[1:]) if n}
                mm = re.match(r'^(.*?号)\((.+)\)$', k)               # 「議案第10号(修正案)」は基の番号の追加の賛否
                if mm:
                    extra.setdefault(mm.group(1), []).append((mm.group(2), vs, k))
                    continue
                if k in votes:
                    report.append(f'賛否の表に同じ番号が複数	{label}	{k}')
                votes[k] = vs

        def conv(vs, chk):
            v, cnt = {}, {}
            for s_, o in vs.items():
                word_ = lg.get(SYM.get(o, o))
                std = STD.get(word_) if word_ else None
                v[str(s_)] = {'orig': o or None, 'std': std}
                if std:
                    cnt[std] = cnt.get(std, 0) + 1
                elif o:
                    chk.append(f'席{s_}の字「{o}」は凡例に意味が無く統一語にしていない')
            return v, cnt
        items, used = [], set()
        for g in res:
            for r in g[1:]:
                if len(r) < 5 or not r[1]:
                    continue
                form, word, mark = split_result(r[-1])                  # 本会議の審議結果は最後の列（令和5年9月の表は見出しより1列多い行がある）
                if len(r) != 5:
                    report.append(f'列の数が5でない行	{label}	{len(r)}	{nsp(r[0])}')
                no = nsp(r[0])
                it = {'no': no, 'title': nf(r[1]), 'category': re.sub(r'第.*$', '', no) or None, 'committee': nf(r[2]) or None,
                      'committee_result_orig': nf(r[3]) or None, 'result_orig': word, 'check': None}
                if form:
                    it['vote_form_orig'] = form
                if mark:
                    it['result_mark_orig'] = mark
                chk = []
                for sfx, vs, k0 in extra.get(no, []):
                    used.add(k0)
                    v2, c2 = conv(vs, chk)
                    it.setdefault('votes_other', []).append({'label_orig': sfx, 'votes': v2, 'counts': c2})
                if no in votes:
                    used.add(no)
                    it['votes'], it['counts'] = conv(votes[no], chk)
                elif form in ('賛成多数', '賛成少数') and no not in extra:
                    it['check'] = '機械が賛否の表に該当の行を見つけられなかった（結果が賛成多数・賛成少数だが賛否が付いていない）'
                    report.append(f'賛否が分かれたはずの議案に賛否が付かない	{label}	{no}')
                if chk:
                    it['check'] = chk[0] + (f'（ほか{len(chk) - 1}件）' if len(chk) > 1 else '')
                items.append(it)
        pending = bool(items) and all(nsp(it['result_orig'] or '－') in ('-', '－', '―') for it in items)
        if pending:                                   # 本会議の審議結果が全件「－」＝会期が進行中で議決前の可能性（推定で結果を埋めない）
            for it in items:
                it['check'] = '機械が議決結果を見つけられなかった（資料の本会議の審議結果の欄が全件「－」。会期が進行中で議決前の可能性）'
        for k in list(votes) + [e[2] for v in extra.values() for e in v]:
            if k not in used:
                report.append(f'賛否の表の行に対応する結果の行が無い	{label}	{k}')
        chair_seats = sorted({int(s_) for it in items for s_, v in (it.get('votes') or {}).items() if v['std'] == '議長'})
        url_m = re.search(r'<meta property="og:url" content="([^"]+)"', raw)
        src = {'file': os.path.basename(path), 'format': 'html-table', 'sha256': hashlib.sha256(raw.encode('utf-8')).hexdigest(),
               'kind': '市議会公表の会期ごとのページ（結果の表・議案に対する賛否一覧）', 'fetched_at': CFG['fetched_at'],
               'page_url': url_m.group(1) if url_m else None, 'url': url_m.group(1) if url_m else None}
        notes = ['賛否の表は賛否が分かれた議案のみ（資料の注記「全員賛成の議案は掲載を省略しております」）。'] if mat else ['賛否の表は無い会期（結果の表だけ）。']
        if lg_text:
            notes.append('凡例（資料の文）：' + lg_text)
        sessions.append({'label': label, 'year': year, 'source': src, 'chair_seats': chair_seats, 'members': members, 'notes': notes, 'items': items})
    sessions.sort(key=lambda x: (x['year'], int(re.search(r'(\d+)\.html', x['source']['file']).group(1))), reverse=True)   # 同じ年は資料のページ番号の新しい順
    data = {'area_code': CFG['area_code'], 'council': CFG['council'], 'schema': 'giketsu-v0-draft', 'granularity': CFG['granularity'],
            'roster_verified': False, 'legend_note': CFG['legend_note'], 'sessions': sessions}
    open(os.path.join(ROOT, CFG['out']), 'w', encoding='utf-8').write(json.dumps(data, ensure_ascii=False, indent=1) + '\n')
    open(os.path.join(BASE, 'report.txt'), 'w', encoding='utf-8').write('\n'.join(report) + '\n')
    print('\n'.join(report))
    print('会期', len(sessions), '件', sum(len(x['items']) for x in sessions), 'check', sum(1 for x in sessions for it in x['items'] if it['check']),
          '賛否つき', sum(1 for x in sessions for it in x['items'] if it.get('votes')))


if __name__ == '__main__':
    main()
