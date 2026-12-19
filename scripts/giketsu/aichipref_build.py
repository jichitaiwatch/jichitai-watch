"""愛知県議会（230006）の議決結果を取り込む（2026-12-06）。

資料：県議会サイトの「定例議会・臨時議会日程」のページ（nittei-MMDD.html）。ページ内の表
  「議案」「請願」「継続審査中の請願」「決算」＝議案番号・議案名・付託委員会・議決結果（例「10/15 可決」「閉会中 継続審査」）
各会派の態度のPDF（議案・請願／決算ごと）＝自民・民主・公明・減税・無所属の態度（○賛成・×反対、人数つきも）。議員別の賛否は無い。
  → 議案ごとの会派別の態度は votes に入れる（岐阜県議会と同じ形。字は orig に資料のまま・std は凡例どおり。人数つきの字は group_votes.py で人数ごとの欄に分ける）。
読み方：
  - HTMLの表は結合セル（rowspan）を展開して行にする（決算の「付託委員会」「議決結果」は複数行にまたがる）。
  - PDFの表は pdfplumber。見出し行（議案番号／請願番号／決算番号）で種別を決め、見出しの無い続きの表は直前の種別を引き継ぐ。
    番号が空の行（剰余金処分計算書案など）は直前の番号を引き継ぐ。
  - HTMLの行とPDFの行は（種別・番号・件名）で突き合わせる。突き合わせられなかった行は両方向とも report.txt に出す。
  - PDFがある会期で、HTMLの行に対応するPDFの行が無ければ check に「機械が見つけられなかった」と書く（D-25）。
使い方（リポジトリ直下）: python -X utf8 -I scripts\\giketsu\\aichipref_build.py
"""
import glob
import hashlib
import html
import json
import os
import re
import unicodedata

import pdfplumber
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from group_votes import from_marks  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CFG = json.load(open(os.path.join(ROOT, 'scripts', 'giketsu', 'cfg', 'aichipref_230006.json'), encoding='utf-8'))
BASE = os.path.join(ROOT, CFG['dir'])
ERA = {'平成': 1988, '令和': 2018}


def nf(s):
    return unicodedata.normalize('NFKC', s or '')


def nsp(s):
    return re.sub(r'\s+', '', nf(s))


def tx(c):
    return re.sub(r'[​\s]+', ' ', html.unescape(re.sub('<[^>]+>', ' ', re.sub(r'<br\s*/?>', '\n', c)))).strip()


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def html_tables(path):
    """(見出し文, 行の表) を順に返す。結合セルは展開する。"""
    h = open(path, encoding='utf-8').read()
    for m in re.finditer(r'<table[^>]*>.*?</table>', h, re.S):
        t = m.group(0)
        cap = ' '.join(tx(c) for c in re.findall(r'<caption[^>]*>(.*?)</caption>', t, re.S))
        grid, span = [], {}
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
                rs = re.search(r'rowspan="(\d+)"', a)
                v = tx(c)
                if rs and int(rs.group(1)) > 1:
                    span[ci] = [v, int(rs.group(1)) - 1]
                row.append(v)
                ci += 1
            grid.append(row)
        yield cap, grid


def norm_no(no):
    s = nsp(no)
    s = re.sub(r'議案$', '', s)
    return s


def kind_of_header(h0):
    s = nsp(h0)
    if s.startswith('議案番号'):
        return '議案'
    if s.startswith('請願番号'):
        return '請願'
    if s.startswith('決算番号'):
        return '決算'
    return None


def pdf_rows(path):
    """各会派の態度のPDFの行を [(種別, 番号, 件名, {会派: 態度}, ページ)] で返す。"""
    out, kind, head, last_no = [], None, None, None
    with pdfplumber.open(path) as pdf:
        for pi, pg in enumerate(pdf.pages):
            for t in pg.extract_tables():
                for r in t:
                    if r[0] and kind_of_header(r[0]):
                        kind, head = kind_of_header(r[0]), [nsp(c) for c in r[2:]]
                        continue
                    if not r[1]:
                        continue
                    no = norm_no(r[0]) if r[0] else last_no
                    last_no = no
                    tally = {}
                    for g, c in zip(head, r[2:]):
                        tally[g] = re.sub(r'\s*\n\s*', '', nf(c or '')) or None
                    out.append((kind, no, nsp(r[1]), tally, pi + 1))
    return out


