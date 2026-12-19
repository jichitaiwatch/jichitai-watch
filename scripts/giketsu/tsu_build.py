"""津市議会（242012）：つ市議会だよりの「議決結果一覧表」を取り込む（2026-12-03）。

資料：https://www.gikai.city.tsu.mie.jp/htm/dayori.htm の各号のページごとのPDF（取得は調査用の UA・fetch_link_list.py）。
表の形：【全会一致（出席全議員が賛成）で…】【賛成多数で…】などの見出しの下に、議案番号・議案名（・概要）の表。
賛成多数の表にだけ氏名の欄がある：第15〜44号は「反対議員」、第45〜83号は「賛成しなかった議員」。否決・不採択の表は「賛成議員」。
扱い（運営者裁定 2026-12-02・確認 tsu-sanpi-check/2。`giketsu-sanpi-survey-aichi-mie-20261129.md` §6-0）：
  - 「反対議員」→ 反対。「賛成しなかった議員」→ 資料の語を orig に残し、区分は反対。「（退席）」の付いた氏名 → 退席（会議録に退席の記録が無いことを check に書く）。
  - 「賛成議員」→ 賛成。
  - 氏名の載らない議員は空のまま（賛成で埋めない。議場を離れていた議員も載らないため。D-25）。
  - 全会一致の表の議案は、議員別の欄なし（votes 空）で、結果の見出しを result_orig に書く。
  - 議員（members）は、その会期の表に氏名が載った議員だけ（名簿は資料に無い）。
氏名の欄で、改行で氏名が区切りなく続く（「竹下幸智子藤本ともこ」）ことがある。全号で「、」で区切られて単独で出た氏名を名簿にし、
その名簿の氏名の並びにちょうど分けられるときだけ分ける。分けられないものはそのまま残し check に書く。
会期名：表紙の目次の「令和8年第3回津市議会定例会」、無ければ議決結果のページの「平成22年第4回定例会では」。
直し（2026-12-17）：続きのページで表の先頭の行だけが繰り返される号は、前のページの見出しを引き継ぐ。1冊に臨時会の表も載る号（第17・25・48・62号）は会期を分ける。
第33号18ページの「第31号の訂正」の表は会期の議案ではないので読まず、第31号の件名を訂正後のものにする。機械で読めない号は tsu_handcopied.tsv（紙面の書き写し）を使う。
使い方（リポジトリ直下）: python -X utf8 -I scripts\\giketsu\\tsu_build.py
"""
import collections
import glob
import hashlib
import json
import os
import pickle
import re
import sys
import unicodedata

import pdfplumber

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE = os.path.join(ROOT, '_ai-out', 'giketsu-batch', 'mie', '242012')
PDF = os.path.join(BASE, 'pdf')
OUT = os.path.join(ROOT, 'data', 'giketsu', '24', '242012.json')
ERA = {'平成': 1988, '令和': 2018}
SESS = re.compile(r'(平成|令和)\s*([0-9０-９]+|元)\s*年\s*第\s*([0-9０-９]+)\s*回\s*(?:津市議会\s*)?(定例会|臨時会)')
NO = re.compile(r'^(議案|請願|陳情|認定|承認|報告|同意|諮問|議員提出議案|発議|意見書|決議|案)?第[0-9０-９]+号')


def nf(s):
    return unicodedata.normalize('NFKC', s or '')


def ns(s):
    return re.sub(r'\s+', '', (s or '').replace('\n', ''))


def issue_pages():
    by = collections.defaultdict(list)
    for f in glob.glob(os.path.join(PDF, '*-*.pdf')):
        m = re.match(r'(\d+)-(\d+)\.pdf$', os.path.basename(f))
        if m:
            by[int(m.group(1))].append((int(m.group(2)), f))
    return {k: [f for _, f in sorted(v)] for k, v in by.items()}


def load_pages(files):
    """ページごとの（ファイル名, 全文, [(表の枠, 表)], [(行の文字, 上, 下)]）"""
    out = []
    for f in files:
        with pdfplumber.open(f) as pdf:
            for page in pdf.pages:
                text = page.extract_text() or ''
                tabs = [(t.bbox, t.extract()) for t in page.find_tables()] if re.search(r'号', text) and re.search(r'[案認請]', text) else []
                lines = [(l['text'], l['top'], l['bottom']) for l in page.extract_text_lines()] if tabs else []
                out.append((os.path.basename(f), text, tabs, lines))
    return out


