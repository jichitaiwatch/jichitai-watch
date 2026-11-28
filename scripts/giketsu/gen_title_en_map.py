"""件名（日本語原文）→ 英訳 の対応表を作る。画面（TypeScript）は原文でこの表を引く。
使い方: python3 -I scripts/giketsu/gen_title_en_map.py  → data/giketsu/title_en/titles_en.json
訳せなかった件名は表に入れない（推定で埋めない・D-25）。"""
import sys,os,json,glob
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import title_template as TT, title_en as TE
root=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..')
tpl={}
# 手訳（manual.tsv）を優先し、無ければ規則の訳（templates_en.tsv）。'!UNREADABLE'＝原文が崩れて読めない（画面は「読み取れず」と表示）
for n in ('templates_en.tsv','manual.tsv'):
    for l in open(os.path.join(root,'data/giketsu/title_en',n),encoding='utf-8'):
        a,b=l.rstrip('\n').split('\t',1);tpl[a]=b
out={};total=set()
for f in sorted(glob.glob(os.path.join(root,'data/giketsu/21/2*.json'))):
    for s in json.load(open(f,encoding='utf-8'))['sessions']:
        for it in s['items']:
            t=it.get('title')
            if not t or t in out: continue
            total.add(t)
            tp,vals=TT.templ(t)
            en=tpl.get(tp)
            if en is None: continue
            if en=='!UNREADABLE': out[t]=en;continue
            if not TT.check(tp,en): continue
            out[t]=TT.render(en,vals)
json.dump(out,open(os.path.join(root,'data/giketsu/title_en/titles_en.json'),'w',encoding='utf-8'),ensure_ascii=False,indent=0,sort_keys=True)
print('unique titles',len(total),'translated',sum(1 for v in out.values() if v!='!UNREADABLE'),'unreadable',sum(1 for v in out.values() if v=='!UNREADABLE'))
