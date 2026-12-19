"""鈴鹿市（242071）の取り直し（2026-12-13）。

以前の取得は、同じ保存名（1.pdf など）の PDF を取り直さずに再利用したため、別の会期の中身が入った会期があった。
取得記録（manifest.tsv）の URL を全部、重ならない保存名（<ページの番号>_<ファイル名>）で取り直し、記録を書き直す。
追加する会期の PDF は ADD に書く。古い記録は manifest.tsv.bak に残す。
使い方（リポジトリ直下）: python -X utf8 -I scripts\\giketsu\\suzuka_refetch.py
"""
import hashlib
import html
import os
import re
import shutil
import time
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE = os.path.join(ROOT, '_ai-out', 'giketsu-batch', 'mie', '242071')
UA = {'User-Agent': 'Mozilla/5.0 (jichitai-watch research)'}
ADD_PAGES = ['https://www.city.suzuka.lg.jp/gikai/1011649/1016223/1017749/index.html']


def get(u):
    b = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120).read()
    time.sleep(0.4)
    return b


def links(u):
    s = get(u).decode('utf-8', 'ignore')
    for m in re.finditer(r'<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>', s, re.S):
        yield urllib.parse.urljoin(u, m.group(1)), re.sub(r'\s+', ' ', html.unescape(re.sub('<[^>]+>', '', m.group(2)))).strip()


def fname(u):
    p = urllib.parse.urlparse(u).path.split('/')
    return p[-3] + p[-2] + '_' + p[-1]


def main():
    man = os.path.join(BASE, 'manifest.tsv')
    if not os.path.exists(man + '.bak'):
        shutil.copy(man, man + '.bak')
    rows = [l.rstrip('\n').split('\t') for l in open(man, encoding='utf-8')]
    for page in ADD_PAGES:
        for sub, t in list(links(page)):
            if '概要' in t and sub.startswith(page.rsplit('/', 1)[0]):
                for pdf, t2 in links(sub):
                    if pdf.lower().endswith('.pdf') and '議決一覧' in t2 and not any(r[2] == pdf for r in rows):
                        rows.append([f'議案等一覧 令和8年 議案等一覧 {t.replace("の概要", "")} {t} 議決一覧', sub, pdf, '', '', ''])
                        print('追加', t, pdf)
    changed = 0
    for r in rows:
        data = get(r[2])
        fn, sha = fname(r[2]), hashlib.sha256(data).hexdigest()
        open(os.path.join(BASE, 'pdf', fn), 'wb').write(data)
        if r[4] and r[4] != sha:
            changed += 1
            print('中身が違っていた', r[0][-40:], r[3])
        r[3], r[4], r[5] = fn, sha, str(len(data))
    open(man, 'w', encoding='utf-8', newline='\n').write(''.join('\t'.join(r) + '\n' for r in rows))
    shas = [r[4] for r in rows]
    print('件数', len(rows), '中身が違っていた', changed, '同じ中身の組', len(shas) - len(set(shas)))


main()
