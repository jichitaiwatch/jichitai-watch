"""可児市議会「議案・議決結果」の会期別ページを集める（人のPCで実行）。
索引 https://gikai-kani.lg.jp/result のリンク（/archives/result/result-*）を全件取得する。
保存先 _ai-out/giketsu-batch/crawl3/212148/<slug>.html。取得済みはスキップ。結果は同フォルダの fetch.log。"""
import os,re,time,urllib.request
ROOT=os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),'_ai-out','giketsu-batch','crawl3','212148')
os.makedirs(ROOT,exist_ok=True)
UA={'User-Agent':'Mozilla/5.0 (jichitai-watch research)'}
def get(u):
    return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=30).read()
log=open(os.path.join(ROOT,'fetch.log'),'w',encoding='utf-8')
idx=get('https://gikai-kani.lg.jp/result').decode('utf-8','ignore')
urls=sorted(set(re.findall(r'https://gikai-kani\.lg\.jp/archives/result/result-[0-9a-z-]+',idx)))
print(len(urls),'urls',flush=True)
for u in urls:
    slug=u.rsplit('/',1)[1]
    out=os.path.join(ROOT,slug+'.html')
    if os.path.exists(out): continue
    try:
        open(out,'wb').write(get(u));log.write('OK '+u+'\n')
    except Exception as e:
        log.write('NG '+u+' '+str(e)+'\n')
    log.flush();time.sleep(0.4)
print('done',flush=True)
