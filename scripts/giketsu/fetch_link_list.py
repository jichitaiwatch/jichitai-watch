"""議会の「議決結果の一覧ページ」から PDF のリンクを全部取得する（汎用・愛知／三重の取り込み用）。

使い方（リポジトリ直下）:
  set "PYTHONUTF8=1" && python -I scripts\\giketsu\\fetch_link_list.py <area_code> <出力先キー(例 mie)> <一覧ページURL> [<一覧ページURL> ...] [--follow 正規表現 [--depth N]] [--pdf 正規表現]

--pdf：PDFのリンクの文字がこの正規表現に合うものだけ取る（賛否の資料だけ取りたいとき）。
--follow：一覧ページから、リンク先のURLが正規表現に合うページ（年のページ・会期のページ）をたどり（URL とリンクの文字をつないだ文字列に当てる）、そこにある PDF も集める
（既定の深さ1。年のページ→会期のページ→PDF なら --depth 2）。PDF の名前（label）は
「たどってきたリンクの文字 ＋ PDF のリンクの文字」にする。同じホストのページだけをたどる。

出力: _ai-out/giketsu-batch/<キー>/<area_code>/pages/*.html（たどったページの写し）
      _ai-out/giketsu-batch/<キー>/<area_code>/pdf/<ファイル名>（PDF）
      _ai-out/giketsu-batch/<キー>/<area_code>/manifest.tsv（label / page_url / url / file / sha256 / size）
取得済みのファイルは取り直さない。失敗は manifest に載せず、標準出力に NG と出す。
（_ai-out は .gitignore 済み。第三者サイトの写しはリポジトリに入れない）
"""
import hashlib
import html
import os
import re
import sys
import time
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
UA = {'User-Agent': 'Mozilla/5.0 (jichitai-watch research)'}   # 調査用と名乗る。ブラウザに装わない（自動の取得を拒むサイトは回避しない）


import http.cookiejar
_OPENER = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))   # 最初にクッキーを求めて転送を繰り返すサイト（犬山・東海）用


def iri_to_uri(url):
    """非ASCIIを含むパス（大治町の secure/*.pdf 等）を urllib が開ける形式にする。"""
    p = urllib.parse.urlsplit(url)
    return urllib.parse.urlunsplit(
        (
            p.scheme,
            p.netloc,
            urllib.parse.quote(p.path, safe='/:%@'),
            urllib.parse.quote(p.query, safe='=&%:+/,'),
            p.fragment,
        )
    )


def get(url):
    return _OPENER.open(urllib.request.Request(iri_to_uri(url), headers=UA), timeout=120).read()


def decode_page(b):
    """ページの文字コード：meta の charset（Shift_JIS の田原市など）を見る。無ければ UTF-8。"""
    m = re.search(rb'charset=["\']?([A-Za-z0-9_-]+)', b[:4000])
    enc = m.group(1).decode('ascii').lower() if m else 'utf-8'
    if enc in ('shift_jis', 'shift-jis', 'sjis', 'x-sjis', 'windows-31j'):
        enc = 'cp932'
    try:
        return b.decode(enc, 'ignore')
    except LookupError:
        return b.decode('utf-8', 'ignore')


def clean_label(t):
    t = html.unescape(re.sub(r'<[^>]+>', '', t))
    t = re.sub('[​‌‍﻿]', '', t)
    t = re.sub(r'\s*\[[^\]]*(PDF|KB|MB)[^\]]*\]\s*', '', t)
    t = re.sub(r'\s*[（(][^）)]*(PDF|KB|MB)[^）)]*[）)]\s*', '', t)
    return re.sub(r'\s+', ' ', t).strip()


def links(page_html):
    for m in re.finditer(r'<a[^>]+href="([^"#]+)[^"]*"[^>]*>(.*?)</a>', page_html, re.S | re.I):   # 大文字の <A href>（津市）も読む
        yield m.group(1), clean_label(m.group(2))


