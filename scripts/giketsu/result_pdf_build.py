"""議決結果の一覧の PDF（議案番号・件名・議決日・結果の表）から、議案×議決結果を取り込む共通部品（2026-12-04）。
議員別の賛否は扱わない（「議決結果だけ」の議会用）。
設定 scripts/giketsu/cfg/resultpdf_<地域コード>.json：
  area_code, council, base（_ai-out からの相対）, out（data/giketsu からの相対）, kind, fetched_at, legend_note,
  manifest_cols（manifest.tsv の列名の並び。label・file・page_url・url・sha256 を含む）,
  label_re（label の列から会期名を取る正規表現。group(1)。省略時は列のまま）, year_from（"label" のみ）
表の見出しの行（「結果」と「件名」を含む行）から列を決める。番号の欄が空の行は、上の行の件名の続き。
議決日・結果の「〃」は上の行と同じ（資料の記号の意味のまま）として値を入れた。
文字の層が無い PDF（画像）は取り込まず report に書く。
使い方（リポジトリ直下）: python -X utf8 -I scripts\\giketsu\\result_pdf_build.py <地域コード>
"""
import json
import os
import re
import sys
import unicodedata

import pdfplumber

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
NO = re.compile(r'^(議案|請願|陳情|発議|発委|意見書案|意見書|同意|諮問|報告|承認|認定|選挙|決議|発議案|議員提出議案)第\d+号')


def nf(s):
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', s or ''))


def year_of(label):
    m = re.search(r'(\d{4})年', label)
    if m:
        return int(m.group(1))
    m = re.search(r'(平成|令和)(\d+|元)年', nf(label))
    return (1988 if m.group(1) == '平成' else 2018) + (1 if m.group(2) == '元' else int(m.group(2)))


def read_coord(pdf):
    """「議案の概要」の欄がある表（朝日町の令和4年〜）：概要の欄の中の小さな表で表の読み取りが崩れるため、文字の位置で読む。
    行の範囲は、番号の欄を横切る横の罫線の間。列は見出しの語（議案番号・議案名・議案の概要・議決年月日・結果）の左端から。"""
    items, xs, last = [], None, {}
    for page in pdf.pages:
        ws = page.extract_words()
        hw = {w['text']: w for w in ws if w['text'] in ('議案番号', '議案名', '議案の概要', '議決年月日', '結果')}
        if len(hw) == 5:
            # 見出しの語は列の中央にある。列の左端は、見出しの行を縦に横切る罫線のうち、語の中央より左で最も近いもの
            yh = hw['結果']['top']
            vx = sorted({round(e['x0'], 1) for e in page.edges if e['orientation'] == 'v' and e['top'] <= yh + 2 and e['bottom'] >= yh + 2})
            xs = {k: max([x for x in vx if x <= (w['x0'] + w['x1']) / 2] or [w['x0']]) + 4 for k, w in hw.items()}
        if not xs:
            continue
        hy = sorted({round(e['top'], 1) for e in page.edges if e['orientation'] == 'h' and e['x0'] <= xs['議案番号'] + 5 and e['x1'] >= xs['議案名']})
        col = lambda w, a, b: xs[a] - 4 <= w['x0'] < (xs[b] - 4 if b else 1e9)
        nums = {}
        for w in ws:
            if col(w, '議案番号', '議案名'):
                nums.setdefault(round(w['top']), []).append(w)
        for y, row in sorted(nums.items()):
            t = nf(''.join(w['text'] for w in sorted(row, key=lambda w: w['x0'])))
            m = NO.match(t)
            if not m:
                continue
            top = max([v for v in hy if v <= y + 1] or [0])
            bot = min([v for v in hy if v > y + 1] or [page.height])
            band = sorted([w for w in ws if top - 1 <= w['top'] < bot - 1], key=lambda w: (round(w['top']), w['x0']))
            title = nf(''.join(w['text'] for w in band if col(w, '議案名', '議案の概要')))
            date = nf(''.join(w['text'] for w in band if col(w, '議決年月日', '結果')))
            res = nf(''.join(w['text'] for w in band if col(w, '結果', None)))
            date = last.get('date', '') if date == '〃' else date
            res = last.get('res', '') if res == '〃' else res
            merged = None
            if not date and not res and items and top > 0:
                # 行の上の罫線が議決年月日・結果の欄まで伸びていない＝その2つのマスが上の行と結合している（朝日町 令和7年第1回 議案第23号）
                ex = max(e['x1'] for e in page.edges if e['orientation'] == 'h' and abs(round(e['top'], 1) - top) < 1.5)
                if ex < xs['議決年月日'] and items[-1]['result_orig']:
                    date, res = items[-1]['date'] or '', items[-1]['result_orig']
                    merged = f'議決年月日・結果のマスが上の行（{items[-1]["no"]}）と結合している（罫線の位置で確かめた）。同じ値を入れた'
            last = {'date': date, 'res': res}
            if merged:
                items.append({'no': m.group(0), 'title': title, 'date': date or None, 'result_orig': res, 'check': merged})
                continue
            if items and items[-1]['no'] == m.group(0):     # ページをまたぐ行は、次のページの上に同じ行が繰り返される
                p = items[-1]
                p['title'] = max(p['title'], title, key=len)
                p['date'] = p['date'] or date or None
                p['result_orig'] = p['result_orig'] or res or None
                p['check'] = None if p['result_orig'] else '結果の欄が空（ページをまたぐ行。どちらのページにも結果が無い）'
                continue
            items.append({'no': m.group(0), 'title': title, 'date': date or None, 'result_orig': res or None,
                          'check': None if res else '結果の欄が空'})
    return items


