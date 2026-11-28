"""川辺町議会だよりを号数から推定したURLで集める（人のPCで実行）。
号は年4回（2・5・8・11月）。189号=2026年11月発行から3か月ずつ遡る。
保存先 _ai-out/giketsu-batch/crawl/215031/<号>.pdf。取得済みはスキップ。結果は同フォルダの fetch.log。"""
import os,time,urllib.request
ROOT=os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),'_ai-out','giketsu-batch','crawl','215031')
os.makedirs(ROOT,exist_ok=True)
HOSTS=['https://www.kawabe-gifu.jp','https://kawabe-gifu.jp']
def get(u):
    r=urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0 (jichitai-watch research)'})
    b=urllib.request.urlopen(r,timeout=30).read()
    return b if b[:4]==b'%PDF' else None
log=open(os.path.join(ROOT,'fetch.log'),'w',encoding='utf-8')
for n in range(189,119,-1):
    out=os.path.join(ROOT,f'{n}.pdf')
    if os.path.exists(out): continue
    k=189-n;y=2026;m=11-3*k
    while m<1: m+=12;y-=1
    names=[f'kawabegikai{y%100:02d}{m:02d}_{n}_web.pdf',f'kawabegikai{y%100:02d}{m:02d}_{n}.pdf',f'{n}.pdf',f'kawabe{n}.pdf']
    dirs=[]
    for dm in (0,1,-1,2):
        yy,mm=y,m+dm
        if mm>12: mm-=12;yy+=1
        if mm<1: mm+=12;yy-=1
        dirs.append(f'/wp-content/uploads/{yy}/{mm:02d}/')
    dirs.append('/wp-content/uploads/2013/02/')
    got=False
    for h in HOSTS:
        for d in dirs:
            for nm in names:
                u=h+d+nm
                try: b=get(u)
                except Exception: b=None
                time.sleep(0.15)
                if b:
                    open(out,'wb').write(b);log.write(f'OK {n} {u}\n');log.flush();got=True;break
            if got:break
        if got:break
    if not got: log.write(f'NG {n}\n');log.flush()
    print(n,'OK' if got else 'NG',flush=True)