def parse_result(cell, year, smonth):
    """「10/15 可決」「12月5日 認定」「閉会中 継続審査」→ (日付の字, ISO日付, 結果の語)。"""
    c = nf(cell).strip()
    m = re.match(r'^(\d+)/(\d+)\s*(.*)$', c) or re.match(r'^(\d+)月(\d+)日\s*(.*)$', c)
    if not m:
        return None, None, (c or None)
    mo, d, w = int(m.group(1)), int(m.group(2)), m.group(3).strip()
    y = year + (1 if mo < smonth else 0)
    return m.group(0)[:len(m.group(0)) - len(m.group(3))].strip(), f'{y:04d}-{mo:02d}-{d:02d}', (w or None)


def main():
    man = {}
    for l in open(os.path.join(BASE, 'manifest.tsv'), encoding='utf-8').read().splitlines():
        if l.strip():
            p = l.split('\t')
            man[p[3]] = {'label': p[0], 'page_url': p[1], 'url': p[2], 'sha256': p[4]}
    page_pdfs = {}
    for fn, v in man.items():
        page_pdfs.setdefault(os.path.basename(v['page_url']), []).append(fn)
    report, sessions = [], []
    for path in sorted(glob.glob(os.path.join(BASE, 'pages', 'nittei-*.html'))):
        pname = os.path.basename(path)
        tabs = list(html_tables(path))
        m = next((re.match(r'^(令和|平成)(\d+)年(\d+)月(定例議会|臨時議会)', c) for c, _ in tabs if re.match(r'^(令和|平成)(\d+)年(\d+)月(定例議会|臨時議会)', c)), None)
        if not m:
            report.append(f'会期名が読めない\t{pname}')
            continue
        label, year, smonth = m.group(0), ERA[m.group(1)] + int(m.group(2)), int(m.group(3))
        # PDF
        prow, pdf_src, pdf_kinds = [], [], set()
        for fn in sorted(page_pdfs.get(pname.replace('.html', '.html'), [])):
            pp = os.path.join(BASE, 'pdf', fn)
            if not os.path.exists(pp):
                report.append(f'PDFが無い\t{label}\t{fn}')
                continue
            rs = pdf_rows(pp)
            prow += [(fn,) + r for r in rs]
            pdf_kinds |= {r[0] for r in rs}
            pdf_src.append({'file': fn, 'format': 'text-pdf-table', 'sha256': sha(pp), 'kind': man[fn]['label'], 'url': man[fn]['url'],
                            'page_url': man[fn]['page_url'], 'fetched_at': CFG['fetched_at']})
        used = set()
        items = []
        for cap, grid in tabs:
            if '日程' in cap:
                continue
            if not grid or not any(grid[0]):
                continue                 # 中身の無い表
            kind = '請願' if '請願' in cap else '決算' if '決算' in cap else (kind_of_header(grid[0][0]) if grid and grid[0] else None)   # 9月の請願の表の見出しは「議案番号」と誤記なので表の見出し文を先に見る
            if not kind:
                report.append(f'読まない表\t{label}\t{cap}')
                continue
            for r in grid[1:]:
                if len(r) < 4 or not r[1]:
                    report.append(f'行が4列に満たない\t{label}\t{cap}\t{r}')
                    continue
                no_raw = r[0]
                nn = nsp(no_raw)
                cat = kind
                if nn.startswith('議員提出'):
                    cat = '議員提出議案'
                elif nn.startswith('委員会提出'):
                    cat = '委員会提出議案'
                elif nn.startswith('専決'):
                    cat = '専決処分の承認'
                if '継続審査中' in cap:
                    cat = '継続審査中の請願'
                date_orig, date_iso, res = parse_result(r[3], year, smonth)
                it = {'no': nf(no_raw), 'title': nf(r[1]), 'category': cat, 'committee': nf(r[2]) or None, 'result_orig': res}
                if date_orig:
                    it['date_orig'] = date_orig
                    it['date'] = date_iso
                it['check'] = None
                # PDFとの突き合わせ（種別・番号・件名）
                if kind in pdf_kinds:
                    hit = None
                    for i, p in enumerate(prow):
                        if i in used or p[1] != kind:
                            continue
                        if p[2] == norm_no(no_raw):
                            if p[3] == nsp(r[1]):
                                hit = i
                                break
                    if hit is None:      # 番号の書き方が違う場合に備え、件名だけで探す（同じ件名が1行だけのとき）
                        c = [i for i, p in enumerate(prow) if i not in used and p[1] == kind and p[3] == nsp(r[1])]
                        if len(c) == 1:
                            hit = c[0]
                    if hit is None:      # 件名の字が両資料で違うとき（例：HTML「補正子算」・PDF「補正予算」）は、種別と番号が一意に決まれば採り、違いを check に書く
                        c = [i for i, p in enumerate(prow) if i not in used and p[1] == kind and p[2] == norm_no(no_raw)]
                        if len(c) == 1:
                            hit = c[0]
                            it['check'] = f'件名の字が2つの資料で違う（議決結果のページ：{nf(r[1])}／各会派の態度のPDF：{prow[hit][3]}）。件名はページの字のまま'
                    if hit is not None:
                        used.add(hit)
                        it['votes'] = from_marks({k: v for k, v in prow[hit][4].items() if v})
                    elif it['result_orig'] and '継続審査' in it['result_orig']:
                        report.append(f'継続審査中のため各会派の態度のPDFに行が無い（checkにせず）	{label}	{cap}	{nf(no_raw)}')
                    else:
                        it['check'] = '機械が各会派の態度の表に該当の行を見つけられなかった（番号・件名で探した）'
                        report.append(f'HTMLの行に対応するPDFの行が無い\t{label}\t{cap}\t{nf(no_raw)}\t{nf(r[1])[:30]}')
                items.append(it)
        for i, p in enumerate(prow):
            if i not in used:
                report.append(f'PDFの行に対応するHTMLの行が無い\t{label}\t{p[0]}\t{p[1]}\t{p[2]}\t{p[3][:30]}')
        src = {'file': pname, 'format': 'html-table', 'sha256': sha(path), 'kind': '県議会公表「定例議会・臨時議会日程」のページ（議案・請願・決算の議決結果）',
               'fetched_at': CFG['fetched_at'], 'page_url': CFG['site'] + pname, 'url': CFG['site'] + pname}
        if pdf_src:
            src['group_pdf'] = pdf_src
        sessions.append({'label': label, 'year': year, 'source': src, 'members': [],
                         'notes': ['議決結果の欄は資料の字のまま（日付つきのものは date_orig に日付の字）。各会派の態度は各会派の態度のPDF（議員別の賛否は無い）。'],
                         'items': items})
    sessions.sort(key=lambda s: (s['year'], int(re.search(r'年(\d+)月', s['label']).group(1))), reverse=True)
    data = {'area_code': CFG['area_code'], 'council': CFG['council'], 'schema': 'giketsu-v0-draft', 'granularity': CFG['granularity'],
            'roster_verified': None, 'vote_object': CFG['vote_object'], 'legend_note': CFG['legend_note'], 'sessions': sessions}
    open(os.path.join(ROOT, CFG['out']), 'w', encoding='utf-8').write(json.dumps(data, ensure_ascii=False, indent=1) + '\n')
    open(os.path.join(BASE, 'report.txt'), 'w', encoding='utf-8').write('\n'.join(report) + '\n')
    print('\n'.join(report))
    print('会期', len(sessions), '件', sum(len(s['items']) for s in sessions), 'check', sum(1 for s in sessions for it in s['items'] if it['check']),
          '会派態度つき', sum(1 for s in sessions for it in s['items'] if it.get('votes')))


if __name__ == '__main__':
    main()
