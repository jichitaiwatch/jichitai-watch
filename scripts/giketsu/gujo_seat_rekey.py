"""郡上市 画像PDFの8会期：賛否のキーが0始まり（列の順番）なのに、名簿の議席番号は1始まりで、
画面では賛否が1人ずつ隣の議員に付いていた（キー「0」は名簿に無く、番号のまま表示）。2026-11-28 修正。
名簿は列の順に並び議席番号＝順番＋1 であることを確かめたうえで、キーを＋1する（賛否の記号は変えない）。
確認：議長の「－」が付く列は 兼山悌孝（〜令和元年）・田代はつ江（令和4〜5年）で、議長の在任と合う。
使い方: python3 -I gujo_seat_rekey.py [--write]"""
import json,os,sys
P=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','data','giketsu','21','212199.json')
d=json.load(open(P,encoding='utf-8'));n=0
for s in d['sessions']:
    if s['source'].get('format')!='image-pdf-table': continue
    seats=[m['seat'] for m in s['members']]
    ks={int(k) for it in s['items'] for k in (it.get('votes') or {})}
    if seats!=list(range(1,len(seats)+1)) or not ks or min(ks)!=0 or max(ks)!=len(seats)-1: continue
    for it in s['items']:
        if it.get('votes'): it['votes']={str(int(k)+1):v for k,v in it['votes'].items()}
    n+=1;print('rekey',s['label'])
print('会期',n)
if '--write' in sys.argv: json.dump(d,open(P,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
