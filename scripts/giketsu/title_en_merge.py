"""手で訳した件名テンプレートの英訳を data/giketsu/title_en/manual.tsv（日本語テンプレート<TAB>英訳）に取り込む。
使い方: python3 -I title_en_merge.py <待ち行列.tsv（1行1テンプレート）> <訳.tsv（行番号<TAB>英訳）>
記号の使い方が日本語と合わないもの（title_template.check）は取り込まず表示する。英訳 '!UNREADABLE' は「原文が崩れて読めない」の印。"""
import sys,os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import title_template as TT
q=[l.rstrip('\n') for l in open(sys.argv[1],encoding='utf-8')]
P=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','data','giketsu','title_en','manual.tsv')
cur={}
if os.path.exists(P):
    for l in open(P,encoding='utf-8'):
        a,b=l.rstrip('\n').split('\t',1);cur[a]=b
ok=bad=0
for l in open(sys.argv[2],encoding='utf-8'):
    l=l.rstrip('\n')
    if not l.strip(): continue
    i,en=l.split('\t',1);jp=q[int(i)];en=en.strip()
    if en!='!UNREADABLE' and not TT.check(jp,en): print('NG',i,jp,'=>',en);bad+=1;continue
    cur[jp]=en;ok+=1
open(P,'w',encoding='utf-8').write(''.join(f'{a}\t{b}\n' for a,b in sorted(cur.items())))
print('merged',ok,'ng',bad,'total',len(cur))
