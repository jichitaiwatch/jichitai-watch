"""新城市議会（232211）：市議会だより（議会しんしろ）の「議決結果一覧」の議員別の表を取り込む（2026-12-03）。

資料：市議会だよりのページ https://www.city.shinshiro.lg.jp/shigikai/koho/dayori/gikaihoukoku.html と年ごとのページ（取得は調査用の UA・fetch_link_list.py）。
表：議案番号・議案名・議決結果・表決（賛成・反対の人数）・議員名（議員ごとの記号）。誌面の注記「○は賛成、×は反対」
「賛否については各議員からの報告をもとに公表します」（議会の記録ではなく、議員の報告による）。
会期：1冊に2つの会期が載る号がある（例 No.36「12月定例会・2月臨時会」）。表のすぐ上の見出し（「○2月臨時会 議決結果」「12月定例会」）で
会期を分け、見出しが無ければ号の題の最初の会期とする。年は年ごとのページの見出し（「市議会だより平成25年」）。
号の題の順で月が前の会期より小さくなった会期（12月の次の2月）は翌年とする（号の題の並びによる。根拠を report に書く）。
読めない号・表は取り込まず report に書く（D-25）。

入力: _ai-out/giketsu-batch/aichi/232211/{manifest.tsv, pdf/}
出力: data/giketsu/23/232211.json、_ai-out/giketsu-batch/aichi/232211/report.txt
使い方（リポジトリ直下）: python -X utf8 -I scripts\\giketsu\\shinshiro_build.py
"""
import hashlib
import json
import os
import re
import unicodedata

import pdfplumber

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE = os.path.join(ROOT, '_ai-out', 'giketsu-batch', 'aichi', '232211')
OUT = os.path.join(ROOT, 'data', 'giketsu', '23', '232211.json')
ERA = {'平成': 1988, '令和': 2018}
SYM = {'○': '賛成', '〇': '賛成', '◯': '賛成', '×': '反対', '✕': '反対'}


def clean(s):
    s = re.sub('[\U000E0100-\U000E01EF︀-️]', '', (s or '').replace('\n', ''))
    return s.strip()


def ns(s):
    return re.sub(r'\s+', '', clean(s))


def nfkc(s):
    return unicodedata.normalize('NFKC', s or '')


def era_year(s):
    m = re.search(r'(平成|令和)(\d+|元)年', s)
    return ERA[m.group(1)] + (1 if m.group(2) == '元' else int(m.group(2))) if m else None


def issue_sessions(label):
    """号の題の会期の並び：「（11月臨時会・12月定例会）」→ [(11,'臨時会'),(12,'定例会')]。"""
    return [(int(nfkc(m.group(1))), m.group(2)) for m in re.finditer(r'([0-9０-９]+)\s*(?:月)?\s*(定例会|臨時会)', label.split('No')[-1].split('号')[-1])]


def table_session(page, top):
    """表のすぐ上の行の「○2月臨時会 議決結果」「12月定例会」。"""
    lines = [l for l in page.extract_text_lines() if top - 80 <= l['bottom'] <= top + 2]
    for l in sorted(lines, key=lambda l: -l['bottom']):
        m = re.search(r'([0-9０-９]{1,2})\s*月\s*(定例会|臨時会)', l['text'])
        if m:
            return int(nfkc(m.group(1))), m.group(2)
    return None


def bad_name(n):
    """2人の氏名が1つの欄に交互に混ざったもの（「滝中川西健宏司彰」）。カタカナを含む長い氏名（カークランド陽子）は崩れではない。"""
    if not re.fullmatch(r'[぀-ヿ㐀-鿿々ヶ]+', n):
        return True
    return len(n) > 6 and not re.search(r'[゠-ヿ]', n)


