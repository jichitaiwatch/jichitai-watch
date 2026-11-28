"""賛否のキーを議席番号に合わせる（2026-11-28）。
data-schema.md：votes のキーは議席番号（seat）。いくつかの取り込みは、名簿の seat を1始まりにしながら、
賛否のキーを列の順番（0始まり）で書いていた。画面は seat でキーを引くため、賛否が1人ずつ隣の議員に付き、
先頭のキー「0」は名簿に無いので番号のまま表示されていた。
直す条件（すべて満たす会期だけ。満たさない会期は報告のみ）：
 ① 名簿の seat が 1..n の連番で、名簿の並び順どおり　② 賛否のキーが 0..n-1 の範囲で、名簿に無いキー「0」がある
 ③ キーに n（＝1始まりなら有るはずの最後の番号）が無い
このとき「列の順番 i の賛否 → seat i+1 の議員」に付け替える（記号は変えない）。
使い方: python3 -I seat_rekey.py [area_code ...] [--write]"""
import json,glob,os,sys
H=os.path.dirname(os.path.abspath(__file__))
def fix(path,write):
    d=json.load(open(path,encoding='utf-8'));done=[];left=[]
    for s in d['sessions']:
        ms=s.get('members') or []
        if not ms: continue
        seats=[m.get('seat') for m in ms];n=len(ms)
        ks={k for it in s['items'] for k in (it.get('votes') or {})}
        if not ks or ks<= {str(x) for x in seats}|{m.get('name') for m in ms}: continue
        ok=seats==list(range(1,n+1)) and all(k.isdigit() for k in ks) and '0' in ks and max(int(k) for k in ks)<=n-1
        if not ok: left.append((s['label'],seats[:3],sorted(ks,key=lambda x:(not x.isdigit(),int(x) if x.isdigit() else 0))[:3]));continue
        for it in s['items']:
            if it.get('votes'): it['votes']={str(int(k)+1):v for k,v in it['votes'].items()}
        done.append(s['label'])
    if write and done: json.dump(d,open(path,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
    return d['council'],done,left
if __name__=='__main__':
    codes=[a for a in sys.argv[1:] if a!='--write']
    for p in sorted(glob.glob(os.path.join(H,'..','..','data','giketsu','21','*.json'))):
        if codes and os.path.basename(p)[:6] not in codes: continue
        c,done,left=fix(p,'--write' in sys.argv)
        if done or left: print(os.path.basename(p)[:6],c,'直した会期',len(done),'直せない会期',len(left),left[:3])
