"""一宮市議会：議会だより138（Web版）の「賛否が分かれた議案」PDFの manifest に、会期名を付ける。

会期名は PDF の中に無い。PDF の「市長提出63 ＝ 件名」（または1ページ目の結果の表の行）の番号と件名を、
市の「議案・議決結果一覧（会期名）」のページ（fetch_link_list.py が pages/ に写したもの）の行と突き合わせ、
すべての市長提出の番号が同じ1つの会期のページにあり、件名もほぼ一致した（類似度0.9以上が1件以上）ときだけ会期名を付ける。
突き合わせられない PDF（市長提出の議案が無い号など）は、号の発行年月だけを書き、会期名は付けない（推定しない・D-25）。

使い方（リポジトリ直下）:
  set "PYTHONUTF8=1" && python -I scripts\\giketsu\\manifest_ichinomiya.py
出力: _ai-out/giketsu-batch/aichi/232033/manifest_s.tsv
"""
import difflib
import glob
import html
import os
import re
import unicodedata

import pdfplumber

BASE = os.path.join('_ai-out', 'giketsu-batch', 'aichi', '232033')
ERA = [(2019, '令和'), (1989, '平成')]


def norm(x):
    return re.sub(r'[\s　]', '', unicodedata.normalize('NFKC', x)).replace('市長提出議案', '市長提出')


def wareki(y):
    for start, name in ERA:
        if y >= start:
            n = y - start + 1
            return f'{name}{"元" if n == 1 else n}年'


def pdf_keys(path):
    """PDF の番号と件名の対（「X ＝ 件名」の行、または「市長提出3 件名 ● ● 可決」の行）。"""
    with pdfplumber.open(path) as p:
        txt = '\n'.join(pg.extract_text() or '' for pg in p.pages)
    keys = {}
    for a, b in re.findall(r'^(?:※\s*)?(\S+?(?:（[^）\n]*[）)])?)\s*[＝=]\s*(.+)$', txt, re.M):
        keys[norm(a)] = norm(b)
    for a, b in re.findall(r'^(市長提出\s*[0-9０-９]+)\s+(.+?)(?:\s+●)*\s+(?:可決|否決|同意|認定|承認|採択|不採択)$', txt, re.M):
        keys.setdefault(norm(a), norm(b))
    return keys


def main():
    sess = {}
    for f in glob.glob(os.path.join(BASE, 'pages', '*.html')):
        s = open(f, encoding='utf-8', errors='ignore').read()
        m = re.search(r'<title>議案・議決結果一覧（(.*?)）', s)
        if not m:
            continue
        rows = {}
        for tr in re.findall(r'<tr.*?</tr>', s, re.S):
            c = [norm(html.unescape(re.sub(r'<[^>]+>', '', x))) for x in re.findall(r'<t[hd][^>]*>(.*?)</t[hd]>', tr, re.S)]
            if len(c) >= 2:
                rows[c[0]] = c[1]
        sess[m.group(1)] = rows
    out = []
    for l in open(os.path.join(BASE, 'manifest.tsv'), encoding='utf-8'):
        lab, pu, url, fn, sha, size = l.rstrip('\n').split('\t')
        iss = re.findall(r'（(\d{4})年(\d+)月号）', lab)[-1]
        keys = {k: t for k, t in pdf_keys(os.path.join(BASE, 'pdf', fn)).items() if k.startswith('市長提出')}
        cands = [sn for sn, rows in sess.items() if keys and all(k in rows for k in keys)]
        score = {sn: [difflib.SequenceMatcher(None, t, sess[sn][k]).ratio() for k, t in keys.items()] for sn in cands}
        ranked = sorted(cands, key=lambda sn: -sum(score[sn]))
        # 予算の件名は年の数字だけが違う（令和4年度…予算）ので、件名の一致度の合計が最も高く、2番目より明らかに高い会期だけを採る
        good = ranked[:1] if ranked and max(score[ranked[0]]) >= 0.95 and (len(ranked) == 1 or sum(score[ranked[0]]) - sum(score[ranked[1]]) >= 0.02 * len(keys)) else []
        issue = f'議会だより138 {iss[0]}年{iss[1]}月号 速報版'
        if len(good) == 1:
            label = f'{good[0]}（{issue}）'
        else:
            label = f'{wareki(int(iss[0]))}（{issue}。会期名は資料に無く、議案の番号で会期を特定できなかった）'
        print(fn, '->', label, '' if len(good) == 1 else f'候補 {good or cands}')
        out.append('\t'.join([label, pu, url, fn, sha, size]))
    open(os.path.join(BASE, 'manifest_s.tsv'), 'w', encoding='utf-8').write('\n'.join(out) + '\n')


main()