# 号の題に年が無い号（市議会だよりの最新のページ。年ごとのページに移る前）。年は、市の「2026年上程議案・議決結果」のページの
# 会期ごとの議決結果と、表の議案番号が一致することで確かめた（report に照合の結果を書く）。
YEAR_BY_ISSUE = {'88': 2026}   # No.88 の5議案（12・15・16・31・32）が令和8年3月定例会の議決結果PDFと番号・件名で一致（2026-12-03）。89・90 は表が取り込めないので未確認


WORDS = ('欠席', '除斥', '棄権', '退席')       # マスに語がそのまま書かれたもの（語の意味のとおり）


def legend_of(text):
    """号の凡例の文「※賛は賛成、反は反対、欠は欠席、退は退席」「※○は賛成、×は反対」→ 記号 → 統一語。"""
    lg = {}
    for m in re.finditer(r'([^\s、。※])\s*は\s*(賛成|反対|欠席|退席|棄権|除斥)', text):
        lg[m.group(1).replace('〇', '○').replace('◯', '○')] = m.group(2)
    return lg


def vote(c, lg):
    o = ns(c)
    if not o:
        return {'orig': None, 'std': None}
    k = o.replace('〇', '○').replace('◯', '○')        # 凡例は「○」、表は「〇」（漢数字のゼロの字）の号がある。同じ記号として扱い、元の字は orig に残す
    if k in lg:
        return {'orig': o, 'std': lg[k]}
    if o in WORDS:
        return {'orig': o, 'std': o}
    if o.startswith('議長') or '議決に加わら' in o or '採決に加わら' in o or ('議' in o and '長' in o and ('決' in o or '加' in o)):
        return {'orig': o, 'std': '議長'}               # 縦書きの「議長は議決に加わらない」は字の順が崩れて取れることがある
    return {'orig': o, 'std': None}


def count_of(votes):
    c = {}
    for v in votes.values():
        if v['std']:
            c[v['std']] = c.get(v['std'], 0) + 1
    return c


