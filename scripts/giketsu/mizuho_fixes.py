"""瑞穂市：表のセルだけでは決まらない2件を原文の注記どおりに直す（2026-11-28）。
令和3年第4回定例会の議案第76号・第78号は、件名の補正号数の上に訂正後の号数（「第９号」「第８号」）が小さく書き足されている。
表の下の注記：「１１月３０日提出の議案第７６号…（第８号）の前に、１２月８日提出の議案第７８号…（第９号）が可決されたため、計数整理しています。
①補正号数：議案第７６号（第８号）→（第９号） ②補正号数：議案第７８号（第９号）→（第８号）」
件名は提出時の表記のまま、号数の変更は注記に書く。使い方: python3 -I mizuho_fixes.py [--write]"""
import json,os,sys
P=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','data','giketsu','21','212164.json')
FIX={('令和3年第4回定例会','議案第76号'):('令和3年度瑞穂市一般会計補正予算（第8号）','原文の注記：議案第78号が先に可決されたため計数整理し、補正号数を（第8号）→（第9号）に変更'),
     ('令和3年第4回定例会','議案第78号'):('令和3年度瑞穂市一般会計補正予算（第9号）','原文の注記：議案第76号より先に可決されたため計数整理し、補正号数を（第9号）→（第8号）に変更')}
d=json.load(open(P,encoding='utf-8'));n=0
for s in d['sessions']:
    for it in s['items']:
        f=FIX.get((s['label'],it.get('no')))
        if f: it['title'],it['note']=f;n+=1;print(s['label'],it['no'],f)
print('fixed',n)
if '--write' in sys.argv: json.dump(d,open(P,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
