"""result_table.build を会議結果PDF一覧（fetch_link_list.py の manifest.tsv）に当てる（2026-12-11 養老町・関ケ原町）。
使い方（リポジトリ直下）: set "PYTHONUTF8=1" && set "FETCHED_AT=2026-12-11" && python -I scripts/giketsu/result_table_manifest.py <出力json> <資料の種類> <manifest.tsv> <リンクの文字から除く語（例 関ケ原町議会）> [既存の data/giketsu/21/<code>.json]
出力は manifest の順。write_result_only.py で data に書いたあと、会期の並び（新しい順）は呼び出し側で確かめる（同じ年・同じ回の定例会と臨時会は write_result_only.py の並べ方では前後が決まらない）。
会期名は PDF の見出しのまま（既存の legend_note「会期名は資料の表題のまま」）。町のページのリンクの文字と違うときは notes に両方を書く。
見出しが読めない（「臨会」「年度」）・見出しどおりだと別の会期と同じ名前になるときだけ、リンクの文字を会期名にして notes に書く。
文字の無い（画像だけの）PDF は取り込まず IMAGE として出す。"""
import sys,json,os,re
sys.path.insert(0,'scripts/giketsu')
import result_table as R
out,kind,man,strip=sys.argv[1],sys.argv[2],sys.argv[3],sys.argv[4]
oldp=sys.argv[5] if len(sys.argv)>5 else None
base=os.path.dirname(man)
Z=str.maketrans('０１２３４５６７８９','0123456789')
LAB=re.compile(r'(令和|平成)(元|\d+)年第(\d+)回(定例会|臨時会)')
old={}
if oldp and os.path.exists(oldp):
    for s in json.load(open(oldp,encoding='utf-8'))['sessions']: old[s['source'].get('sha256')]=s['source'].get('fetched_at')
rows=[l.rstrip('\n').split('\t') for l in open(man,encoding='utf-8')]
ss=[];bad=[];img=[]
for c in rows:
    p=os.path.join(base,'pdf',c[3])
    pg=R.pdfplumber.open(p).pages[0]
    if not pg.chars: img.append((c[0],c[2])); continue
    head=R.n((pg.extract_text() or '').split('\n')[0])
    lk=re.sub(r'[\s　]|'+strip,'',c[0]).translate(Z); ml=LAB.match(lk)
    note=None
    try: s=R.build(p,kind)
    except SystemExit:
        save=R.HEAD; R.HEAD=re.compile(r'(令和|平成)(元|\d+)年度?第(\d+)回[^\n]{0,12}?(定例会|臨時会|臨会)')
        try: s=R.build(p,kind)
        finally: R.HEAD=save
        if not ml: bad.append((c[0],c[3],'見出しが読めずリンクの文字にも会期名が無い')); continue
        s['label']=ml.group(0); note=f'PDFの見出しは「{head}」。会期名は町のページのリンクの文字「{c[0]}」による'
    else:
        if ml and ml.group(0)!=s['label']:
            note=f'PDFの見出しは「{head}」、町のページのリンクの文字は「{c[0]}」で、会期名が食い違う。会期名は見出しによる'
    s['source']['url']=c[2]; s['source']['page_url']=c[1]
    if s['source']['sha256'] in old: s['source']['fetched_at']=old[s['source']['sha256']]
    if note: s['notes']=[note]
    s['_lk']=c[0]; ss.append(s)
from collections import Counter
cnt=Counter(s['label'] for s in ss)
for s in ss:
    if cnt[s['label']]>1:
        ml=LAB.match(re.sub(r'[\s　]|'+strip,'',s['_lk']).translate(Z))
        if ml and ml.group(0)!=s['label'] and cnt[ml.group(0)]==0:
            h=s['notes'][0].split('」')[0].split('「')[1]
            s['notes']=[f'PDFの見出しは「{h}」だが、同じ名前の会期が別にある（3月の会期）。会期名は町のページのリンクの文字「{s["_lk"]}」による']
            s['label']=ml.group(0)
for s in ss:
    del s['_lk']
    c2=Counter(i['no'] for i in s['items']); d2=[k for k,v in c2.items() if v>1]
    if d2: s.setdefault('notes',[]).append('資料に同じ議案番号（'+'・'.join(d2)+'）の行が2つある。資料のまま取り込んだ')
cnt=Counter(s['label'] for s in ss)
json.dump(ss,open(out,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('ok',len(ss),'items',sum(len(s['items']) for s in ss),'bad',len(bad),'image',len(img),'dup',[k for k,v in cnt.items() if v>1])
for b in bad: print('BAD',*b)
for b in img: print('IMAGE',*b)
for s in ss:
    if s.get('notes'): print('NOTE',s['label'],'|',s['notes'][0])
    e=[i for i in s['items'] if not i['result_orig'] or not i['title']]
    if not s['items'] or e: print('CHK',s['label'],len(s['items']),len(e))