HEADROW = re.compile(r'(議案|請願)番号')
SECT = re.compile(r'【|否決|不採択|可決|採択|全会一致|賛成多数')
TALK = re.compile(r'^.{0,4}[《〈]')              # 《反対討論 …》《棄権理由 …》などの囲みの文章（件名ではない。先頭にふりがなが混ざることがある）
# 表の読み取りで崩れる件名（同じページの文と表の見た目で確かめた値。2026-12-17）
FIX = {
    (62, '請願第3号'): '新型コロナ禍による米危機対策の改善を求める請願書',
    (62, '議案第47号'): '津市行政組織条例の一部の改正について',
    (35, '議案第91号'): '財産の購入について',
    (24, '議案第102号'): '津市榊原地区集会所の指定管理者の指定について',   # 「榊」が外字で文字として読めない（ページの画像で確かめた）
    (24, '議案第111号'): '津市榊原中央集会所の指定管理者の指定について',                 # 件名・概要・討論の欄がつながって読める行（同じページで確かめた）
    (31, '意見書第1号'): 'ホテル・旅館等建築物の耐震化の促進に関する意見書について',       # 第31号は2件の件名が逆。第33号18ページの訂正のとおり
    (31, '意見書第2号'): '「地方税財源の充実確保」を求める意見書について',
}
# 1冊に定例会と臨時会の表が載る号：臨時会の議案の番号（ページの見出しと件数で確かめた。2026-12-17）
SPLIT = {
    17: ('平成22年第1回臨時会', [f'議案第{i}号' for i in range(1, 7)]),
    25: ('平成24年第1回臨時会', [f'議案第{i}号' for i in range(1, 5)]),
    48: ('平成29年第2回臨時会', ['承認第2号', '議案第71号', '議案第72号']),
    62: ('令和3年第1回臨時会', ['承認第2号', '承認第3号', '議案第47号']),
}
HAND = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tsu_handcopied.tsv')


def load_hand():
    """紙面の書き写し：[(号, 会期名, [(見出し, 氏名の欄の見出し, [[番号, 件名, 氏名]])])]。印刷された件数と合わなければ止める。"""
    out = []
    for line in open(HAND, encoding='utf-8'):
        c = line.rstrip('\n').split('\t')
        if line.startswith('#') or not c[0]:
            continue
        if c[0][0] == '@':
            out.append((int(c[0][1:]), c[1], [], int(c[2])))
        elif c[0][0] == '=':
            out[-1][2].append((c[0][1:], c[1] or None, []))
        else:
            if not NO.match(c[0]):
                raise ValueError(line)
            out[-1][2][-1][2].append(c)
    for no, label, tabs, n in out:
        got = [r[0] for t in tabs for r in t[2]]
        if len(got) != n or len(set(got)) != n:
            raise ValueError(f'第{no}号 {label}：印刷 {n} 件・書き写し {len(got)} 件')
    return [o[:3] for o in out]


FIXNAMES = {(35, '議案第91号'): '長谷川正、岡村武'}


def words_rows(path):
    """表の罫線が字ごとに切れて読めないページ（第17号 16ページ目）：番号の列の位置と横罫線で行を分け、件名の列の字を集める。"""
    rows = []
    with pdfplumber.open(path) as pdf:
        pg = pdf.pages[0]
        ys = sorted({e['top'] for e in pg.edges if e['orientation'] == 'h' and e['width'] > 20 and e['x0'] < 200})
        ws = pg.extract_words(x_tolerance=1.5)
        for n in (w for w in ws if w['text'].startswith('議案第') and w['x0'] < 60):
            c = (n['top'] + n['bottom']) / 2
            top, bottom = max([y for y in ys if y <= c], default=0), min([y for y in ys if y > c], default=999)
            cell = [w for w in ws if 80 <= w['x0'] < 278 and top - 1 <= (w['top'] + w['bottom']) / 2 < bottom]
            if any('●' in w['text'] for w in cell):
                continue                                            # 第18号：質疑の見出しのページ
            rows.append([nf(n['text']), ''.join(w['text'] for w in sorted(cell, key=lambda w: (round(w['top']), w['x0']))), ''])
    return rows


