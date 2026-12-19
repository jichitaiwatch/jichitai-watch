"""半田市議会の議決結果PDFを、罫線の矩形で行・列を決めて読む（handa_build.py の再読み用・2026-12-08）。

文字の層から表を取り出す方法（pdfplumber の extract_tables）では、セルに複数行が連結して読める表や、見出しが見つからない表がある。
そのPDFは、罫線が細い長方形（rect）で描かれている。
  - 行の境目＝左端（x0が最小）の細い縦長の長方形（行ごとに1本）の上端・下端。
  - 列の境目＝その行の高さをまたぐ細い縦長の長方形のx。
  - 各セルの文字は、語の中心がセルに入るものを（上→下・左→右の順で）つなぐ。折り返した題名は同じセルの中で連結される。
見出し行（議案番号と審議結果を持つ行）で列の名前を決める。読めないときは None と理由を返す（推定で埋めない。D-25）。
"""
import os
import re
import sys

import pdfplumber

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from aichipref_build import nf, nsp  # noqa: E402


def read_rect(path):
    with pdfplumber.open(path) as pdf:
        text = nf('\n'.join((pg.extract_text() or '') for pg in pdf.pages))
        m = re.search(r'(令和|平成)(\d+|元)年第(\d+)回半田市議会(定例会|臨時会)?', text)
        label = f'{m.group(1)}{m.group(2)}年第{m.group(3)}回{m.group(4) or ""}' if m else None
        dm = re.findall(r'(?:令和|平成)(?:\d+|元)年\d+月\d+日（[^）]*）[^\n]{0,20}', text)
        date_orig = re.sub(r'\s+', '', dm[0]) if len(dm) == 1 else None
        items, parent, cols, idx_sub = [], None, None, []
        for pg in pdf.pages:
            thin_v = [r for r in pg.rects if r['x1'] - r['x0'] < 1.5 and r['bottom'] - r['top'] > 5]
            if not thin_v:
                continue
            xmin = min(r['x0'] for r in thin_v)
            ys = sorted({round(r['top'], 1) for r in thin_v if abs(r['x0'] - xmin) < 1} | {round(r['bottom'], 1) for r in thin_v if abs(r['x0'] - xmin) < 1})
            b = []
            for y in ys:
                if not b or y - b[-1] > 3:
                    b.append(y)
            words = pg.extract_words()
            for top, bot in zip(b, b[1:]):
                xs = sorted({round(r['x0']) for r in thin_v if r['top'] <= top + 2 and r['bottom'] >= bot - 2}
                            | {round(r['x1']) for r in thin_v if r['top'] <= top + 2 and r['bottom'] >= bot - 2})
                ws = [w for w in words if top - 1 <= (w['top'] + w['bottom']) / 2 <= bot + 1]
                if not ws:
                    continue
                edges = []
                for x in xs:
                    if not edges or x - edges[-1] > 3:
                        edges.append(x)
                cs = []
                for a, c in zip(edges, edges[1:]):
                    cw = sorted([w for w in ws if a - 1 <= (w['x0'] + w['x1']) / 2 <= c + 1], key=lambda w: (round(w['top'] / 3), w['x0']))
                    cs.append(re.sub(r'\s+', '', nf(''.join(w['text'] for w in cw))))
                if not any(cs):
                    continue
                if any(c == '議案番号' for c in cs) and any(c == '審議結果' for c in cs):
                    cols = {c: i for i, c in enumerate(cs) if c}
                    idx_sub = [i for i, c in enumerate(cs) if not c]
                    continue
                if cols is None:
                    continue
                g = lambda k: cs[cols[k]] if k in cols and cols[k] < len(cs) else ''
                no, title, com, res = g('議案番号'), g('議案題名'), g('付託委員会'), g('審議結果')
                sub = ''.join(cs[i] for i in idx_sub if i < len(cs))
                if not (no or title or sub or res):
                    continue
                if no:
                    parent = {'no': nsp(no), 'title': title or sub, 'committee': com or None, 'result': res or None, 'subs': [], 'day': g('日程')}
                    items.append(parent)
                elif parent is not None and (sub or title):
                    parent['subs'].append({'title': sub or title, 'committee': com or None, 'result': res or None})
                elif parent is not None and res and not parent['result']:
                    parent['result'] = res
        if cols is None or not items:
            return None, '罫線でも表の見出しが見つからない'
        return (label, date_orig, items), None


