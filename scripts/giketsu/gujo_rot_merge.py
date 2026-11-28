"""gujo_rot_build.py の出力を整えて data/giketsu/21/212199.json に統合する（件名OCR・番号は連番で補正）。
使い方: python3 -I gujo_rot_merge.py <build.json> <fixes.json> <data/giketsu/21/212199.json>
fixes.json: {"<file名>": {"label":..., "names":[...], "seeds":{"議案第":79,...}, "patch":{"<行index>":{...}}}}"""
import sys,json,re
import difflib
b=json.load(open(sys.argv[1]));fx=json.load(open(sys.argv[2]));d=json.load(open(sys.argv[3]))
FIX=[('還人3年度','令和3年度'),('抽3年度','令和3年度'),('還3年度','令和3年度'),('よ3年度','令和3年度'),('高店','高鷲'),('和牛道','牛道'),('決算認定こついて','決算認定について'),('についでて','について'),('こついて','について'),('歳入吉出','歳入歳出'),('こついでて','について'),('諸毅','諸般'),('|',''),('和例','条例'),('決省','決算'),('増筑','増築'),('ついでて','について'),('についで','について')]
def kind(k,t):
    if '報告' in k: return '報告第'
    if '陳情' in k: return '陳情第'
    if '請' in k: return '請願第'
    if '議発' in k: return '議発'
    return '議案第'
def nk(t): return re.sub(r'令和\d+年度|\d+年度|[0-9０-９]+','#',t)
D={}
for _s in d['sessions']:
    for _i in _s['items']:
        if _i.get('title'): D.setdefault(nk(_i['title']),_i['title'])
def fixtitle(t,sy):
    k=nk(t);best=max(D,key=lambda q:difflib.SequenceMatcher(None,k,q).ratio()) if D else None
    if best and difflib.SequenceMatcher(None,k,best).ratio()>=0.96:
        base=D[best];yr=sy-1 if ('決算' in base or '利益の処分' in base) else sy
        return re.sub(r'令和\d+年度',f'令和{yr}年度',base),True
    return t,False
for s in b:
    if s['source']['file'] not in fx: continue
    f=fx[s['source']['file']];last={};items=[];prevk='議案第'
    for idx,i in enumerate(s['items']):
        k=kind(i['no'],i['title']) if re.search(r'[議陳報請]',i['no']) else prevk;prevk=k;m=re.search(r'(\d+)',i['no'].split('第')[-1] if '第' in i['no'] else i['no']);ds=m.group(1) if m else ''
        want=last.get(k,f.get('seeds',{}).get(k,0)-1)+1
        cands={int(ds or -1),int(ds[:-1]) if len(ds)>1 else -1}
        ok=bool(re.fullmatch(r'\d+',i['no'].split('第')[-1].replace('号','')))and 'ds'
        n=int(ds) if ok and int(ds) else want
        if n!=want and not ok: i['check']=((i['check']+'; ') if i['check'] else '')+f'番号が連番と不一致（OCR{ds}）'
        last[k]=n
        i['title']=i['title'].replace('|','')
        for a_,b_ in FIX: i['title']=i['title'].replace(a_,b_)
        _m=re.search(r'令和(\d+|元)年',f['label']);sy=1 if (not _m or _m.group(1)=='元') else int(_m.group(1));i['title'],okt=fixtitle(i['title'],sy)
        if not okt and k!='報告第' or (not okt and not re.search(r'(について|報告|書)$',i['title'])): print('TITLE?',idx,i['no'],i['title'])
        if i['title'].startswith('和3年度'): i['title']='令'+i['title']
        o={'no':f'{k}{n}号','title':i['title'],'date':i['date'] or None,'result_orig':i['result_orig'],'printed_yes':None if i['printed_yes'] is None else str(i['printed_yes']),'printed_no':None if i['printed_no'] is None else str(i['printed_no']),'counts':i['counts'],'votes':i['votes'],'check':i['check']}
        o.update(f.get('patch',{}).get(str(idx),{}))
        items.append(o)
    names=f['names']
    src={'file':s['source']['file'],'format':'image-pdf-table','sha256':s['source']['sha256'],'fetched_at':'2026-11-25','page_url':'https://www.city.gujo.gifu.jp/admin/gikai_kaigiroku/'}
    ses={'label':f['label'],'source':src,'members':[{'seat':j+1,'name':n} for j,n in enumerate(names)],'items':items}
    d['sessions']=[x for x in d['sessions'] if x['label']!=f['label']]+[ses]
json.dump(d,open(sys.argv[3],'w'),ensure_ascii=False,indent=1)
print('sessions',len(d['sessions']))