def short_result(sec):
    """議決結果の欄に出す短い語（運営者裁定 2026-12-17）。表の見出しにある語だけを使う。見出しは result_heading に残す。"""
    if not sec:
        return None
    if '全会一致' in sec or '出席全議員が賛成' in sec:
        return '全会一致'
    for w in ('否決', '不採択', '継続審査', '賛成多数'):
        if w in sec:
            return w
    raise ValueError(f'短い語にできない見出し：{sec}')


def parse_pages(no, pages, notes):
    """議決結果の表：[(見出し, 氏名の欄の見出し or None, [[番号, 件名, 氏名の文字]])]、全文。
    ページをまたぐ表の扱い（2026-12-17 に直した）：
      - 続きの表には見出しの行が無い。列の数が同じなら、前の表の見出しを引き継ぐ。
      - 番号のマスがページをまたぐと、前のページの行は番号が空になり、次のページの頭に番号と討論の文章だけの行ができる。番号は後の行から取り、討論の行は件名にしない。"""
    out, prev, pend = [], None, None
    for name, text, tabs, lines in pages:
        for bbox, t in tabs:
            if no == 33 and name == '33-18.pdf' and bbox[1] > 480:
                continue                                            # 第31号の訂正の表（正・誤）
            hi = next((i for i, r in enumerate(t) if r and HEADROW.match(ns(r[0]))), None)
            if hi is None:
                if not prev or not any(r and (NO.match(nf(ns(r[0]))) or (not ns(r[0]) and len(r) == prev[2] and any(ns(c) for c in r))) for r in t):
                    continue
                sec, nc, body, cont = prev[0], prev[1], t, True
                if len(t[0]) != prev[2]:                                  # 列の数が違う続きの表：最後の列が氏名の並びのときだけ氏名として読む
                    last = [ns(r[-1]) for r in t if r and NO.match(nf(ns(r[0])))]
                    nc = len(t[0]) - 1 if nc is not None and len(t[0]) > 2 and last and all(re.fullmatch(r'[^0-9０-９。（）()の]{3,}', x) for x in last) else None
                    if len(t[0]) > 20:                                    # 文字が1字ずつの列に分かれる表：番号の行は words_rows で読む
                        continue
                above = [l for l in lines if bbox[1] - 40 <= l[2] <= bbox[1] + 2 and '【' in l[0]]
                if above:
                    sec = ns(above[-1][0])
                nh, paired = prev[3], prev[4]
            else:
                head = [ns(c) for c in t[hi]]
                nc = next((j for j, c in enumerate(head) if '議員' in c), None)
                nh = head[nc] if nc is not None else None
                m = re.match(r'(?:議案|請願)番号((?:議案|承認|認定|請願)第[0-9０-９]+号)', head[0])
                if m:                                                        # 第51〜53号：見出しの行と最初の議案の行がつながった表
                    t = t[:hi + 1] + [[m.group(1)] + [re.sub(r'^(議案名|概要|請願名)', '', c) for c in head[1:]]] + t[hi + 1:]
                above = [l[0] for l in lines if l[2] <= bbox[1] + 2 and SECT.search(l[0])]
                sec, body, cont = (ns(above[-1]) if above else ''), t[hi + 1:], False
                if not sec:
                    near = [ns(l[0]) for l in lines if l[2] <= bbox[1] + 2]
                    if near and near[-1] == '継続審査とされた議案':
                        sec = near[-1]
                    elif not near and prev and prev[3] == nh:                 # 続きのページ：表の先頭の行だけが繰り返され、上に何も無い
                        sec = prev[0]
                paired = any(len(r) > 1 and not ns(r[0]) and ns(r[1]) == '概要' for r in t[:hi + 3])   # 第66号〜：件名の行の下に概要の行がある形
            names = lambda r: ns(r[nc]) if nc is not None and nc < len(r) else ''
            rows = []
            for r in body:
                c0, c1 = nf(ns(r[0])), ns(r[1]) if len(r) > 1 else ''
                if re.fullmatch(r'(議案|承認|認定|請願|同意|諮問|報告|発議)第[0-9]+', c0) and '号' in c1:
                    c0, c1 = c0 + '号', c1.replace('号', '', 1)             # 「承認第2｜号専決処分の…」：番号の最後の字が件名の欄に入った行
                if c0 == '津案第1号部':
                    c0, c1 = '議案第1号', '津' + c1.replace('条例の一の改正', '条例の一部の改正')   # 第25号：番号と件名の字が入れ替わった行
                if c0.startswith('案第'):
                    c0 = '議' + c0                                          # 先頭の字が欠けた「案第113号」
                if len(r) == 5 and c1 == '津市' and ns(r[2]) and not ns(r[3]):
                    c1 += ns(r[2])                                          # 第24号：読めない字（外字）の所で件名が2つの欄に分かれた行
                if '●' in c1:
                    continue                                                # 第18号：質疑の見出しのページ（議決結果の表ではない）
                m = re.match(r'((?:議案|承認|認定|請願|意見書)第[0-9]+号)(.+)$', c0)
                if m:
                    c0, c1 = m.group(1), m.group(2) + c1                     # 第25号：件名の先頭の字が番号の欄に入った行
                if NO.match(c0):
                    if TALK.match(c1) or (no, c0) == (39, '認定第1号') and c1.startswith('ような'):   # 次のページに続いた討論の文
                        if pend is not None:
                            pend[0] = c0
                            pend = None
                        continue
                    pend = None
                    rows.append([c0, FIX.get((no, c0), c1), FIXNAMES.get((no, c0), names(r)).lstrip('、')])
                elif not paired and not c0 and c1 and not TALK.match(c1) and len(r) >= 3 and (nc is not None or ns(r[2])):
                    rows.append(['', c1, names(r)])                          # 番号が空の行：次のページの番号を待つ
                    pend = rows[-1]
                    pend.append((name, text))
                elif not c0 and names(r) and (rows or (cont and out)):
                    (rows or out[-1][2])[-1][2] += '、' + names(r)           # 氏名の続きの行
            ncol = len(t[0])
            if cont and out and out[-1][0] == sec:
                out[-1][2].extend(rows)
            elif rows:
                out.append((sec, nh, rows))
            prev = (sec, nc, ncol, nh, paired)
    for name, text, tabs, lines in pages:
        if tabs and any(len(t[0]) > 20 for _, t in tabs):
            sec = next((o[0] for o in out if o[0]), '')
            out.append((sec, None, words_rows(os.path.join(PDF, name))))
    # 番号を次のページから取れなかった行：そのページの文に出る番号のうち、表に無いものが1つだけならそれ
    have = {r[0] for _, _, rows in out for r in rows}
    for _, _, rows in out:
        for r in rows:
            if not r[0]:
                cand = []
                for m in re.finditer(r'(議員提出議案|議案|承認|認定|請願|同意|諮問)第([0-9]+)号', nf(ns(r[3][1]))):
                    if m.group(0) not in have and m.group(0) not in cand:
                        cand.append(m.group(0))
                if len(cand) == 1:
                    r[0] = cand[0]
                else:
                    notes.append(f'番号が分からない行\t第{no}号 {r[3][0]} {r[1][:40]} 候補{cand}')
    return out, '\n'.join(p[1] for p in pages)


