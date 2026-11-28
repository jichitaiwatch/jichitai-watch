"""関ケ原町「会議結果」PDF（表：[番号,]議案番号・件名・議決月日・結果）→ 会期JSON。
使い方: python3 -I sekigahara_build.py <出力json> <url> <pdf>...（1PDF＝1会期。表題行「…第N回関ケ原町議会定例会/臨時会 会議結果」から会期名を得る）"""
import sys,re,json,hashlib,pdfplumber
out,url=sys.argv[1:3]
Z=str.maketrans('０１２３４５６７８９','0123456789')
def n(s): return re.sub(r'[\s　]','',s or '').translate(Z)
ss=[]
for f in sys.argv[3:]:
    b=open(f,'rb').read();p=pdfplumber.open(f)
    head=n(p.pages[0].extract_text().split('\n')[0])
    m=re.match(r'(令和|平成)(元|\d+)年第(\d+)回関ケ原町議会(定例会|臨時会)',head)
    y=1 if m.group(2)=='元' else int(m.group(2))
    base=2018 if m.group(1)=='令和' else 1988
    items=[]
    for pg in p.pages:
        for t in pg.extract_tables():
            for r in t:
                c=[n(x) for x in r]
                if '議決月日' in c or '議案番号' in c: continue
                if len(r)>=4:
                    no,title,date,res=[n(x) if i!=1 else re.sub(r'[\s　]','',x or '') for i,x in enumerate(r[-4:])]
                    if not res or not re.search(r'日',date): continue
                    date=f"{m.group(1)}{m.group(2)}年{date}"
                    items.append({'no':no,'title':title,'date':date,'result_orig':res,'check':None})
    ss.append({'label':f'{m.group(1)}{m.group(2)}年第{m.group(3)}回{m.group(4)}','year':base+y,'source':{'file':f.split('/')[-1],'format':'text-pdf-table','sha256':hashlib.sha256(b).hexdigest(),'kind':'町公表「会議結果」','fetched_at':'2026-11-27'},'members':[],'items':items})
json.dump(ss,open(out,'w'),ensure_ascii=False,indent=1)
for s in ss: print(s['label'],len(s['items']),s['items'][0],s['items'][-1])
