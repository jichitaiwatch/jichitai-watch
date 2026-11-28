"""議会だより・議決結果PDFを自治体サイトから幅優先で集める（人のPCで実行）。
各議会のトップページから、リンク文言・URLに「議会」を含むページを深さ3まで辿り（1サイト最大150ページ）、
文言/URLに 議会だより・dayori・賛否・議決結果・採決結果・議員別 を含む PDF を最大80本まで保存する。
保存先 _ai-out/giketsu-batch/crawl/<area_code>/。取得済みはスキップ。結果一覧は crawl.log。"""
import os,re,sys,time,html,urllib.request,urllib.parse
ROOT=os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),'_ai-out','giketsu-batch','crawl')
SITES={'213021':'https://www.town.ginan.lg.jp/','215058':'https://www.town.yaotsu.lg.jp/','215023':'https://www.town.tomika.gifu.jp/','212041':'https://www.city.tajimi.lg.jp/','212211':'https://www.city.kaizu.lg.jp/','212156':'https://www.city.yamagata.gifu.jp/','212181':'https://www.city.motosu.lg.jp/','214213':'https://www.town.kitagata.gifu.jp/','215210':'https://www.town.mitake.lg.jp/','215015':'https://www.town.sakahogi.gifu.jp/','215031':'https://kawabe-gifu.jp/','212067':'https://www.city.nakatsugawa.lg.jp/','212032':'https://www.city.takayama.lg.jp/','212059':'https://www.city.seki.lg.jp/','212105':'https://www.city.ena.lg.jp/'}
PDFKEY=re.compile(r'議会だより|dayori|賛否|議決結果|採決結果|議員別|審議結果|giketsu|kekka',re.I)
PAGEKEY=re.compile(r'議会|gikai|shigikai',re.I)
LOG=[]
def get(u):
    r=urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0 (jichitai-watch research)'})
    return urllib.request.urlopen(r,timeout=40).read()
def links(base,b):
    s=b.decode('utf-8','ignore')
    for m in re.finditer(r'<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>',s,re.S|re.I):
        t=re.sub(r'<[^>]+>','',html.unescape(m.group(2))).strip()
        yield urllib.parse.urljoin(base,html.unescape(m.group(1))),t
def crawl(code,top):
    host=urllib.parse.urlparse(top).netloc;seen={top};q=[(top,0)];pdfs={};pages=0
    while q and pages<150 and len(pdfs)<80:
        u,d=q.pop(0)
        try: b=get(u);pages+=1;time.sleep(0.4)
        except Exception as e: LOG.append(f'NG {code} {u} {e}');continue
        for l,t in links(u,b):
            if urllib.parse.urlparse(l).netloc!=host: continue
            if l.lower().split('?')[0].endswith('.pdf'):
                if (PDFKEY.search(l) or PDFKEY.search(t)) and l not in pdfs: pdfs[l]=t
            elif d<3 and l not in seen and (PAGEKEY.search(l) or PAGEKEY.search(t)) and not re.search(r'\.(jpg|png|zip|docx?|xlsx?)$',l,re.I):
                seen.add(l);q.append((l,d+1))
    os.makedirs(os.path.join(ROOT,code),exist_ok=True)
    for i,(l,t) in enumerate(pdfs.items()):
        f=os.path.join(ROOT,code,f'{i:03d}_'+re.sub(r'[\\/:*?"<>|\s]','',t)[:40]+'.pdf')
        if any(x.startswith(f'{i:03d}_') for x in os.listdir(os.path.join(ROOT,code))): continue
        try: open(f,'wb').write(get(l));LOG.append(f'OK {code} {l} {t}');time.sleep(0.4)
        except Exception as e: LOG.append(f'NG {code} {l} {e}')
    print(code,top,'pages',pages,'pdfs',len(pdfs),flush=True)
for c,t in SITES.items():
    try: crawl(c,t)
    except Exception as e: print('ERR',c,e,flush=True)
os.makedirs(ROOT,exist_ok=True);open(os.path.join(ROOT,'crawl.log'),'w',encoding='utf-8').write('\n'.join(LOG))
print('完了')
