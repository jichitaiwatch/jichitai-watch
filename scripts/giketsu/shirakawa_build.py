"""白川村「上程議案一覧」PDF（会期ごと：議案番号・件名・議決年月日・議決の結果）と
白川町「議案（議決）書」PDF（年ごと：番号・提出月日・件名・議決月日・議決の結果・摘要＝会期名。同じ値は「〃」）→ 会期JSON。
使い方: python3 -I shirakawa_build.py mura|machi <出力json> <pdf>..."""
import sys,re,json,hashlib,pdfplumber
mode,out=sys.argv[1:3]
Z=str.maketrans('０１２３４５６７８９','0123456789')
def n(s): return re.sub(r'[\s　]','',s or '').translate(Z)
ss=[]
for f in sys.argv[3:]:
    b=open(f,'rb').read();p=pdfplumber.open(f);base=f.split('/')[-1]
    src={'file':base,'format':'text-pdf-table','sha256':hashlib.sha256(b).hexdigest(),'fetched_at':'2026-11-27'}
    rows=[r for pg in p.pages for t in pg.extract_tables() for r in t]
    if mode=='mura':
        m=re.search(r'令和(元|\d+)年第(\d+)回白川村議会(定例会|臨時会)',n(base));y=1 if m.group(1)=='元' else int(m.group(1))
        items=[]
        for r in rows:
            if not r[0] or '議案番号' in r[0] or not re.fullmatch(r'\d+',n(r[0])): continue
            d=n(r[2]);d=d if '年' in d else f'令和{y}年'+d
            items.append({'no':n(r[0]),'title':n(r[1]),'date':d,'result_orig':n(r[3]),'check':None})
        ss.append({'label':f'令和{y}年第{m.group(2)}回{m.group(3)}','year':2018+y,'source':{**src,'kind':'村公表「上程議案一覧」'},'members':[],'items':items})
    else:
        m=re.search(r'令和(元|\d+)年',n(p.pages[0].extract_text().split('\n')[0]));y=1 if m.group(1)=='元' else int(m.group(1))
        g={};prev=['','','']
        for r in rows:
            if len(r)<5 or not r[0] or not re.fullmatch(r'\d+',n(r[0])) or not n(r[-4]): continue
            date,res=n(r[-3]),n(r[-2]);ses=n((r[-1] or '').split('\n')[0])
            date,res,ses=[prev[i] if v=='〃' else v for i,v in enumerate((date,res,ses))];prev=[date,res,ses]
            g.setdefault(ses,[]).append({'no':n(r[0]),'title':n(r[-4]),'date':f'令和{y}年'+date,'result_orig':res,'check':None})
        for ses,items in g.items():
            mm=re.match(r'第(\d+)回(定例会|臨時会)',ses);ses=(mm.group(0) if mm else ses)
            ss.append({'label':f'令和{y}年'+(ses if mm else '（会期不明）'),'year':2018+y,'source':{**src,'kind':'町公表「議案（議決）書」'},'members':[],'items':items})
json.dump(ss,open(out,'w'),ensure_ascii=False,indent=1)
for s in ss: print(s['label'],len(s['items']),sum(1 for i in s['items'] if not i['result_orig'] or not i['no']))
