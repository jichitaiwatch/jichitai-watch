"""輪之内町「議決結果」PDF（1ページの表：議案番号・（件名）…・議決日・議決結果）→ 会期JSON。
使い方: python3 -I wanouchi_build.py <出力json> <pdf>...（会期名は1ページ目の1行目「令和N年第M回定例|臨時輪之内町議会提出議案」）"""
import sys,re,json,hashlib,pdfplumber
Z=str.maketrans('０１２３４５６７８９','0123456789')
def n(s): return re.sub(r'[\s　]','',s or '').translate(Z)
ss=[]
for f in sys.argv[2:]:
    b=open(f,'rb').read();p=pdfplumber.open(f)
    m=re.match(r'令和(\d+)年第(\d+)回(定例|臨時)',n(p.pages[0].extract_text().split('\n')[0]))
    y,k,kind=int(m.group(1)),m.group(2),m.group(3)+'会'
    items=[]
    for pg in p.pages:
        for t in pg.extract_tables():
            for r in t:
                if not r[0] or not r[0].strip(): continue
                title=re.sub(r'^\s*（件名）\s*','',r[1] or '');title=re.sub(r'[\s　]*\n[\s　]*','／',title.strip()).replace('（件名）','')
                items.append({'no':n(r[0]),'title':title,'date':f'令和{y}年'+n(r[2]),'result_orig':n(r[3]),'check':None})
    ss.append({'label':f'令和{y}年第{k}回{kind}','year':2018+y,'source':{'file':f.split('/')[-1],'format':'text-pdf-table','sha256':hashlib.sha256(b).hexdigest(),'kind':'町公表「議決結果」','fetched_at':'2026-11-27'},'members':[],'items':items})
json.dump(ss,open(sys.argv[1],'w'),ensure_ascii=False,indent=1)
for s in ss: print(s['label'],len(s['items']),[i['no'] for i in s['items']][:3],s['items'][-1]['no'],sum(1 for i in s['items'] if not i['result_orig']))
