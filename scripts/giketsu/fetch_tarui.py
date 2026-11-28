"""垂井町「たるい議会だより」全号PDFを取得する（人のPCで実行）。
議会だより一覧 list56 と年別ページ→各号ページ→PDF の順に辿る。保存先 _ai-out/giketsu-batch/crawl6/213616/。取得済みはスキップ。結果は同フォルダの fetch.log。
使い方: python scripts\\giketsu\\fetch_tarui.py"""
import os, re, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import fetch_crawl2 as C
ROOT = os.path.join(os.path.dirname(os.path.dirname(HERE)), '_ai-out', 'giketsu-batch', 'crawl6', '213616')
os.makedirs(ROOT, exist_ok=True)
LOG = open(os.path.join(ROOT, 'fetch.log'), 'a', encoding='utf-8')
def log(s): LOG.write(s + '\n'); LOG.flush(); print(s, flush=True)
B = 'https://www.town.tarui.lg.jp'
seeds = [B + '/site/gikai/list56.html', B + '/site/gikai/16045.html', B + '/site/gikai/12555.html', B + '/site/gikai/8846.html', B + '/site/gikai/6315.html', B + '/site/gikai/4285.html']
seen = set(seeds); q = list(seeds); issue_pages = {}; n = 0
while q:
    u = q.pop(0)
    try: b = C.get(u); time.sleep(0.4)
    except Exception as e: log(f'NG {u} {e}'); continue
    for l, t in C.links(u, b):
        if '/site/gikai/' in l and l.endswith('.html') and l not in seen and re.search(r'議会だより|バックナンバー|list56|list\d+', t + l):
            seen.add(l); q.append(l)
        if '/uploaded/attachment/' in l and l.lower().endswith('.pdf'):
            issue_pages.setdefault(l, (u, t))
    if len(seen) > 400: break
for l, (u, t) in issue_pages.items():
    f = os.path.join(ROOT, re.sub(r'[\\/:*?"<>|\s]', '', t)[:40] + '_' + os.path.basename(l))
    if os.path.exists(f): continue
    try: open(f, 'wb').write(C.get(l)); n += 1; log(f'OK {l} {t}'); time.sleep(0.4)
    except Exception as e: log(f'NG {l} {e}')
print('tarui pdfs', n, 'of', len(issue_pages))