def main():
    args = sys.argv[1:]
    follow, depth = None, 1
    if '--follow' in args:
        i = args.index('--follow')
        follow = re.compile(args[i + 1])
        del args[i:i + 2]
    if '--depth' in args:
        i = args.index('--depth')
        depth = int(args[i + 1])
        del args[i:i + 2]
    pdf_filter = None
    if '--pdf' in args:
        i = args.index('--pdf')
        pdf_filter = re.compile(args[i + 1])
        del args[i:i + 2]
    area, key, pages = args[0], args[1], args[2:]
    base = os.path.join(ROOT, '_ai-out', 'giketsu-batch', key, area)
    os.makedirs(os.path.join(base, 'pages'), exist_ok=True)
    os.makedirs(os.path.join(base, 'pdf'), exist_ok=True)
    rows, seen_pdf, seen_page = [], set(), set()
    used_fn = {}
    # 前の回の取得記録の「保存名→URL」を引き継ぐ（同じ名前の別のPDFを、取得済みとみなして使い回さない）
    prev = os.path.join(base, 'manifest.tsv')
    if os.path.exists(prev):
        for line in open(prev, encoding='utf-8'):
            r = line.rstrip('\n').split('\t')
            if len(r) > 3:
                used_fn.setdefault(r[3], r[2])
    queue = [(pu, '', 0) for pu in pages]
    host0 = urllib.parse.urlparse(pages[0]).netloc
    n_pages = 0
    while queue:
        pu, plabel, d = queue.pop(0)
        if pu in seen_page:
            continue
        seen_page.add(pu)
        try:
            b = get(pu)
        except Exception as e:
            print('NG page', e, pu, flush=True)
            continue
        n_pages += 1
        open(os.path.join(base, 'pages', f'{n_pages:03d}_' + (os.path.basename(urllib.parse.urlparse(pu).path) or 'index.html')), 'wb').write(b)
        s = decode_page(b)
        for h, t in links(s):
            url = urllib.parse.urljoin(pu, h)
            if urllib.parse.urlparse(url).scheme not in ('http', 'https'):
                continue                          # file:// など（田原市のページに市の内部の場所を指すリンクがある）は開かない
            if h.lower().endswith('.pdf') or '/attachment/' in h:
                if url in seen_pdf:
                    continue
                if pdf_filter and not (pdf_filter.search(t) or pdf_filter.search(urllib.parse.unquote(url))):
                    continue                      # 議員別賛否の資料でないPDFは取らない（--pdf で指定）
                seen_pdf.add(url)
                fn = os.path.basename(urllib.parse.urlparse(url).path)
                parts = urllib.parse.urlparse(url).path.rstrip('/').split('/')[:-1]
                while used_fn.get(fn, url) != url:                    # 別のURLに同じ名前のPDFがある（尾鷲市・鈴鹿市）。上の階層の名前を順に足す
                    fn = (parts.pop() if parts else 'x') + '_' + fn
                used_fn[fn] = url
                path = os.path.join(base, 'pdf', fn)
                if not (os.path.exists(path) and os.path.getsize(path) > 0):
                    try:
                        data = get(url)
                        open(path, 'wb').write(data)
                        time.sleep(0.4)
                    except Exception as e:
                        print('NG', e, url, flush=True)
                        continue
                data = open(path, 'rb').read()
                label = (plabel + ' ' + t).strip() if plabel else t
                rows.append((label, pu, url, fn, hashlib.sha256(data).hexdigest(), len(data)))
            elif follow and d < depth and follow.search(url + ' ' + t) and urllib.parse.urlparse(url).netloc == host0 and url not in seen_page:
                queue.append((url, (plabel + ' ' + t).strip() if plabel and d > 0 else t, d + 1))
        time.sleep(0.3)
    with open(os.path.join(base, 'manifest.tsv'), 'w', encoding='utf-8') as f:
        for r in rows:
            f.write('\t'.join(str(x) for x in r) + '\n')
    print('完了。ページ', n_pages, '・PDF', len(rows), '件 ->', os.path.join(base, 'manifest.tsv'))


main()
