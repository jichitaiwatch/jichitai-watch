"""指定URLの取得（人のPCで実行）。scripts/giketsu/urls/<area_code>.tsv（URL<TAB>題名）を読み、
_ai-out/giketsu-batch/crawl8/<area_code>/ に保存する。取得済みはスキップ。索引 _index.tsv（file,url,title）。
使い方: set "PYTHONUTF8=1" && python scripts\\giketsu\\fetch_urls.py 212202"""
import os,sys,re,time,ssl,urllib.request
HERE=os.path.dirname(os.path.abspath(__file__))
OUT=os.environ.get('AIOUT') or os.path.join(os.path.dirname(os.path.dirname(HERE)),'_ai-out')
NV=ssl.create_default_context();NV.check_hostname=False;NV.verify_mode=ssl.CERT_NONE
def get(u):
    rq=urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0 (jichitai-watch research)'})
    try: return urllib.request.urlopen(rq,timeout=40).read()
    except Exception as e:
        if 'SSL' in repr(e): return urllib.request.urlopen(rq,timeout=40,context=NV).read()
        raise
for code in sys.argv[1:]:
    d=os.path.join(OUT,'giketsu-batch','crawl8',code);os.makedirs(d,exist_ok=True)
    idx=os.path.join(d,'_index.tsv');have=set()
    if os.path.exists(idx): have={l.split('\t')[1] for l in open(idx,encoding='utf-8') if '\t' in l}
    ix=open(idx,'a',encoding='utf-8');n=len(have);ok=0
    for l in open(os.path.join(HERE,'urls',code+'.tsv'),encoding='utf-8'):
        u,_,t=l.rstrip('\n').partition('\t')
        if not u or u in have: continue
        try: b=get(u)
        except Exception as e: print('NG',u,e);continue
        f=f'{n:03d}'+('.pdf' if u.lower().endswith('.pdf') else '.html');n+=1;ok+=1
        open(os.path.join(d,f),'wb').write(b);ix.write(f'{f}\t{u}\t{t}\n');ix.flush();time.sleep(0.4)
    print(code,'取得',ok,'件 / 計',n)
