"""扶桑町議会（233625）：議会だよりの「議員別審議結果一覧表」を、文字の位置で読む（2026-12-04）。

資料：議会だより（町のサイトのPDF。運営者側で保存。`_ai-out/giketsu-batch/aichi/233625/pdf/`）。
表の罫線が一部抜けていて、表として読むと1つのマスに数人分の記号が入るため、文字の座標で読む。
  - 見出し「令和8年第2回（3月）扶桑町議会定例会 議員別審議結果一覧表」（字が2重に印字されている）→ 会期名。
  - 議員の氏名：「議案等」の行から最初の「◆」の行までの間の、縦書きの字の列（x がそろう字を上から順に）。「議決結果」の列は除く。
  - 議案の行：「第N号」の字の y。その行から次の行の手前までの帯で、各議員の列の x にある記号を読む。
  - 凡例は誌面の「賛否状況 ○：賛成 ●：反対 ＼：欠席 －：議長は採決に加わらない。 ※：討論者」。「※」は記号に付けて残す（統一語は記号のほう）。
読めない（列の数と記号の数が合わない等）の行は取り込まず report に書く。
使い方（リポジトリ直下）: python -X utf8 -I scripts\\giketsu\\fuso_build.py
"""
import collections
import glob
import hashlib
import json
import os
import re
import unicodedata

import pdfplumber

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE = os.path.join(ROOT, '_ai-out', 'giketsu-batch', 'aichi', '233625')
OUT = os.path.join(ROOT, 'data', 'giketsu', '23', '233625.json')
SYM = {'〇': '○', '○': '○', '◯': '○', '●': '●', 'ｰ': '－', '－': '－', '-': '－', 'ー': '－', '―': '－', '−': '－', '△': '△', '＼': '＼', '\\': '＼', '/': '＼'}
ERA = {'平成': 1988, '令和': 2018}


def load_pub():
    """manifest.tsv のリンクの文字「第250号令和4年2月1日発行」から、ファイル→(元号, 年, 月)"""
    pub = {}
    for l in open(os.path.join(BASE, 'manifest.tsv'), encoding='utf-8'):
        c = l.rstrip('\n').split('\t')
        m = re.search(r'(平成|令和)(\d+|元)年(\d+)月\d+日発行', unicodedata.normalize('NFKC', c[0]))
        if m:
            pub[c[3]] = (m.group(1), 1 if m.group(2) == '元' else int(m.group(2)), int(m.group(3)))
    return pub


PUB = {}
STD = ('賛成', '反対', '欠席', '退席', '棄権', '除斥', '議長')


def page_legend(text):
    """表の下の「賛否状況 ○：賛成 ●：反対 ＼：欠席 －：議長は採決に加わらない。」から、記号→(資料の語, 統一語)。号ごとに違う（＼が欠席・退席・棄権）"""
    lg = {}
    for k, w in re.findall(r'([〇○●△＼－−ーｰ―])\s*：\s*([^\s。○〇●△＼－−ーｰ―※]+)', text):
        k = SYM.get(k, k)
        std = '議長' if w.startswith('議長') else next((x for x in STD if x in w), None)
        lg[k] = (w, std)
    return lg
# 文字の層で1字目が空白になる氏名（画像で確かめた：268号 p8 の見出しは「兼松伸行」。2026-12-04）
NAME_FIX = {'松伸行': '兼松伸行'}


def nf(s):
    return unicodedata.normalize('NFKC', s or '')


def dedupe(cs):
    """同じ字が同じ位置に2重に印字されたものを1つにする"""
    out = []
    for c in sorted(cs, key=lambda c: (round(c['top']), c['x0'])):
        if out and out[-1]['text'] == c['text'] and abs(out[-1]['x0'] - c['x0']) < 3 and abs(out[-1]['top'] - c['top']) < 3:
            continue
        out.append(c)
    return out


