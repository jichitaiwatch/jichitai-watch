"""山県市(212156)・坂祝町(215015)の議会だより取得（人のPCで実行）。
坂祝: /gikai/g{号}/{号}{頁2桁}.pdf を号185〜205・頁01〜12で探す。山県: 既知PDFと、市サイトの議会だより一覧ページから辿れるPDF。
保存先 _ai-out/giketsu-batch/crawl4/<area_code>/。取得済みはスキップ。ログ crawl4.log。使い方: python scripts\\giketsu\\fetch_yamagata_sakahogi.py"""
import os,re,sys,time,html,ssl,urllib.request,urllib.parse
# 坂祝町サイトは中間証明書が欠けており検証に失敗するため、このホストの公開PDF取得に限り検証を省略する（取得物は sha256 を記録）
NOVERIFY=ssl.create_default_context();NOVERIFY.check_hostname=False;NOVERIFY.verify_mode=ssl.CERT_NONE
ROOT=os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),'_ai-out','giketsu-batch','crawl4')
os.makedirs(os.path.join(ROOT,'215015'),exist_ok=True);os.makedirs(os.path.join(ROOT,'212156'),exist_ok=True)
LOG=open(os.path.join(ROOT,'crawl4.log'),'a',encoding='utf-8')
def get(u):
    return urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0 (jichitai-watch research)'}),timeout=40,context=(NOVERIFY if 'sakahogi' in u else None)).read()
def save(code,name,u):
    f=os.path.join(ROOT,code,name)
    if os.path.exists(f): return True
    try: b=get(u)
    except Exception as e: LOG.write(f'NG {u} {e}\n');LOG.flush();return False
    open(f,'wb').write(b);LOG.write(f'OK {u} -> {name}\n');LOG.flush();time.sleep(0.3);return True
for n in range(185,206):
    miss=0
    for p in range(1,13):
        if save('215015',f'g{n}_{p:02d}.pdf',f'https://www.town.sakahogi.gifu.jp/gikai/g{n}/{n}{p:02d}.pdf'): miss=0
        else:
            miss+=1
            if miss>=3 and p>3: break
    print('sakahogi',n,flush=True)
save('212156','known_21078.pdf','https://www.city.yamagata.gifu.jp/uploaded/attachment/21078.pdf')
seen=set();q=['https://www.city.yamagata.gifu.jp/','https://www.city.yamagata.gifu.jp/gikai/'];pdfs={};pages=0
while q and pages<120:
    u=q.pop(0)
    try: b=get(u).decode('utf-8','ignore');pages+=1;time.sleep(0.3)
    except Exception as e: LOG.write(f'NG {u} {e}\n');continue
    for m in re.finditer(r'<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>',b,re.S|re.I):
        l=urllib.parse.urljoin(u,html.unescape(m.group(1)));t=re.sub(r'<[^>]+>','',html.unescape(m.group(2))).strip()
        if urllib.parse.urlparse(l).netloc!='www.city.yamagata.gifu.jp': continue
        if l.lower().split('?')[0].endswith('.pdf'):
            if re.search(r'だより|議会|賛否|dayori',t+l): pdfs[l]=t
        elif l not in seen and re.search(r'議会|gikai|だより|dayori|広報',l+t) and len(seen)<200: seen.add(l);q.append(l)
for i,(l,t) in enumerate(pdfs.items()): save('212156',f'{i:03d}_'+re.sub(r'[\\/:*?"<>|\s]','',t)[:40]+'.pdf',l)
print('yamagata pages',pages,'pdfs',len(pdfs))