MARK = re.compile(r'^(.*?)[（(＜<]([^）)＞>]+)[）)＞>]$')


HEADS = {'反対議員', '賛成議員', '賛成しなかった議員', '棄権', '拒否', '態度保留'}


def segment(ch, roster):
    """名簿の氏名の並びに分ける。氏名の数が最も少ない分け方がちょうど1通りのときだけ返す。"""
    ways = {0: [[]]}
    for i in range(len(ch)):
        for w in ways.get(i, [])[:50]:
            for nm in roster:
                if len(nm) >= 3 and ch.startswith(nm, i):
                    ways.setdefault(i + len(nm), []).append(w + [nm])
    cand = ways.get(len(ch), [])
    if not cand:
        return None
    k = min(len(c) for c in cand)
    best = {tuple(c) for c in cand if len(c) == k}
    return list(best.pop()) if len(best) == 1 else None


def split_names(s, roster):
    """「、」「・」で分け、名簿の氏名の並びにちょうど分けられる塊だけ分ける。氏名の後ろの（退席）（拒否）などの印は分けて返す。"""
    res, bad = [], []
    mode = None
    s = s.replace('､', '、').rstrip('。')
    for ch in [c for c in re.split(r'[、,，・]', s) if c]:
        if ch in HEADS:                                              # 欄の中の小見出し（「反対議員」の下に「棄権」「拒否」の区分）
            mode = None if ch.endswith('議員') else ch
            continue
        parts = re.split(r'(?<=[）)＞>])', ch)                       # 「長谷川植（拒否）岡村武」のように印の後に次の氏名が続く
        for part in [x for x in parts if x]:
            mark = None
            if 'cid:' in part:                                       # 読み取れない字を含む氏名は入れない
                bad.append(part)
                continue
            m = MARK.match(part)
            if m:
                part, mark = m.group(1), m.group(2)
            mark = mark or mode
            if part in roster and len(part) <= 6:
                res.append((part, mark))
                continue
            seg = segment(part, roster)
            if seg:
                res += [(n, None) for n in seg[:-1]] + [(seg[-1], mark)]
            elif len(part) <= 5:
                res.append((part, mark))
            else:
                bad.append(part)                                     # 分けられない塊は議員として入れない（check に資料のまま書く）
    return res, bad