def read(path):
    items, last = [], {}
    with pdfplumber.open(path) as pdf:
        if sum(len(p.extract_text() or '') for p in pdf.pages) < 50:
            return None
        if '議案の概要' in nf(pdf.pages[0].extract_text() or ''):
            return read_coord(pdf)
        cols = None
        for page in pdf.pages:
            for tb in page.extract_tables():
                for row in tb:
                    c = [nf(x) for x in row]
                    if any('結果' in x for x in c) and (any('件名' in x or '案件' in x for x in c) or '番号' in c[0]):
                        ix = lambda f: next((i for i, x in enumerate(c) if f(x)), None)
                        t = ix(lambda x: '件名' in x or '案件' in x)
                        n = ix(lambda x: '議案番号' in x)          # 1列目が通し番号で、議案番号が2列目の表（南伊勢町）
                        cols = {'no': n if n is not None else 0, 'title': t if t is not None else 1,     # 見出しの「件名」が文字の層に無い号（玉城町 2024・2025年9月）は2列目
                                'date': ix(lambda x: '年月日' in x or '議決日' in x), 'res': ix(lambda x: '結果' in x)}
                        continue
                    if not cols or len(c) <= max(v for v in cols.values() if v is not None):
                        continue
                    no = c[cols['no']]
                    g = lambda k: c[cols[k]] if cols[k] is not None else ''
                    redo, after = False, no.endswith('（再議後）') or no.endswith('(再議後)')     # 大台町 令和2年第2回臨時会：「再議」の行（番号の欄は「再議」・件名の欄の頭に議案番号）と「議案第28号（再議後）」の行
                    if no == '再議' and cols['title'] is not None and NO.match(nf(row[cols['title']] or '')):
                        tt = nf(row[cols['title']] or '')
                        no, redo = NO.match(tt).group(0), True
                        row = list(row); row[cols['title']] = tt[len(no):]
                        c = [nf(x) for x in row]
                    if NO.match(no):
                        # 1つのマスに複数行（「委員会付託」→「可決」）は、最後の行を結果とし、全体を process_orig に残す
                        rl = lambda k: [nf(x) for x in (row[cols[k]] or '').split('\n') if nf(x)] if cols[k] is not None else []
                        dl, rs = rl('date'), rl('res')
                        j = ''.join(rs)
                        if j.startswith('委員会付託'):          # マスの幅で「委員会付／託可決」と折り返した字（南伊勢町）は語でつなぎ直す
                            rs = ['委員会付託'] + ([j[5:]] if j[5:] else [])
                        date, res = (dl[-1] if dl else ''), (rs[-1] if rs else '')
                        if len(dl) == 2 and re.fullmatch(r'(令和|平成)(\d+|元)年', dl[0]):      # 年と月日が2行に分かれたマス（大台町）は年を落とさない
                            date = dl[0] + dl[1]
                        date = last.get('date', '') if date == '〃' else date
                        res = last.get('res', '') if res == '〃' else res
                        last = {'date': date, 'res': res}
                        it = {'no': ('再議' if redo else '') + NO.match(no).group(0), 'title': g('title') + ('（再議後）' if after else ''), 'date': date or None, 'result_orig': res or None,
                              'check': None if res else '結果の欄が空'}
                        if len(rs) > 1:
                            it['process_orig'] = '／'.join(f'{d} {r}'.strip() for d, r in zip(dl + [''] * (len(rs) - len(dl)), rs))
                        items.append(it)
                    elif not no and items and g('title') and not g('res'):
                        items[-1]['title'] += g('title')
    return items