def read_issue(path):
    """号の中の議員別の表：[(会期の(月,種別) or None, members, items, page)], problems"""
    out, problems = [], []
    with pdfplumber.open(path) as pdf:
        lg = legend_of('\n'.join(pg.extract_text() or '' for pg in pdf.pages))
        for k_, v_ in list(lg.items()):
            if k_ not in ('○', '〇', '◯', '×', '✕', '賛', '反', '欠', '退', '棄', '除'):
                del lg[k_]                                  # 「議長は…」等の文の誤検出を除く
        for pi, page in enumerate(pdf.pages):
            for tb in page.find_tables():
                t = tb.extract()
                if not t or len(t[0]) < 8:
                    continue
                hi = next((i for i, r in enumerate(t[:3]) if r and ns(r[0]).startswith('議案番号')), None)
                if hi is None or hi + 1 >= len(t):
                    continue
                nr = t[hi + 1]
                yc = next((i for i, c in enumerate(nr) if ns(c) == '賛成'), None)
                nc = next((i for i, c in enumerate(nr) if ns(c) == '反対'), None)
                if yc is None or nc is None:
                    problems.append(f'p{pi + 1}: 表の見出しに賛成・反対の欄が無い')
                    continue
                mcols = [i for i in range(nc + 1, len(nr)) if ns(nr[i])]
                names = [ns(nr[i]) for i in mcols]
                bad = [n for n in names if bad_name(n)]
                if bad:
                    problems.append(f'p{pi + 1}: 氏名の欄が崩れている（{"・".join(bad)}。2人の氏名が1つの欄に混ざっている）')
                    continue
                if not lg:
                    problems.append(f'p{pi + 1}: 号に凡例の文が見つからない（記号に統一語を付けていない）')
                members = [{'seat': k + 1, 'name': n, 'group': None, 'vacant': False} for k, n in enumerate(names)]
                groups, cur = [], None
                for r in t[hi + 2:]:
                    r = list(r) + [None] * (len(nr) - len(r))
                    if ns(r[0]):
                        cur = [r]
                        groups.append(cur)
                    elif cur is not None:
                        cur.append(r)
                items, chair_cell = [], {}

                def votes_of(r):
                    vs = {}
                    for k, i in enumerate(mcols):
                        v = vote(r[i], lg)
                        if v['std'] == '議長':
                            chair_cell[k] = v['orig']
                        elif v['orig'] is None and k in chair_cell:
                            v = {'orig': chair_cell[k], 'std': '議長'}   # 結合したマス（「議長は議決に加わらない」が下の行まで続く）
                        vs[str(k + 1)] = v
                    return vs

                for g in groups:
                    no = nfkc(ns(g[0][0]))
                    title = ''.join(clean(x[1]) for x in g if clean(x[1]))
                    res = ''.join(ns(x[2]) for x in g if ns(x[2])) or None
                    symrows = [x for x in g if any(ns(x[i]) for i in mcols)]
                    nums = [(nfkc(ns(x[yc])), nfkc(ns(x[nc]))) for x in g]
                    plain = [(a, b) for a, b in nums if a.isdigit() and b.isdigit()]
                    kinds = [(a, int(b)) for a, b in nums if a and not a.isdigit() and b.isdigit()]
                    if len(symrows) == 1 and plain:
                        vs = votes_of(symrows[0])
                        cnt = count_of(vs)
                        it = {'no': no, 'title': title, 'result_orig': res, 'check': None, 'counts': cnt, 'votes': vs}
                        py, pn = plain[0]
                        if (int(py), int(pn)) != (cnt.get('賛成', 0), cnt.get('反対', 0)):
                            it['check'] = f'印字の賛成{py}・反対{pn}と記号の数（賛成{cnt.get("賛成", 0)}・反対{cnt.get("反対", 0)}）が合わない'
                        items.append(it)
                        continue
                    for x in symrows:                       # 請願で採決が複数ある（「趣旨採択 4」「採択 13」）・採決の種類だけが書かれた行
                        vs = votes_of(x)
                        cnt = count_of(vs)
                        hit = [kd for kd in kinds if kd[1] == cnt.get('賛成', 0)]
                        it = {'no': no, 'title': title, 'result_orig': res, 'check': None, 'counts': cnt, 'votes': vs}
                        if len(hit) == 1:
                            it['vote_on'] = hit[0][0]
                            it['title'] = f'{title}（「{hit[0][0]}」への賛否）'
                            if len(symrows) > 1:
                                it['check'] = f'この請願は採決が{len(symrows)}回（{"・".join(f"{a} {b}" for a, b in kinds)}）。記号の行と採決の種類は、○の数と印字の人数の一致で対応させた'
                        else:
                            it['check'] = f'採決の種類（{"・".join(f"{a} {b}" for a, b in kinds) or "なし"}）と記号の行を、○の数（{cnt.get("賛成", 0)}）で対応づけられない'
                        items.append(it)
                if items:
                    out.append((table_session(page, tb.bbox[1]), members, items, pi + 1))
    return out, problems