def read_words(path):
    """罫線が点線（画像の細かい点）で描かれていて表として読めないPDF用。語の位置だけで読む。
    列：見出しの「議案番号」「付託」「審議結果」の左端から決める（議案番号の列＝番号の語、題名の列＝その右〜付託の左、審議結果の列＝右端）。
    行：番号の語・審議結果の語の縦の位置を行の中心とし、題名・付託委員会・結果の補足（「（全会一致）」）を、縦に近い中心へ寄せる
    （折り返した題名は番号の行の上下に並ぶため）。番号も結果も無い行（会議録署名議員の指名・報告・会期の決定など）は項目にしない。"""
    with pdfplumber.open(path) as pdf:
        text = nf('\n'.join((pg.extract_text() or '') for pg in pdf.pages))
        m = re.search(r'(令和|平成)(\d+|元)年第(\d+)回半田市議会(定例会|臨時会)?', text)
        label = f'{m.group(1)}{m.group(2)}年第{m.group(3)}回{m.group(4) or ""}' if m else None
        dm = re.findall(r'(?:令和|平成)(?:\d+|元)年\d+月\d+日（[^）]*）[^\n]{0,20}', text)
        date_orig = re.sub(r'\s+', '', dm[0]) if len(dm) == 1 else None
        geo, items = None, []
        for pg in pdf.pages:
            words = pg.extract_words()
            hdr_no = [w for w in words if nsp(w['text']) == '議案番号']
            hdr_res = [w for w in words if nsp(w['text']) in ('審議結果', '審議')]
            hdr_com = [w for w in words if nsp(w['text']) in ('付', '付託')]
            if any(nsp(w['text']) == '日程' and w['top'] < 160 for w in words):
                return None, '日程の列がある表（語の位置の読み方は使わない）'
            if hdr_no and hdr_res and hdr_com:
                h = hdr_no[0]
                geo = {'num_r': h['x1'] + 12, 'com_l': hdr_com[0]['x0'] - 12, 'res_l': hdr_res[0]['x0'] - 12, 'top': h['bottom'] + 22}
                top = geo['top']
            elif geo is None:
                continue
            else:
                top = 0
            body = [w for w in words if w['top'] > top and w['top'] < pg.height - 30]
            col = lambda w: 'n' if w['x1'] <= geo['num_r'] else ('c' if geo['com_l'] <= w['x0'] < geo['res_l'] else ('r' if w['x0'] >= geo['res_l'] else 't'))
            anchors = []
            for w in body:
                c = col(w)
                if c == 'n' or (c == 'r' and not nsp(w['text']).startswith('（')):
                    anchors.append((w['top'] + w['bottom']) / 2)
            anchors.sort()
            rows = []
            for y in anchors:
                if rows and y - rows[-1][-1] < 10:
                    rows[-1].append(y)
                else:
                    rows.append([y])
            ycs = [sum(r) / len(r) for r in rows]
            if not ycs:
                continue
            cells = [{'n': [], 't': [], 'c': [], 'r': []} for _ in ycs]
            for w in body:
                yc = (w['top'] + w['bottom']) / 2
                k = min(range(len(ycs)), key=lambda i: abs(ycs[i] - yc))
                if abs(ycs[k] - yc) > 11:
                    continue
                cells[k][col(w)].append(w)
            for cl in cells:
                j = lambda ws: re.sub(r'\s+', '', nf(''.join(w['text'] for w in sorted(ws, key=lambda w: (round(w['top'] / 3), w['x0'])))))
                no, title, com, res = j(cl['n']), j(cl['t']), j(cl['c']), j(cl['r'])
                if not (no or res):
                    continue
                items.append({'no': nsp(no), 'title': title, 'committee': com or None, 'result': res or None, 'subs': [], 'day': ''})
        if geo is None or not items:
            return None, '語の位置でも表の見出しが見つからない'
        return (label, date_orig, items), None
