"""過去号の一括取得（人のPCで実行・1回で全件）。結果は _ai-out/giketsu-batch/crawl5/<area_code>/、ログ crawl5.log。取得済みはスキップ。
(1) 大垣: 年別ページ20件から議会だよりPDFを全号取得。(2) 多治見・中津川・山県・富加・海津・羽島・恵那・関・各務原: fetch_crawl2 の巡回を上限を広げて実行。
使い方: python scripts\\giketsu\\fetch_backfill.py"""
import os,re,sys,time,html,urllib.request,urllib.parse
HERE=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,HERE)
import fetch_crawl2 as C
ROOT=os.path.join(os.path.dirname(os.path.dirname(HERE)),'_ai-out','giketsu-batch','crawl5')
os.makedirs(ROOT,exist_ok=True)
C.ROOT=ROOT
C.LOG=open(os.path.join(ROOT,'crawl5.log'),'a',encoding='utf-8')
def log(s): C.LOG.write(s+'\n');C.LOG.flush()
# (1) 大垣
YEAR_IDS='0000069282 0000067002 0000064543 0000060718 0000058809 0000057323 0000057326 0000057320 0000057332 0000057329 0000057337 0000057356 0000057357 0000057335 0000057361 0000057362 0000057363 0000010742 0000010744'.split()
d0=os.path.join(ROOT,'212024');os.makedirs(d0,exist_ok=True);n=0
for yid in YEAR_IDS:
    u=f'https://www.city.ogaki.lg.jp/gikai/{yid}.html'
    try: b=C.get(u);time.sleep(0.4)
    except Exception as e: log(f'NG {u} {e}');continue
    for l,t in C.links(u,b):
        if l.lower().split('?')[0].endswith('.pdf') and 'ogaki' in l:
            nm=re.sub(r'[\\/:*?"<>|\s]','',t)[:30] or 'x'
            f=os.path.join(d0,f'{yid}_{os.path.basename(urllib.parse.urlparse(l).path)}')
            if os.path.exists(f): continue
            try: open(f,'wb').write(C.get(l));n+=1;log(f'OK {l} {t}');time.sleep(0.4)
            except Exception as e: log(f'NG {l} {e}')
print('ogaki pdfs',n,flush=True)
# (2) 他市町の深掘り
C.SITES.update({
'212041':['https://www.city.tajimi.lg.jp/gikai/'],'212067':['https://www.city.nakatsugawa.lg.jp/gikai/'],
'212156':['https://www.city.yamagata.gifu.jp/'],'215023':['https://www.town.tomika.gifu.jp/'],
'212211':['https://www.city.kaizu.lg.jp/'],'212091':['https://www.city.hashima.lg.jp/'],
'212105':['https://www.city.ena.lg.jp/'],'212059':['https://www.city.seki.lg.jp/'],'212130':['https://www.city.kakamigahara.lg.jp/shisei/shigikai/']})
for c in ['212041','212067','212156','215023','212211','212091','212105','212059','212130']:
    try: C.crawl(c,C.SITES[c])
    except Exception as e: print('ERR',c,e,flush=True)
