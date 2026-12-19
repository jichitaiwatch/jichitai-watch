"""件名（日本語原文）→ 英訳 の対応表を作る。画面（TypeScript）は原文でこの表を引く。
使い方: python -X utf8 scripts/giketsu/gen_title_en_map.py  → data/giketsu/title_en/titles_en.json
対象は data/giketsu/21・23・24 の全件名。引く順番：
  1 手訳・規則訳の表（manual.tsv・templates_en.tsv。岐阜のときの型の作り方＝RX_OLD で完全一致）
  2 型のそろえ（title_template.canon）で同じになる手訳
  3 骨組みの規則と部品の訳（title_en_rules.py・parts_en.tsv・manual_tokai.tsv）
訳せなかった件名は表に入れず、最後に一覧で出す（推定で埋めない・D-25）。'!UNREADABLE'＝原文が崩れて読めない。"""
import sys,os,json,glob,re
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import title_template as TT, title_en_rules as E
root=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..')
U='!UNREADABLE'
tpl={}
# 手訳（manual.tsv）を優先し、無ければ規則の訳（templates_en.tsv）
for n in ('templates_en.tsv','manual.tsv'):
    for l in open(os.path.join(root,'data/giketsu/title_en',n),encoding='utf-8'):
        a,b=l.rstrip('\n').split('\t',1);tpl[a]=b
cano={TT.canon(a):b for a,b in tpl.items() if b==U}   # 崩れの印も型でそろえて引く（訳のある型は E.WHOLE が持つ）
def one(t):
    tp,vals=TT.templ(t,TT.RX_OLD)
    en=tpl.get(tp)
    if en==U: return U
    if en is not None and TT.check(tp,en): return TT.render(en,vals)
    t=re.sub(r'\(cid:\d+\)|[（(]?PDF(?:ファイル)?[:/：]?[0-9０-９]+(?:[.．][0-9０-９]+)?[KMＫＭ][BＢ][)）]?','',t)   # 読めない字の印・ファイルの大きさの添え書き
    tp,vals=TT.templ(t)
    k=TT.canon(tp)
    if cano.get(k)==U: return U
    en=E.translate(k)
    if en is None: return None
    if U in en: return U
    if not TT.check(k,en): return None
    if TT.sig(k)!=[f'[{a}]' for a,_ in vals]: return None   # 値の並びが合わないものは使わない
    try: return TT.render(en,vals)
    except IndexError: print('月名にできない値',t[:80],'|',en[:120]); return None
out={};miss={};n=0
for f in sorted(glob.glob(os.path.join(root,'data/giketsu/2[134]/2*.json'))):
    for s in json.load(open(f,encoding='utf-8'))['sessions']:
        for it in s['items']:
            t=it.get('title')
            if not t: continue
            n+=1
            if t in out: continue
            if t in miss: miss[t]+=1;continue
            en=one(t)
            if en is None: miss[t]=1
            else: out[t]=en if en==U else E.polish(t,en)
json.dump(out,open(os.path.join(root,'data/giketsu/title_en/titles_en.json'),'w',encoding='utf-8'),ensure_ascii=False,indent=0,sort_keys=True)
print('件名',n,'種類',len(out)+len(miss),'訳あり',sum(v!=U for v in out.values()),'読めない',sum(v==U for v in out.values()),'未訳',len(miss))
for t in list(miss)[:60]: print('未訳',miss[t],t[:120])