def load_transcribed(code, fn):
    """画像の PDF を目で読んで書き写した TSV（data/giketsu/transcribe/<code>/<PDF名>.tsv）。
    #heading は資料の見出し（会期の照合に使う）、#printed_count は資料に刷られた議決件数（行の数と照合）。"""
    p = os.path.join(ROOT, 'data', 'giketsu', 'transcribe', code, fn.rsplit('.pdf', 1)[0] + '.tsv')
    if not os.path.exists(p):
        return None
    meta, rows = {}, []
    for l in open(p, encoding='utf-8').read().splitlines():
        c = l.split('\t')
        if l.startswith('#'):
            meta[c[0][1:]] = c[1]
        elif c[0] != '番号' and l.strip():
            rows.append(c)
    assert meta.get('file') == fn, (p, meta.get('file'))
    # 資料に議決件数が刷られていれば行の数と照合（玉城町）。無ければ表の行の数（南伊勢町。通し番号の最後は #serial_last に残す）
    assert len(rows) == int(meta.get('printed_count') or meta['rows']), (p, len(rows))
    items = []
    for c in rows:              # 5列目（任意）は1つのマスに2段ある日付・結果（「3月3日 委員会付託／3月18日 可決」）
        no, t, d, res = c[:4]
        if not nf(no).strip():          # 議案番号の無い行（選挙・委員の選任・中間報告）は、文字の層がある号と同じく取り込まない
            continue
        it = {'no': nf(no), 'title': nf(t), 'date': nf(d) or None, 'result_orig': nf(res) or None, 'check': None if res else '結果の欄が空'}
        if len(c) > 4 and c[4]:
            it['process_orig'] = nf(c[4])
        items.append(it)
    return items, nf(meta['heading'])


