"""笠松町「議決結果一覧表」ページ（会期ごとの見出し＋表：議案名・議決年月日・議決結果）→ 会期JSON。
使い方: python3 -I kasamatsu_build.py <html> <url> <出力json>"""
import sys,re,html,json,hashlib
f,url,out=sys.argv[1:4]
b=open(f,'rb').read();t=b.decode('utf-8')
def tx(s): return re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>',' ',s))).strip()
parts=re.split(r'(<table.*?</table>)',t,flags=re.S);ss=[]
for i,p in enumerate(parts):
    if not p.startswith('<table'): continue
    m=re.findall(r'令和(\d+)年第(\d+)回(定例会|臨時会)議決結果',tx(parts[i-1]))
    if not m: continue
    y,n,k=m[-1];items=[]
    for r in re.findall(r'<tr[^>]*>(.*?)</tr>',p,re.S):
        c=[tx(x) for x in re.findall(r'<t[hd][^>]*>(.*?)</t[hd]>',r,re.S)]
        if len(c)==3 and c[0]!='議案名': items.append({'no':None,'title':c[0],'date':c[1],'result_orig':c[2],'check':None})
    ss.append({'label':f'令和{y}年第{n}回{k}','year':2018+int(y),'source':{'file':f.split('/')[-1],'format':'html-table','sha256':hashlib.sha256(b).hexdigest(),'kind':'町公表「議決結果一覧表」','fetched_at':'2026-11-27','url':url},'members':[],'items':items})
json.dump(ss,open(out,'w'),ensure_ascii=False,indent=1)
for s in ss: print(s['label'],len(s['items']),sum(1 for i in s['items'] if not i['result_orig']))
