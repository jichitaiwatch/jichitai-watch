"""池田町「会議結果」PDF（1PDF＝1会期。表：議案番号・件名・議決月日・結果）→ 会期JSON。
使い方: python3 -I ikeda_build.py <出力json> <pdf>::<url>..."""
import sys,re,json,hashlib,pdfplumber
Z=str.maketrans('０１２３４５６７８９','0123456789')
def n(s): return re.sub(r'[\s　]','',s or '').translate(Z)
ss=[]
for a in sys.argv[2:]:
    f,url=a.split('::',1);b=open(f,'rb').read();p=pdfplumber.open(f)
    m=re.match(r'(令和|平成)(元|\d+)年池田町議会第(\d+)回(定例会|臨時会)',n(p.pages[0].extract_text().split('\n')[0]))
    y=1 if m.group(2)=='元' else int(m.group(2));items=[]
    for pg in p.pages:
        for t in pg.extract_tables():
            for r in t:
                if len(r)<4 or n(r[0]) in ('','議案番号') or not n(r[3]): continue
                items.append({'no':n(r[0]),'title':n(r[1]),'date':f'{m.group(1)}{m.group(2)}年'+n(r[2]),'result_orig':n(r[3]),'check':None})
    ss.append({'label':f'{m.group(1)}{m.group(2)}年第{m.group(3)}回{m.group(4)}','year':(2018 if m.group(1)=='令和' else 1988)+y,'source':{'file':f.split('/')[-1],'format':'text-pdf-table','sha256':hashlib.sha256(b).hexdigest(),'kind':'町公表「会議結果」','fetched_at':'2026-11-28','url':url},'members':[],'items':items})
json.dump(ss,open(sys.argv[1],'w'),ensure_ascii=False,indent=1)
for s in ss: print(s['label'],len(s['items']),s['items'][0]['no'],s['items'][-1]['no'])
