"""議会サイトを幅優先で辿り、会期ページ（HTML）と議会だより・賛否・議決結果のPDFを集める（人のPCで実行）。
fetch_crawl.py の改良版: HTMLの会期ページも保存し、シードに既知のページを使い、PDFは「だより」ページ上のものも拾う。
保存先 _ai-out/giketsu-batch/crawl2/<area_code>/。取得済みはスキップ。結果は crawl2.log。
使い方: python scripts\\giketsu\\fetch_crawl2.py [area_code ...]（省略時は全件）"""
import os,re,sys,time,html,urllib.request,urllib.parse
ROOT=os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),'_ai-out','giketsu-batch','crawl2')
SITES={
'212121':['https://www.city.toki.lg.jp/shisei/gikai/1004938/1004939/1011060/1011528.html','https://www.city.toki.lg.jp/shisei/gikai/'],
'212130':['https://www.city.kakamigahara.lg.jp/shisei/shigikai/1005834/1028503/1028505.html','https://www.city.kakamigahara.lg.jp/shisei/shigikai/'],
'212148':['https://gikai-kani.lg.jp/archives/result/result-803-2-5-2-3-2-3-2-2-3','https://gikai-kani.lg.jp/'],
'212172':['https://www.city.hida.gifu.jp/soshiki/25/86746.html','https://www.city.hida.gifu.jp/soshiki/25/'],
'212156':['https://www.city.yamagata.gifu.jp/'],
'215210':['https://www.town.mitake.lg.jp/'],
'215015':['https://www.town.sakahogi.gifu.jp/gikai/','https://www.town.sakahogi.gifu.jp/'],
'213616':['https://www.town.tarui.lg.jp/'],
'212024':['https://www.city.ogaki.lg.jp/gikai/'],
'213021':['https://www.town.ginan.lg.jp/'],
'212211':['https://www.city.kaizu.lg.jp/'],
'210005':['https://www.pref.gifu.lg.jp/site/gikai/517222.html','https://www.pref.gifu.lg.jp/site/gikai/'],
}
PDFKEY=re.compile(r'議会だより|議会報|だより|dayori|賛否|議決結果|採決結果|議員別|審議結果|giketsu|kekka|定例会|臨時会|gikai',re.I)
PAGEKEY=re.compile(r'議会|gikai|shigikai|定例会|臨時会|会期|審議結果|議決|採決|賛否|だより|dayori|過去|バックナンバー|一覧|result|archives',re.I)
SAVEKEY=re.compile(r'定例会|臨時会|審議結果|議決|採決|賛否|だより|dayori|result|archives',re.I)
LOG=open(os.path.join(ROOT,'crawl2.log'),'a',encoding='utf-8') if os.path.isdir(ROOT) else None
def get(u):
    r=urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0 (jichitai-watch research)'})
    return urllib.request.urlopen(r,timeout=40).read()
def links(base,b):
    s=b.decode('utf-8','ignore')
    for m in re.finditer(r'<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>',s,re.S|re.I):
        t=re.sub(r'<[^>]+>','',html.unescape(m.group(2))).strip()
        yield urllib.parse.urljoin(base,html.unescape(m.group(1))),t
def log(s):
    global LOG
    if LOG is None: os.makedirs(ROOT,exist_ok=True);LOG=open(os.path.join(ROOT,'crawl2.log'),'a',encoding='utf-8')
    LOG.write(s+'\n');LOG.flush()
def crawl(code,seeds):
    host=urllib.parse.urlparse(seeds[0]).netloc;d0=os.path.join(ROOT,code);os.makedirs(d0,exist_ok=True)
    seen=set(seeds);q=[(u,0) for u in seeds];pdfs={};pages=0;saved=0
    while q and pages<450 and len(pdfs)<400:
        u,d=q.pop(0)
        try: b=get(u);pages+=1;time.sleep(0.4)
        except Exception as e: log(f'NG {code} {u} {e}');continue
        ref_dayori=bool(re.search(r'だより|dayori|賛否|議決|採決|審議結果',u+' '+(re.search(r'<title>(.*?)</title>',b.decode('utf-8','ignore'),re.S) or [None,''])[1] if True else ''))
        if SAVEKEY.search(u) or ref_dayori:
            f=os.path.join(d0,f'p{saved:03d}_'+re.sub(r'[\\/:*?"<>|\s]','_',urllib.parse.urlparse(u).path)[-50:]+'.html')
            open(f,'wb').write(b);saved+=1;log(f'PAGE {code} {u} -> {os.path.basename(f)}')
        for l,t in links(u,b):
            if urllib.parse.urlparse(l).netloc!=host: continue
            lp=l.lower().split('?')[0]
            if lp.endswith('.pdf'):
                if (PDFKEY.search(l) or PDFKEY.search(t) or ref_dayori) and l not in pdfs: pdfs[l]=t
            elif d<6 and l not in seen and (PAGEKEY.search(l) or PAGEKEY.search(t)) and not re.search(r'\.(jpg|png|gif|zip|docx?|xlsx?|pptx?)$',lp):
                seen.add(l);q.append((l,d+1))
    for i,(l,t) in enumerate(pdfs.items()):
        if any(x.startswith(f'{i:03d}_') for x in os.listdir(d0)): continue
        f=os.path.join(d0,f'{i:03d}_'+re.sub(r'[\\/:*?"<>|\s]','',t)[:40]+'.pdf')
        try: open(f,'wb').write(get(l));log(f'OK {code} {l} {t}');time.sleep(0.4)
        except Exception as e: log(f'NG {code} {l} {e}')
    print(code,'pages',pages,'html',saved,'pdfs',len(pdfs),flush=True)
if __name__=='__main__':
    want=sys.argv[1:] or list(SITES)
    for c in want:
        try: crawl(c,SITES[c])
        except Exception as e: print('ERR',c,e,flush=True)
