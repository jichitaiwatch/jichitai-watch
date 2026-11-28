"""大野町：ホームページの議決結果の件名が2行に折り返され、2行目が取り込まれていなかった2件を、原文（HTML）の2行目まで含めて直す（2026-11-28）。
原文：令和7年第1回定例会 000.html「議第10号 件名 大野町行政手続における…個人番号の利用及び（改行）特定個人情報の提供に関する条例の一部を改正する条例について」
　　　令和元年第3回定例会 006.html「議第38号 件名 成年被後見人等の…整備に関する法律の（改行）施行に伴う関係条例の整備に関する条例について」
使い方: python3 -I ohno_fixes.py [--write]"""
import json,os,sys
P=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','data','giketsu','21','214035.json')
ADD={('令和7年第1回定例会','議第10号'):'特定個人情報の提供に関する条例の一部を改正する条例について',
     ('令和元年第3回定例会','議第38号'):'施行に伴う関係条例の整備に関する条例について'}
d=json.load(open(P,encoding='utf-8'));n=0
for s in d['sessions']:
    for it in s['items']:
        a=ADD.get((s['label'],it.get('no')))
        if a and not it['title'].endswith(a): it['title']+=a;n+=1;print(s['label'],it['no'],it['title'])
print('fixed',n)
if '--write' in sys.argv: json.dump(d,open(P,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
