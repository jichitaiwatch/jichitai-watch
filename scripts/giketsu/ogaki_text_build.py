"""大垣市議会だより 文字情報つきPDF（第54〜64号）→ sessions。使い方: python3 -I ogaki_text_build.py <pdfディレクトリ> <出力json>
氏名は縦書き見出しの文字から読み、複数号で一致する氏名を名簿として会派名の混入を取り除く。名簿に決まらない氏名は stderr に出す。"""
import sys, os, json, collections
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'adapters'))
import ogaki_text as t
D = sys.argv[1]
F = [(64, '0000057356_gikaidayori2015.8.15.pdf'), (63, '0000057356_2015.5.15.pdf'), (62, '0000057356_2015.2.15.pdf'),
     (61, '0000057357_2014.11.15gikaidayori.pdf'), (60, '0000057357_60.pdf'), (59, '0000057357_59.pdf'), (58, '0000057357_58.pdf'),
     (57, '0000057335_57.pdf'), (56, '0000057335_56.pdf'), (55, '0000057335_55.pdf'), (54, '0000057335_54.pdf')]
# 画像で読んだ補正: (号, 行の議案番号, 結果) → 議案名
TITLE = {(62, '議第91号', '否決'): '議第91号 大垣市職員の給与に関する条例等の一部改正についてに対する修正案'}
P = {}
for n, f in F:
    pg, st = t.parse(os.path.join(D, f))
    if pg is None: print('SKIP', n, st, file=sys.stderr); continue
    P[n] = (f, pg, st)
cnt = collections.Counter(nm for _, pg, _ in P.values() for nm in pg['names'])
cons = {k for k, c in cnt.items() if c >= 2}
def fix(nm):
    if nm in cons: return nm
    for k in range(1, 4):
        if nm[k:] in cons: return nm[k:]      # 会派名の混入（先頭）
    return nm
out = []
for n in sorted(P, reverse=True):
    f, pg, st = P[n]
    pg['names'] = [fix(x) for x in pg['names']]
    bad = [x for x in pg['names'] if x not in cons]
    if bad: print('NAME?', n, bad, file=sys.stderr)
    if len(set(pg['names'])) != len(pg['names']): print('DUP', n, file=sys.stderr)
    pg['items'] = [(no, TITLE.get((n, no, res), title), res, cells) for no, title, res, cells in pg['items']]
    s = t.session(os.path.join(D, f), n, f'議会だより第{n}号', pg)
    out.append(s)
    print(f'議会だより第{n}号', len(pg['names']), '議長列', [pg['names'][j] for j in pg['chair']], st[:60])
    for i in s['items']: print(' ', i['no'], i['title'][:22], i['result_orig'], i['counts'], i['check'])
json.dump(out, open(sys.argv[2], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
