"""下呂市「議案詳細と審議結果」ページ（会期ごとのHTML表）→ 会期JSON。
表の列＝議案名（先頭行が番号と件名、続く文は提案理由）／付託委員会／審議結果（例「可決（全会一致）」）。議決日は表に無いので date は None。
使い方: python3 -I gero_build.py <crawl8/212202のディレクトリ> <出力json>"""
import sys,os,re,json,html,hashlib,glob
d,out=sys.argv[1:3]
Z=str.maketrans('０１２３４５６７８９','0123456789')
def tx(s): return re.sub(r'[\s​　]+',' ',html.unescape(re.sub(r'<[^>]+>',' ',s))).strip()
idx={l.split('\t')[0]:l.rstrip('\n').split('\t') for l in open(os.path.join(d,'_index.tsv'),encoding='utf-8')}
ss=[];bad=[]
for f in sorted(glob.glob(os.path.join(d,'*.html'))):
    b=open(f,'rb').read();t=b.decode('utf-8')
    ti=re.search(r'<title>(.*?)</title>',t,re.S).group(1)
    m=re.search(r'令和(元|\d+)年第(\d+)回下呂市議会(定例会|臨時会)',ti)
    if not m: bad.append((f,ti));continue
    y=1 if m.group(1)=='元' else int(m.group(1))
    items=[];seen=set()
    for r in re.findall(r'<tr[^>]*>(.*?)</tr>',t,re.S):
        c=re.findall(r'<t[hd][^>]*>(.*?)</t[hd]>',r,re.S)
        if len(c)<3 or '付託委員会' in c[1]: continue
        first=re.split(r'<br\s*/?>|</p>',c[0],maxsplit=1)[0]
        a=re.sub(r'第\s+(\d)',r'第\1',tx(first).translate(Z))
        mm=re.match(r'((?:委員会提出議案|委員会提案|承|議|報|選|発議|発|請|陳|諮|認|同)[^\s]*?第?\d+号)\s*(.*)',a)
        if mm: no,title=mm.group(1),mm.group(2)
        else: no,title='',a
        res=tx(c[-1]).replace(' ','')
        items.append({'no':no,'title':title,'date':None,'result_orig':res,'check':None})
    if not items: bad.append((f,'項目なし'));continue
    kind=m.group(3)
    ss.append({'label':f'令和{m.group(1)}年第{m.group(2)}回{kind}','year':2018+y,'source':{'file':os.path.basename(f),'format':'html-table','sha256':hashlib.sha256(b).hexdigest(),'kind':'市公表「議案詳細と審議結果」','fetched_at':'2026-11-27','url':idx[os.path.basename(f)][1]},'members':[],'items':items})
json.dump(ss,open(out,'w'),ensure_ascii=False,indent=1)
print(len(ss),sum(len(s['items']) for s in ss),'bad',bad)
for s in ss: print(s['label'],len(s['items']),sum(1 for i in s['items'] if not i['no']),sum(1 for i in s['items'] if not i['result_orig']))
