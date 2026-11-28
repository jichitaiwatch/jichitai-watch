"""汎用: 文字PDFの「議員が列・議案が行」の賛否表を座標から読む。議会ごとの差は cfg で吸収。
cfg: min_x=記号列の左端(これより左の文字は議案名側), lead_cols=議員でない先頭列の数(審議結果など),
     name_window=見出し(議員名)の探索幅pt, sym=記号の集合, 凡例は呼び出し側で SYMMAP により統一語へ。
D-25: 読めない所は推定で埋めず None。"""
import pdfplumber,sys,re,json,collections
BASE='○〇×●－―ー-欠退除棄議'
def lines(chars,tol=3):
    out=[]
    for c in sorted(chars,key=lambda c:(c['top'],c['x0'])):
        if out and abs(out[-1][0]-c['top'])<tol: out[-1][1].append(c)
        else: out.append([c['top'],[c]])
    return out
def cx(c): return (c['x0']+c['x1'])/2
def parse_page(p,cfg):
    min_x=cfg.get('min_x',0);sym=set(cfg.get('sym',BASE)+cfg.get('result_sym',''));win=cfg.get('name_window',90)
    ch=[c for c in p.chars if c['text'].strip()]
    rows=[]
    for top,cs in lines(ch):
        s=[c for c in cs if c['text'] in sym and cx(c)>=min_x]
        if len(s)>=cfg.get('min_sym',8) and top>=cfg.get('min_top',0): rows.append((top,s))
    if not rows: return None
    xs=sorted(cx(c) for _,s in rows for c in s)
    cl=[]
    for x in xs:
        if cl and x-cl[-1][-1]<4: cl[-1].append(x)
        else: cl.append([x])
    cols=[sum(c)/len(c) for c in cl if len(c)>=(1 if len(rows)<4 else max(2,len(rows)//4))]
    if not cols: return None
    first=rows[0][0]
    names=[]
    for x in cols:
        cs=[c for c in ch if first-win<=c['top']<first-2 and abs(cx(c)-x)<4 and c['top']>cfg.get('name_top',0)]
        names.append(''.join(c['text'] for c in sorted(cs,key=lambda c:c['top'])))
    bounds=[r[0] for r in rows]
    items=[]
    for k,(top,s) in enumerate(rows):
        lo=(bounds[k-1]+top)/2 if k else top-14
        hi=(top+bounds[k+1])/2 if k+1<len(rows) else top+16
        v={}
        for c in s:
            i=min(range(len(cols)),key=lambda j:abs(cols[j]-cx(c)))
            if abs(cols[i]-cx(c))<5: v[i]=c['text']
        left=[c for c in ch if cx(c)<min_x-1 and lo<=c['top']<hi]
        text=''.join(c['text'] for _,cs in lines(left) for c in sorted(cs,key=lambda c:c['x0']))
        items.append({'left':text,'lchars':[(c['top'],c['x0'],c['text']) for c in left],'top':top,'votes':v})
    return cols,names,items
if __name__=='__main__':
    pdf=pdfplumber.open(sys.argv[1]);cfg=json.loads(sys.argv[2]) if len(sys.argv)>2 else {}
    for pi,p in enumerate(pdf.pages):
        r=parse_page(p,cfg)
        if not r: print('p',pi,'表なし');continue
        cols,names,items=r
        print('p',pi,'列',len(cols),'行',len(items),'名',names)
        for it in items[:3]: print('  ',it['left'][:50],''.join(it['votes'].get(i,'.') for i in range(len(cols))))