def main():
    code = sys.argv[1]
    cfg = json.load(open(os.path.join(ROOT, 'scripts', 'giketsu', 'cfg', f'resultpdf_{code}.json'), encoding='utf-8'))
    base = os.path.join(ROOT, cfg['base'])
    rows = [dict(zip(cfg['manifest_cols'], l.split('\t'))) for l in open(os.path.join(base, 'manifest.tsv'), encoding='utf-8').read().splitlines() if l]
    sessions, report, used = [], [], {}
    for r in rows:
        if r.get('file') in (None, '', 'NG') or not r['file'].lower().endswith('.pdf'):
            continue
        label = ' '.join(r[c] for c in cfg.get('label_cols', ['label']))
        if cfg.get('label_re'):
            m = re.search(cfg['label_re'], label)
            if not m:
                report.append(f'会期名を取れない\t{r["file"]}\t{label}')
                continue
            label = cfg.get('label_fmt', '{0}').format(*[nf(g) for g in m.groups()])
        if r['file'] in used:                       # 別の会期のリンクが同じファイルを指す（朝日町の令和2年第1回定例会→H31-1）
            report.append(f'取り込まず：リンク先が別の会期（{used[r["file"]]}）と同じファイル\t{label}\t{r["file"]}')
            continue
        path = os.path.join(base, 'pdf', r['file'])
        items, fmt, head = read(path), 'text-pdf-table', None
        if items is None:
            tr = load_transcribed(code, r['file'])
            if tr is None:
                report.append(f'画像の PDF（文字の層が無い）\t{label}\t{r["file"]}')
                continue
            items, head, fmt = tr[0], tr[1], 'pdf-image-transcribed'
            report.append(f'画像の PDF を目で読んで書き写したものを使った\t{label}\t{r["file"]}')
        if not items:
            report.append(f'表を読めない\t{label}\t{r["file"]}')
            continue
        if not any(it['result_orig'] for it in items):
            report.append(f'取り込まず：結果の欄がすべて空（議決前の上程議案の一覧）\t{label}\t{r["file"]}')
            continue
        if head is None:
            with pdfplumber.open(path) as pdf:
                head = nf((pdf.pages[0].extract_text() or '').split('\n')[0])
        hk = re.search(r'第(\d+)回(?:\S*?議会)?(定例会|臨時会)', head)      # 「第4回南伊勢町議会臨時会」も照合する
        lk = re.search(r'第(\d+)回(定例会|臨時会)', label)
        hy, ly = re.search(r'(平成|令和)(\d+|元)年', head), re.search(r'(平成|令和)(\d+|元)年', nf(label))
        typo = cfg.get('head_typo', {}).get(r['file'])     # PDF の1行目の年の誤記（川越町 令和2年第3回定例会：行の議決日は令和2年9月で、見出しだけ「令和元年」）。確かめた根拠を設定に書き、note に残して取り込む
        if not typo and ((hk and lk and hk.groups() != lk.groups()) or (hy and ly and year_of(hy.group(0)) != year_of(ly.group(0)))):
            report.append(f'取り込まず：リンクの文字と PDF の1行目の会期が違う（{head}）\t{label}\t{r["file"]}')
            continue
        era_note = None
        if hy and ly and not typo and hy.group(0) != ly.group(0):     # 同じ年の元号の書き方だけが違う（2019年：平成31年／令和元年）。会期名は PDF の見出しの元号にする（2026-12-07 点検）
            era_note = f'会期名：リンクの文字は「{ly.group(0)}」だが PDF の見出しは「{hy.group(0)}」（同じ年）。PDF の見出しの書き方にした（2026-12-07 点検）。'
            report.append(f'会期名の元号を PDF の見出しに合わせた（{ly.group(0)}→{hy.group(0)}）\t{label}\t{r["file"]}')
            label = re.sub(r'(平成|令和)(\d+|元)年', hy.group(0), label, count=1)
        used[r['file']] = label
        prev = next((s for s in sessions if s['label'] == label), None)
        if prev:                # 1会期の資料が2つに分かれている（南伊勢町 平成27年第1回定例会「審議結果(1)」「(2)」）
            prev['items'] += items
            prev['notes'].append(f'この会期の資料の続き：{r["file"]}（sha256 {r["sha256"]}・{r.get("url")}）')
            continue
        if typo:
            report.append(f'PDF の見出しの誤記を認めて取り込んだ（{head}）	{label}	{r["file"]}')
        notes = ['資料は画像の PDF（文字の層が無い）。目で読んで書き写した（data/giketsu/transcribe/ の TSV）。資料に刷られた議決件数と行の数が合うことを確かめた。'] if fmt == 'pdf-image-transcribed' else []
        if era_note:
            notes.append(era_note)
        if typo:
            notes.append(typo)
        sessions.append({'label': label, 'year': year_of(label),
                         'source': {'file': r['file'], 'format': fmt, 'sha256': r['sha256'], 'kind': cfg['kind'],
                                    'fetched_at': cfg['fetched_at'], 'page_url': r.get('page_url'), 'url': r.get('url')},
                         'members': [], 'notes': notes, 'items': items})
    labels = [s['label'] for s in sessions]
    for x in sorted({x for x in labels if labels.count(x) > 1}):
        report.append(f'同じ会期名が複数\t{x}')
    sessions.sort(key=lambda s: s['year'], reverse=True)
    data = {'area_code': code, 'council': cfg['council'], 'schema': 'giketsu-v0-draft',
            'granularity': '議案×議決結果のみ（議員別の賛否なし）', 'roster_verified': None,
            'legend_note': cfg['legend_note'], 'sessions': sessions}
    out = os.path.join(ROOT, 'data', 'giketsu', cfg['out'])
    open(out, 'w', encoding='utf-8').write(json.dumps(data, ensure_ascii=False, indent=1) + '\n')
    open(os.path.join(base, 'report.txt'), 'w', encoding='utf-8').write('\n'.join(report) + '\n')
    nc = sum(1 for s in sessions for it in s['items'] if it['check'])
    print('会期', len(sessions), '議案', sum(len(s['items']) for s in sessions), 'check', nc)
    print('\n'.join(report))


if __name__ == '__main__':
    main()
