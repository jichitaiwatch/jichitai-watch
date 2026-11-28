"""議員別賛否の元資料を一括取得（人のPCで実行）。出力: _ai-out/giketsu-batch/<キー>/ 
1) 郡上市: 年別ページ(令和8年〜平成21年)を保存し、「議員別」を含むリンクのPDFを全部取得
2) sources.json の status=todo の議会: source_url を取得（PDF/HTML そのまま）
既に取得済みのファイルはスキップ。失敗は _ai-out/giketsu-batch/fetch.log に残す。"""
import sys,os,re,json,time,urllib.request,urllib.parse,html
OUT=os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),'_ai-out','giketsu-batch')
LOG=[]
def get(url):
    req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 (jichitai-watch research)'})
    return urllib.request.urlopen(req,timeout=60).read()
def save(url,path):
    if os.path.exists(path) and os.path.getsize(path)>0: return open(path,'rb').read()
    os.makedirs(os.path.dirname(path),exist_ok=True)
    try:
        b=get(url);open(path,'wb').write(b);LOG.append(f'OK {len(b)} {url} -> {path}');print('OK',len(b),os.path.basename(path),flush=True);time.sleep(0.5);return b
    except Exception as e:
        LOG.append(f'NG {e} {url}');print('NG',e,url,flush=True);return None
def main():
    G='https://www.city.gujo.gifu.jp'
    ids=[12650,10821,10152,9805,8403,7792,7589,7367,6100,5641,5159,4635,4210,3686,3024,2233,1261,9405]
    for i in ids:
        url=f'{G}/admin/detail/{i}.html'
        b=save(url,os.path.join(OUT,'gujo','pages',f'{i}.html'))
        if not b: continue
        s=b.decode('utf-8','ignore')
        for m in re.finditer(r'<a[^>]+href="([^"]+\.pdf)"[^>]*>(.*?)</a>',s,re.S):
            h,t=m.group(1),re.sub(r'<[^>]+>','',html.unescape(m.group(2))).strip()
            if '議員別' not in t: continue
            u=urllib.parse.urljoin(url,h)
            lab=re.sub(r'[\\/:*?"<>|\s（）()]','',t.replace('議員別採択結果一覧表','').replace('議員別採択結果一覧',''))
            save(u,os.path.join(OUT,'gujo',f'{i}_{lab or os.path.basename(h)}_{os.path.basename(h)[:8]}.pdf'))
    d=json.load(open(os.path.join(os.path.dirname(OUT),'..','data','giketsu','sources.json'),encoding='utf-8'))
    for c in (d['councils'] if 'councils' in d else d):
        if c['status']!='todo': continue
        u=c['source_url'];ext='.pdf' if u.lower().endswith('.pdf') else '.html'
        save(u,os.path.join(OUT,'others',f"{c['area_code']}_{os.path.basename(urllib.parse.urlparse(u).path) or 'index'}"+('' if u.lower().endswith(ext) else ext)))
    open(os.path.join(OUT,'fetch.log'),'w',encoding='utf-8').write('\n'.join(LOG))
    print('完了。ファイル数',sum(len(f) for _,_,f in os.walk(OUT)))
main()
