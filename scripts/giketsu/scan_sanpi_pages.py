"""保存した PDF（議会だより・議決結果など）を1ページずつ見て、議員別の賛否の表がありそうなページを探す（確認作業用）。

使い方（リポジトリ直下）:
  python -X utf8 -I scripts/giketsu/scan_sanpi_pages.py <PDFのフォルダ> [--png <画像の出力先>]

ページごとに次を数えて、表がありそうなページ（候補）・画像だけのページを出す。
  記号：○〇●×◯ の数／cid：文字の対応表を持たないフォントの字（(cid:N)）の数／賛否の語：「賛否」「賛成」「反対」
  候補＝記号が12個以上、または cid が12個以上で賛否の語がある、のどちらか。
  画像だけ＝文字が30字未満で画像があるページ（目で見て確かめる対象）。
--png を付けると、候補と画像だけのページを PNG にして保存する（目視の確認用）。
"""
import glob
import os
import re
import sys

import pdfplumber

SYM = '○〇●×◯'


def scan(path):
    out = []
    with pdfplumber.open(path) as pdf:
        for i, p in enumerate(pdf.pages):
            t = p.extract_text() or ''
            tt = re.sub(r'\s+', '', t)
            sym = sum(tt.count(c) for c in SYM)
            cid = len(re.findall(r'\(cid:\d+\)', t))
            word = any(w in tt for w in ('賛否', '賛成', '反対'))
            img = len(p.images)
            kind = ''
            if sym >= 12 or (cid >= 12 and word):
                kind = '候補'
            elif len(tt) < 30 and img:
                kind = '画像だけ'
            out.append((i, kind, sym, cid, word, img, len(tt)))
    return out


def main():
    args = sys.argv[1:]
    png = None
    if '--png' in args:
        k = args.index('--png')
        png = args[k + 1]
        del args[k:k + 2]
        os.makedirs(png, exist_ok=True)
    d = args[0]
    for f in sorted(glob.glob(os.path.join(d, '*.pdf'))):
        fn = os.path.basename(f)
        try:
            rows = scan(f)
        except Exception as e:                      # 壊れた PDF は名前と理由だけ出す
            print(f'{fn}\tERR\t{e}')
            continue
        hits = [r for r in rows if r[1]]
        word_pages = [r[0] + 1 for r in rows if r[4]]
        print(f'{fn}\tpages={len(rows)}\t候補={[r[0] + 1 for r in hits if r[1] == "候補"]}\t画像だけ={[r[0] + 1 for r in hits if r[1] == "画像だけ"]}\t賛否の語={word_pages}')
        if png and hits:
            with pdfplumber.open(f) as pdf:
                for r in hits:
                    pdf.pages[r[0]].to_image(resolution=80).save(os.path.join(png, f'{fn[:-4]}_p{r[0] + 1}.png'))


if __name__ == '__main__':
    main()
