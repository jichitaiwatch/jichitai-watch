"""関市：議会だより第9号 p.8「本会議で賛否が分かれた議案」の市議第1号（非核三原則の堅持を求める意見書）の議決結果を補う（2026-11-28）。
行の記号は23個で、先頭の「×」が議決結果の欄（凡例：◎可決・×否決）、続く22個が議員の賛否（既存と一致）。以前の取り込みは結果の欄を空にしていた。
使い方: python3 -I seki_fixes.py [--write]"""
import json,os,sys
P=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','data','giketsu','21','212059.json')
d=json.load(open(P,encoding='utf-8'));n=0
for s in d['sessions']:
    if s['label']!='令和8年第1回定例会': continue
    for it in s['items']:
        if it.get('title')=='非核三原則の堅持を求める意見書' and not it.get('result_orig'):
            it['result_orig']='×';it['no']=it.get('no') or '市議第1号';n+=1;print(it['no'],it['title'],'結果 ×（否決）')
print('fixed',n)
if '--write' in sys.argv: json.dump(d,open(P,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
