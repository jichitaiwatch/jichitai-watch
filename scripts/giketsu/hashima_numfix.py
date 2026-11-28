"""羽島市：番号の欄が空（no=null）で、件名の途中に番号（議第６４号 等）が挟まった議案を直す（2026-11-28）。
原因：番号の欄と件名の欄の文字が同じ行に並び、文字の位置の順で件名に番号が混ざった。
件名から番号を取り除き、番号の欄が空なら取り除いた番号を入れる（番号はPDFに印字されたもの）。
使い方: python3 -I hashima_numfix.py [--write]"""
import json,os,re,sys
P=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','data','giketsu','21','212091.json')
d=json.load(open(P,encoding='utf-8'));n=0
for s in d['sessions']:
    for it in s['items']:
        t=it.get('title') or ''
        m=re.search(r'(発?議第[0-9０-９]+号)',t)
        if it.get('no') is None and m and m.start()>4 and not re.search(r'(に対する|についての)',t[m.end():m.end()+6]):
            new=t[:m.start()]+t[m.end():]
            print(s['label'],m.group(1),'\n  旧',t,'\n  新',new);it['title']=new;it['no']=m.group(1);n+=1
print('fixed',n)
if '--write' in sys.argv: json.dump(d,open(P,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