def main():
    issues = issue_pages()
    parsed, notes = {}, []
    cache = pickle.load(open(sys.argv[1], 'rb')) if len(sys.argv) > 1 else {}   # 読み取り済みのページ（load_pages の結果）を渡すと速い
    for no, files in sorted(issues.items()):
        if no < 15:
            continue
        parsed[no] = parse_pages(no, cache.get(no) or load_pages(files), notes)
    roster = collections.Counter()
    for no, (tabs, _) in parsed.items():
        for sec, nh, rows in tabs:
            for r in rows:
                for ch in re.split(r'[、,，・]|(?<=[）)＞>])', r[2]):
                    ch = MARK.match(ch).group(1) if ch and MARK.match(ch) else (ch or '')
                    if 2 <= len(ch) <= 6 and ch not in HEADS and 'cid' not in ch:
                        roster[ch] += 1
    roster = {n for n in roster if len(n) <= 5}
    # 改行で2人の氏名が続いた塊（「藤本智子和田甲子雄」）：片方が名簿の氏名なら、残り（3〜5字）も氏名として名簿に足す（資料の文字の分け方だけで決める）
    chunks = {c for no, (tabs, _) in parsed.items() for sec, nh, rows in tabs for r in rows
              for c in re.split(r'[、,，・]|(?<=[）)＞>])', r[2]) if c}
    for _ in range(3):
        add = set()
        for c in chunks:
            c = MARK.match(c).group(1) if MARK.match(c) else c
            if c in roster or len(c) < 6:
                continue
            for nm in roster:
                if len(nm) >= 3 and c.startswith(nm) and 3 <= len(c) - len(nm) <= 5:
                    add.add(c[len(nm):])
                if len(nm) >= 3 and c.endswith(nm) and 3 <= len(c) - len(nm) <= 5:
                    add.add(c[:-len(nm)])
        if not add - roster:
            break
        roster |= add
    sessions, report, units = [], notes, []
    hand = load_hand()
    for no, (tabs, text) in sorted(parsed.items()):
        if any(h[0] == no for h in hand):
            continue
        if not tabs:
            report.append(f'議決結果の表が見つからない\t第{no}号')
            continue
        m = SESS.search(text)
        if not m:
            report.append(f'取り込まず：会期名が資料に無い\t第{no}号')
            continue
        era, y, k, kind = m.group(1), nf(m.group(2)), nf(m.group(3)), m.group(4)
        label = f'{era}{y}年第{k}回定例会' if kind == '定例会' else f'{era}{y}年第{k}回臨時会'
        if no in SPLIT:
            extra, nos = SPLIT[no]
            pick = lambda inside: [(sec, nh, [r for r in rows if (r[0] in nos) == inside]) for sec, nh, rows in tabs]
            units += [(no, label, pick(False)), (no, extra, pick(True))]
        else:
            units.append((no, label, tabs))
    for no, label, tabs in units + hand:
        m = re.match(r'(平成|令和)(元|[0-9]+)年', label)
        year = ERA[m.group(1)] + (1 if m.group(2) == '元' else int(m.group(2)))
        names, items = [], []
        for sec, nh, rows in tabs:
            for num, title, raw, *_ in rows:
                if num.startswith('報告'):
                    continue                                # 報告は採決が無い
                it = {'no': num, 'title': title, 'result_orig': short_result(sec), 'result_heading': sec or None, 'check': None, 'counts': {}, 'votes': {}}
                if nh and '継続審査とすることに' in nh:
                    it['check'] = '紙面には「継続審査とすることに賛成しなかった議員」の氏名が載る。議案への賛否ではないため、議員別の欄には入れていない'
                elif nh and raw:
                    lst, bad = split_names(raw, roster)
                    if bad:
                        it['check'] = f'氏名の欄の「{"・".join(bad)}」を名簿の氏名に分けられない（資料のまま。この塊の議員は入れていない）'
                    for nm, mark in lst:
                        if nm not in names:
                            names.append(nm)
                        if mark and mark != '退席':
                            v = {'orig': mark, 'std': '棄権' if mark == '棄権' else None}
                            it['check'] = (it['check'] + '／' if it['check'] else '') + (f'氏名に「（{mark}）」の印（資料の語のまま。統一語は付けない）' if mark != '棄権' else '氏名の欄の小見出し「棄権」の下の議員を棄権とした')
                            it['votes'][nm] = v
                            continue
                        if mark == '退席':
                            v = {'orig': '退席', 'std': '退席'}
                            it['check'] = (it['check'] + '／' if it['check'] else '') + '会議録（電子表決）には退席の記録が無い（tsu-sanpi-check2）。だよりの語のまま'
                        elif '賛成しなかった' in nh:
                            v = {'orig': '賛成しなかった', 'std': '反対'}
                        elif '反対' in nh:
                            v = {'orig': '反対', 'std': '反対'}
                        elif '賛成' in nh:
                            v = {'orig': '賛成', 'std': '賛成'}
                        else:
                            v = {'orig': nh, 'std': None}
                        it['votes'][nm] = v
                if not any(x['no'] == it['no'] and x['title'] == it['title'] and x['result_heading'] == it['result_heading'] and x['votes'] == it['votes'] for x in items):
                    items.append(it)                                  # 同じ表が2つのページに載る号（第19号）は1回だけ
        seat = {n: str(i + 1) for i, n in enumerate(names)}
        for it in items:
            it['votes'] = {seat[n]: v for n, v in it['votes'].items()}
            for v in it['votes'].values():
                if v['std']:
                    it['counts'][v['std']] = it['counts'].get(v['std'], 0) + 1
        files = issues[no]
        sessions.append({
            'label': label + f'（つ市議会だより第{no}号）', 'year': year,
            'source': {'file': f'{no}-*.pdf（{len(files)}ページ）', 'format': 'cell-pdf-table',
                       'sha256': hashlib.sha256(b''.join(open(f, 'rb').read() for f in files)).hexdigest(),
                       'kind': 'つ市議会だよりの議決結果一覧表（議会のサイトのページごとのPDF）', 'fetched_at': '2026-12-03',
                       'page_url': f'https://www.gikai.city.tsu.mie.jp/htm/gd_{no:03d}.htm', 'url': None},
            'chair_seats': [], 'notes': [], 'members': [{'seat': i + 1, 'name': n, 'group': None, 'vacant': False} for i, n in enumerate(names)],
            'items': items})
    sessions.sort(key=lambda s: (s['year'], s['label']))
    data = {'area_code': '242012', 'council': '津市議会', 'schema': 'giketsu-v0-draft',
            'granularity': '全議案の議決結果。議員別は、賛成多数の議案で賛成しなかった（反対した）議員の氏名だけ（他の議員は空）',
            'roster_verified': False,
            'legend_note': 'つ市議会だよりの議決結果一覧表。全会一致の表の見出しは「全会一致（出席全議員が賛成）」。賛成多数の表に、第15〜44号は「反対議員」、'
                           '第45〜83号は「賛成しなかった議員」の氏名が載る（運営者裁定 2026-12-02：「賛成しなかった」は資料の語を orig に残し区分は反対）。'
                           '否決・不採択の表は「賛成議員」。氏名の載らない議員は、出席して賛成した議員と、議場を離れていた議員などの両方を含むため、空のままにした（賛成で埋めない）。'
                           '議員（members）は、その会期の表に氏名が載った議員だけで、議会の全議員ではない。'
                           '第18・74〜77・81号は文字として読み取れないため、紙面を見て書き写した（2026-12-17。印刷された件数と一致）。',
            'sessions': sessions}
    open(OUT, 'w', encoding='utf-8').write(json.dumps(data, ensure_ascii=False, indent=1) + '\n')
    rep = [f'{s["label"]}\t{len(s["items"])}件\t氏名{len(s["members"])}\tcheck{sum(1 for it in s["items"] if it["check"])}' for s in sessions] + [''] + report
    open(os.path.join(BASE, 'report.txt'), 'w', encoding='utf-8').write('\n'.join(rep) + '\n')
    print('\n'.join(rep))
    print('会期', len(sessions), '議案', sum(len(s['items']) for s in sessions))


if __name__ == '__main__':
    main()