def lines_of(cs, tol=3):
    rows = []
    for c in sorted(cs, key=lambda c: c['top']):
        if rows and abs(rows[-1][0] - c['top']) <= tol:
            rows[-1][1].append(c)
        else:
            rows.append([c['top'], [c]])
    return [(y, ''.join(c['text'] for c in sorted(r, key=lambda c: c['x0'])), sorted(r, key=lambda c: c['x0'])) for y, r in rows]


def cluster_x(cs, tol=4):
    cols = []
    for c in sorted(cs, key=lambda c: c['x0']):
        if cols and c['x0'] - cols[-1][-1]['x0'] <= tol:
            cols[-1].append(c)
        else:
            cols.append([c])
    return cols


def read_page(page, pub=None):
    cs = dedupe([c for c in page.chars if c['x0'] >= 0 and c['x1'] <= page.width and c['text'].strip()])
    lines = lines_of(cs)
    heads = [(y, t, min(c['x0'] for c in r)) for y, t, r in lines if '議員別審議結果一覧表' in t]
    if not heads:
        return []
    out = []
    allcs = cs
    for hi, (hy, ht, hx) in enumerate(heads):
        cs = [c for c in allcs if c['x0'] >= hx - 60]          # 見開きのページ：表の左の別のページの字を除く（249号）
        lines = lines_of(cs)
        ny = heads[hi + 1][0] if hi + 1 < len(heads) else page.height + 1
        m = re.search(r'(平成|令和)\s*([0-9０-９]+|元)\s*年\s*第\s*([0-9０-９]+)\s*回\s*[（(]\s*([0-9０-９]+)\s*月\s*[）)]\s*扶桑町議会\s*(定例会|臨時会)', ht)
        yr_note = None
        if not m and pub:
            m2 = re.search(r'第\s*([0-9０-９]+)\s*回\s*[（(]\s*([0-9０-９]+)\s*月\s*[）)]\s*扶桑町議会\s*(定例会|臨時会)', ht)
            if m2:                                          # 見出しに年が無い号（248〜251号）：一覧のページの発行日の年。会期の月が発行の月より後なら前の年
                pe, py, pm = pub
                sy = py - (1 if int(nf(m2.group(2))) > pm else 0)
                m = re.search(r'(平成|令和)(\d+|元)年第(\d+)回[（(](\d+)月[）)]扶桑町議会(定例会|臨時会)',
                              f'{pe}{sy}年第{nf(m2.group(1))}回（{nf(m2.group(2))}月）扶桑町議会{m2.group(3)}')
                yr_note = f'見出しに年が無い。年は一覧のページの発行日（{pe}{py}年{pm}月）から'
        if not m:
            if re.search(r'…|・・|[0-9０-９]+\s*[PＰ]', ht):
                continue                                    # 表紙の目次の行
            out.append(('problem', f'会期名を読めない見出し「{ht[:40]}」'))
            continue
        era, y, k, mo, kind = m.group(1), nf(m.group(2)), nf(m.group(3)), nf(m.group(4)), m.group(5)
        label = f'{era}{y}年第{k}回（{mo}月）{kind}'
        year = ERA[era] + (1 if y == '元' else int(y))
        sub = [(y2, t, r) for y2, t, r in lines if hy < y2 < ny]
        ya = next((y2 for y2, t, r in sub if '議案等' in t), None)
        yd = next((y2 for y2, t, r in sub if ya is not None and y2 > ya and (t.startswith(('◆', '♦')) or '◆議案' in t or '◆請願' in t or '◆発議' in t)), None)   # 表の上の全員賛成の一覧にも◆がある（250号）
        if ya is not None and yd is None:                  # 「◆陳情」の行が字に無い号（248号）：「議案等」の次の行から
            yd = next((y2 for y2, t, r in sub if y2 > ya + 5), None)
        if ya is None or yd is None:
            out.append(('problem', f'{label}：「議案等」または「◆」の行が無い'))
            continue
        xa = next(c['x0'] for y2, t, r in sub if '議案等' in t for c in r if c['text'] == '議')
        yk = next((y2 for y2, t, r in sub if '会派' in t and y2 < yd), ya - 14)   # 「議案等」が氏名より下の号がある（250号）
        band = [c for c in cs if min(yk, ya - 14) <= c['top'] < yd - 2 and c['x0'] > xa + 40]
        bl = collections.Counter(round(c['top']) for c in band)
        y0 = min(y for y, n in bl.items() if n >= max(bl.values()) - 2)   # 氏名の1字目の行（その上は会派名の字）
        band = [c for c in band if c['top'] >= y0 - 2]
        cols = [cl for cl in cluster_x(band) if len(cl) >= 2]
        names = []
        rx = None
        for cl in cols:
            nm = ''.join(c['text'] for c in sorted(cl, key=lambda c: c['top'])).replace('　', '')
            if re.search('議決|結果|議案', nm):
                if re.search('決|果', nm):
                    rx = sum((c['x0'] + c['x1']) / 2 for c in cl) / len(cl)   # 「議決結果」の列
                continue
            names.append((sum((c['x0'] + c['x1']) / 2 for c in cl) / len(cl), NAME_FIX.get(nm, nm)))
        if len(names) < 8:
            out.append(('problem', f'{label}：議員の列を読めない（{len(names)}列）'))
            continue
        # 議案の行：議員の列に記号が並ぶ y（近い y はまとめる。●※ のずれ）。番号（第N号）は無い行もある（陳情）
        yend = next((y2 for y2, t, r in sub if y2 > yd and '賛否状況' in t), ny)
        lgt = next((t for y2, t, r in lines_of(allcs) if yd < y2 < ny and '賛否状況' in t), '')   # 凡例は表の左端より左から始まる号がある
        legend = page_legend(lgt)
        if not legend:
            out.append(('problem', f'{label}：凡例（賛否状況）が読めない'))
            continue
        xs = [x for x, _ in names]
        sc = sorted([c for c in cs if yd < c['top'] < yend - 2 and (c['text'] in SYM or c['text'] in '議長')
                     and min(abs((c['x0'] + c['x1']) / 2 - x) for x in xs) <= 7], key=lambda c: c['top'])
        grp = []
        for c in sc:
            if grp and c['top'] - grp[-1][-1]['top'] <= 8:
                grp[-1].append(c)
            else:
                grp.append([c])
        rys = [sum(c['top'] for c in g) / len(g) for g in grp if len(g) >= max(3, len(names) // 3)]
        gaps = sorted(b - a for a, b in zip(rys, rys[1:]))
        rh = min(gaps[len(gaps) // 2] if gaps else 30, 32)          # 行の高さ（中央値）
        diag = ([l for l in page.lines if abs(l['x1'] - l['x0']) > 5 and abs(l['bottom'] - l['top']) > 5]
                + [l for l in page.curves if 5 < l['x1'] - l['x0'] < 25 and l['bottom'] - l['top'] > 1.5 * (l['x1'] - l['x0'])])   # マスの斜線（線か曲線の図形）
        tol = 0.45 * min(b - a for a, b in zip(sorted(xs), sorted(xs)[1:]))   # 列の間隔の半分弱（記号が列の中心からずれる号がある）
        rows = []
        for ri, ry in enumerate(rys):
            top = (rys[ri - 1] + ry) / 2 if ri else max(yd + 4, ry - 14)
            bot = (rys[ri + 1] + ry) / 2 if ri + 1 < len(rys) else min(yend - 2, ry + 14)
            rows.append((ry, top, bot))
        items = []
        cat = '議案'
        raw = []                                            # 行ごとに：(番号, 件名, 結果, [(記号の並び, ※, 議長の字, ほかの字)])
        for ri, (ry, top, bot) in enumerate(rows):
            for y2, t, _ in sub:                            # 区分＝この行より上の最後の「◆議案」「◆意見書」など
                mc = re.search(r'[◆♦](議員提出議案|陳情、意見書|意見書案|議案|承認|認定|請願|陳情|意見書|発議|報告|同意|選挙|決議)', t)   # ♦ の号もある（249号）
                if mc and yd - 3 <= y2 < ry:
                    cat = mc.group(1)
            seg = [c for c in cs if top <= c['top'] < bot]
            left = ''.join(c['text'] for c in sorted([c for c in seg if c['x0'] < names[0][0] - 25 and not (rx is not None and abs((c['x0'] + c['x1']) / 2 - rx) <= 6)], key=lambda c: (round(c['top'] / 4), c['x0'])))
            left = left.replace('◆' + cat, '').replace('♦' + cat, '')
            mn = re.search(r'第\s*[0-9０-９]+\s*号', left)
            no = cat + nf(mn.group(0)).replace(' ', '') if mn else ''
            ttl = (left[:mn.start()] + left[mn.end():]) if mn else re.sub('^' + re.escape(cat), '', left)   # 件名は番号の行の上の行から始まる（249号）
            ttl = ttl.strip()
            short = len(ttl) < 6                            # 件名が行の帯からはみ出て一部しか読めない
            rseg = [c for c in cs if ry - rh * 0.62 <= c['top'] < ry + rh * 0.62]     # 結果は縦書きで行の上下にはみ出る
            WORD = r'(不採択|趣旨採択|採択|否決|可決|不認定|認定|不承認|承認|不同意|同意)(・(可決|認定|承認))?'
            best, txt = None, ''
            for rc in (sorted([c for c in rseg if rx is not None and abs((c['x0'] + c['x1']) / 2 - rx) <= 6], key=lambda c: c['top']),      # 縦書き
                       sorted([c for c in rseg if rx is not None and rx - 18 <= (c['x0'] + c['x1']) / 2 <= names[0][0] - tol],
                              key=lambda c: (round(c['top']), c['x0']))):                                                         # 横書き（237号）
                txt = ''.join(c['text'] for c in rc)
                ms = list(re.finditer(WORD, txt))
                if ms:
                    best = min(ms, key=lambda m: abs(sum(c['top'] for c in rc[m.start():m.end()]) / (m.end() - m.start()) - ry))
                    break
            res = best.group(0) if best else txt   # 結果の語の形が無ければ読んだ字のまま
            cells = []
            for x, nm in names:
                hit = [c for c in seg if abs((c['x0'] + c['x1']) / 2 - x) <= tol]
                sy = [SYM[c['text']] for c in hit if c['text'] in SYM]
                if not sy and any(l['x0'] - 1 <= x <= l['x1'] + 1 and l['top'] <= ry <= l['bottom'] for l in diag):
                    sy = ['＼']                              # マスに引かれた斜線（凡例「＼：欠席」。文字ではなく線）
                cells.append((sy, any(c['text'] == '※' for c in hit),
                              any(c['text'] in '議長' for c in hit)))
            if not any(c[0] or c[2] for c in cells):
                continue                                    # 記号の無い行（ページの下の号の番号など）
            raw.append((no, ttl, res, cells, short))
        # 議長の列：どこかの行に「議長」の字か「－」（凡例：議長は採決に加わらない）がある列。結合したマスで空の行も議長とする
        chair = {i for _, _, _, cells, _ in raw for i, c in enumerate(cells) if c[2] or (c[0] == ['－'] and legend.get('－', ('', ''))[1] == '議長')}
        for no, ttl, res, cells, short in raw:
            votes, cnt, bad, empty = {}, {}, [], []
            for i, (sy, star, chtxt) in enumerate(cells):
                nm = names[i][1]
                if len(sy) > 1:
                    bad.append(f'{nm}:{"".join(sy)}')
                    continue
                if chtxt and not sy:
                    v = {'orig': '議長', 'std': '議長'}
                elif sy:
                    v = {'orig': sy[0] + ('※' if star else ''), 'std': legend.get(sy[0], (None, None))[1]}
                elif i in chair:
                    v = {'orig': None, 'std': '議長'}            # 議長の列の結合したマス
                else:
                    v = {'orig': None, 'std': None}
                    empty.append(nm)
                votes[str(i + 1)] = v
                if v['std']:
                    cnt[v['std']] = cnt.get(v['std'], 0) + 1
            if bad:
                out.append(('problem', f'{label} {no or cat + "（番号なし）"}：1つのマスに記号が2つ以上（{"・".join(bad[:4])}）。この議案は取り込まず'))
                continue
            ck = [f'記号の無いマス（{"・".join(empty)}）。空のまま'] if empty else []
            if not no:
                ck.append(f'番号が表に無い（{cat}）')
                if re.search(r'.(陳情|意見書|請願)|不', ttl):
                    ck.append('件名に番号の欄・結果の欄の字が混ざっている（資料の字の並びのまま）')
            if short:
                ck.append('件名は一部しか読めていない（資料の字のまま）')
            items.append({'no': no, 'title': ttl, 'result_orig': res or None,
                          'check': '／'.join(ck) or None, 'counts': cnt, 'votes': votes})
        out.append(('table', label, year, [n for _, n in names], items, lgt.strip(), yr_note))
    return out


TR = os.path.join(ROOT, 'data', 'giketsu', 'transcribe', '233625')
POS = {'可決', '原案可決', '採択', '認定', '承認', '同意'}


def load_transcribed(report):
    """全ページが画像の号（241・259・261）：誌面の画像を目で読んで書き写した TSV（郡上と同じやり方）を読む。
    TSV：先頭の「#キー<TAB>値」（label・year・file・page・legend・members）、見出しの行、行ごとに 番号・件名・結果・議員ごとの記号。"""
    out = []
    for t in sorted(glob.glob(os.path.join(TR, '*.tsv'))):
        meta, rows = {}, []
        for ln in open(t, encoding='utf-8').read().splitlines():
            c = ln.split('\t')
            if ln.startswith('#'):
                meta[c[0][1:]] = c[1:]
            elif c[0] != '番号':
                rows.append(c)
        names = meta['members']
        lgt = meta['legend'][0]
        legend = page_legend(lgt)
        fn = meta['file'][0]
        f = os.path.join(BASE, 'pdf', fn)
        items = []
        for r in rows:
            no, ttl, res, sy = r[0], r[1], r[2], r[3:]
            assert len(sy) == len(names), (t, no)
            votes, cnt = {}, {}
            for i, s in enumerate(sy):
                std = legend.get(s.rstrip('※'), (None, None))[1]
                assert std, (t, no, s)
                votes[str(i + 1)] = {'orig': s, 'std': std}
                cnt[std] = cnt.get(std, 0) + 1
            ck = [] if no else ['番号が表に無い（陳情）']
            a, b = cnt.get('賛成', 0), cnt.get('反対', 0)
            if (res in POS) != (a > b):
                ck.append(f'結果の語と賛否の数が合わない（賛成{a}・反対{b}）')
            items.append({'no': no, 'title': ttl, 'result_orig': res, 'check': '／'.join(ck) or None, 'counts': cnt, 'votes': votes})
        out.append({'label': meta['label'][0], 'year': int(meta['year'][0]),
                    'source': {'file': fn, 'format': 'pdf-image-transcribed', 'sha256': hashlib.sha256(open(f, 'rb').read()).hexdigest(),
                               'kind': '議会だよりの議員別審議結果一覧表（町のサイトのPDF。運営者側で保存）。全ページが画像のため、画像を目で読んで書き写した',
                               'fetched_at': '2026-12-03', 'page_url': 'https://www.town.fuso.lg.jp/gikai/1003852/index.html', 'url': None},
                    'chair_seats': sorted({int(k) for it in items for k, v in it['votes'].items() if v['std'] == '議長'}),
                    'notes': [f'{fn} p{meta["page"][0]}（画像を目で読んで書き写し：data/giketsu/transcribe/233625/{os.path.basename(t)}）', f'凡例（資料の文）：{lgt}'],
                    'members': [{'seat': i + 1, 'name': n, 'group': None, 'vacant': False} for i, n in enumerate(names)],
                    'items': items})
        report[:] = [x for x in report if not x.endswith('\t' + fn)]
        report.append(f'画像の号を書き写しで取り込み\t{meta["label"][0]}\t{len(items)}件\t{fn}')
    return out


def main():
    PUB.update(load_pub())
    sessions, report = {}, []
    files = sorted(glob.glob(os.path.join(BASE, 'pdf', '*.pdf')))
    for f in files:
        fn = os.path.basename(f)
        found = False
        with pdfplumber.open(f) as pdf:
            for pi, page in enumerate(pdf.pages):
                txt = page.extract_text() or ''
                if '審議結果一覧表' not in txt.replace('審審議議結結果果一一覧覧表表', '審議結果一覧表'):
                    continue
                for r in read_page(page, PUB.get(fn)):
                    if r[0] == 'problem':
                        report.append(f'{r[1]}\t{fn} p{pi + 1}')
                        continue
                    found = True
                    _, label, year, names, items, lgt, yr_note = r
                    key = (label, tuple(names))
                    s = sessions.setdefault(key, {'label': label, 'year': year, 'names': names, 'items': [], 'files': [], 'legend': lgt, 'yr_note': yr_note})
                    seen = {json.dumps(it, ensure_ascii=False, sort_keys=True) for it in s['items']}
                    s['items'] += [it for it in items if json.dumps(it, ensure_ascii=False, sort_keys=True) not in seen]   # 見開きが2ページに同じに入る号（249号）
                    s['files'].append((fn, f, pi + 1))
        if not found:
            report.append(f'議員別審議結果一覧表を読めない（無い・画像・形が違う）\t{fn}')
    out = []
    for (label, names), s in sessions.items():
        fn, f, p = s['files'][0]
        same = [k for k in sessions if k[0] == label]
        out.append({'label': label + (f'（表{same.index((label, names)) + 1}・議員の組が違う）' if len(same) > 1 else ''), 'year': s['year'],
                    'source': {'file': fn, 'format': 'pdf-text-position', 'sha256': hashlib.sha256(open(f, 'rb').read()).hexdigest(),
                               'kind': '議会だよりの議員別審議結果一覧表（町のサイトのPDF。運営者側で保存）', 'fetched_at': '2026-12-03',
                               'page_url': 'https://www.town.fuso.lg.jp/gikai/1003852/index.html', 'url': None},
                    'chair_seats': sorted({int(k) for it in s['items'] for k, v in it['votes'].items() if v['std'] == '議長'}),
                    'notes': [f'{fn} p{p}', f'凡例（資料の文）：{s["legend"]}'] + ([s['yr_note']] if s['yr_note'] else []), 'members': [{'seat': i + 1, 'name': n, 'group': None, 'vacant': False} for i, n in enumerate(names)],
                    'items': s['items']})
    out += load_transcribed(report)
    out.sort(key=lambda s: (s['year'], s['label']))
    data = {'area_code': '233625', 'council': '扶桑町議会', 'schema': 'giketsu-v0-draft',
            'granularity': '賛否が分かれた案件の議員別賛否（議会だより。号により全議案）',
            'roster_verified': False,
            'legend_note': '議会だよりの「議員別審議結果一覧表」。凡例は号ごとに違い（「＼」が欠席・退席・棄権のどれか、238号は「－：欠席」、236号は「△：採決時退席」）、表の下の「賛否状況」の文を会期ごとに読んで notes に残した。※（討論者）は記号に付けて残した。「議長は採決に加わらない」の議長の列は、結合したマスで空の行も議長とした。表の罫線が一部抜けているため、文字の位置で列を読んだ。欠席の「＼」は文字ではなくマスに引かれた斜線で、線の図形から読んだ。氏名の1字目が文字の層で空白になる「松伸行」は、画像で「兼松伸行」と確かめて直した。会派は付けていない。',
            'sessions': out}
    open(OUT, 'w', encoding='utf-8').write(json.dumps(data, ensure_ascii=False, indent=1) + '\n')
    rep = [f'{s["label"]}\t{s["notes"][0]}\t{len(s["items"])}件\t議員{len(s["members"])}' for s in out] + [''] + report
    open(os.path.join(BASE, 'report.txt'), 'w', encoding='utf-8').write('\n'.join(rep) + '\n')
    print('\n'.join(rep))
    print('会期', len(out), '議案', sum(len(s['items']) for s in out))


if __name__ == '__main__':
    main()