def main():
    sessions, report = {}, []
    for line in open(os.path.join(BASE, 'manifest.tsv'), encoding='utf-8'):
        lab, page_url, url, fn, sha, size = line.rstrip('\n').split('\t')
        y0 = era_year(lab)
        seq = issue_sessions(lab)
        try:
            tables, problems = read_issue(os.path.join(BASE, 'pdf', fn))
        except Exception as e:
            report.append(f'取り込まず：PDFが開けない（{e}）\t{lab}\t{fn}')
            continue
        for p in problems:
            report.append(f'表を取り込まず：{p}\t{lab}\t{fn}')
        if not tables:
            report.append(f'議員別の表が見つからない\t{lab}\t{fn}')
            continue
        if y0 is None:
            m = re.search(r'しんしろ\s*([0-9]+)\s*号', lab)
            y0 = YEAR_BY_ISSUE.get(m.group(1)) if m else None
        for ses, members, items, pno in tables:
            multi = None
            if ses is None and len(seq) > 1:
                multi = seq                       # 1冊に2会期が載り、表に会期の区別が無い（No.78 など）：会期名は号の題のまま両方を書く
                ses = seq[0]
            ses = ses or (seq[0] if seq else None)
            if not ses or y0 is None:
                report.append(f'表を取り込まず：会期が決まらない（p{pno}）\t{lab}\t{fn}')
                continue
            year = y0
            if seq and seq[0][0] > ses[0]:
                year = y0 + 1
                report.append(f'年を翌年にした：号の題の会期の並び（{"・".join(f"{a}月{b}" for a, b in seq)}）で、{ses[0]}月{ses[1]}は{seq[0][0]}月の後\t{lab}\t{fn}')
            era = f'令和{year - 2018 if year > 2019 else "元"}年' if year >= 2019 and not (year == 2019 and ses[0] < 5) else f'平成{year - 1988}年'
            label = f'{era}{ses[0]}月{ses[1]}'
            if multi:
                if any(m[0] < multi[0][0] for m in multi):
                    report.append(f'表を取り込まず：1冊に年をまたぐ2会期があり、表に会期の区別が無い（p{pno}）	{lab}	{fn}')
                    continue
                label = era + '・'.join(f'{a}月{b}' for a, b in multi) + f'（{re.sub(r"[（(].*$", "", lab.split(" ")[-1])}。表に会期の区別が無い）'
            key = label
            if key in sessions:
                s = sessions[key]
                if [m['name'] for m in s['members']] != [m['name'] for m in members]:
                    report.append(f'表を取り込まず：同じ会期の別の表で議員の並びが違う（p{pno}）\t{label}\t{fn}')
                    continue
                s['items'].extend(items)
                continue
            sessions[key] = {
                'label': label, 'year': year,
                'source': {'file': fn, 'format': 'cell-pdf-table', 'sha256': sha, 'kind': '市議会だより（議会しんしろ）の「議決結果一覧」（市のサイトのPDF）',
                           'fetched_at': '2026-12-03', 'page_url': page_url, 'url': url, 'issue': lab},
                'chair_seats': [], 'notes': [], 'members': members, 'items': items,
            }
    out = sorted(sessions.values(), key=lambda s: (s['year'], int(re.search(r'(\d+)月', s['label']).group(1)), '定例' in s['label']))
    for s in out:
        s['chair_seats'] = sorted({int(k) for it in s['items'] for k, v in it['votes'].items() if v['std'] == '議長'})
    data = {'area_code': '232211', 'council': '新城市議会', 'schema': 'giketsu-v0-draft',
            'granularity': '市議会だよりの議決結果一覧の議員別賛否（号により全議案・賛否が分かれた議案のみが混在）',
            'roster_verified': False,
            'legend_note': '市議会だよりの注記「○は賛成、×は反対」「議長は採決には加わりません」（号により「議長は議決に加わらない」）。'
                           '「賛否については各議員からの報告をもとに公表します」とあり、議員別の賛否は議会の記録ではなく各議員の報告による（誌面の記載）。'
                           '表の「表決」（賛成・反対の人数）の印字と記号の数を照合した。',
            'sessions': out}
    open(OUT, 'w', encoding='utf-8').write(json.dumps(data, ensure_ascii=False, indent=1) + '\n')
    rep = [f'{s["label"]}\t{s["source"]["file"]}\t{len(s["items"])}件\t議員{len(s["members"])}' for s in out] + [''] + report
    open(os.path.join(BASE, 'report.txt'), 'w', encoding='utf-8').write('\n'.join(rep) + '\n')
    print('\n'.join(rep))
    print('会期', len(out), '議案', sum(len(s['items']) for s in out))


if __name__ == '__main__':
    main()
