"""岐南町議会だより「定例会結果」（賛成＝〇 反対＝● 議長は-）。議会だより1号分（1会期）。
使い方: python3 -I ginan.py <出力json> <pdf> <ページ(1始まり)> <会期名>"""
import sys,re,json,hashlib,os,pdfplumber
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import cells
Z=str.maketrans('０１２３４５６７８９','0123456789')
SY={'〇':'賛成','○':'賛成','●':'反対','×':'反対','-':'議長','－':'議長','ー':'議長'}
def run(path,pg,label,bbox=None,mode='words'):
    """mode='words'：語の位置で件名を読む（表の枠で範囲を切る）。mode='cells'：表の列の境界と文字単位の行で読む（cells.py）"""
    p=pdfplumber.open(path).pages[pg-1]
    if bbox: p=p.crop(bbox)             # 見開きの片側（表のある側）だけを読む
    ws=p.extract_words()
    rows={}
    for w in ws: rows.setdefault(round(w['top']/4),[]).append(w)
    items=[];xs=None
    cand=[w for w in ws if w['text'] in SY and w['top']>60]
    # 表の左端: 記号が最も多い行の最小x
    rr={}
    for w in cand: rr.setdefault(round(w['top']/4),[]).append(w)
    big=[v for v in rr.values() if len(v)>=8]
    XL=None
    if big:
        xs_all=sorted(w['x0'] for v in big for w in v)
        # 最頻の最小x（行頭記号）
        XL=min(min(w['x0'] for w in v) for v in big)-2
    for k,v in sorted(rows.items()):
        v=sorted(v,key=lambda w:w['x0']);sy=[w for w in v if w['text'] in SY and (XL is None or w['x0']>=XL)]
        if len(sy)<8: continue
        if xs is None: xs=[w['x0'] for w in sy]
        left=[w for w in v if w['x0']<xs[0]-40];res=[w for w in v if xs[0]-40<=w['x0']<xs[0]-8]
        items.append({'y':v[0]['top'],'yc':sum(w['top'] for w in sy)/len(sy),'sym':[w['text'] for w in sy],'res':''.join(w['text'] for w in res),'left':left})
    # 件名の範囲は、記号の表を囲む罫線の枠（find_tables）の左端より右だけ。
    # 2026-11-28 修正：枠を見ないと、見開きの隣の欄（質疑応答など）の文字を件名に混ぜていた（第62号など）。
    XMIN=None
    for tb in p.find_tables():
        x0,top,x1,bottom=tb.bbox
        if x0-2<=xs[0]<=x1 and top-30<=items[0]['yc']<=bottom: XMIN=x0-2;break
    if XMIN is not None:
        for it in items: it['left']=[w for w in it['left'] if w['x0']>=XMIN]
    # 件名: x<340 の語を最寄りの議案行へ
    used=set()
    for it in items: used|={id(w) for w in it['left']}
    for w in ws:
        if w['x1']>xs[0]-40 or w['x0']<xs[0]-420 or w['top']<items[0]['yc']-25 or id(w) in used: continue
        if XMIN is not None and w['x0']<XMIN: continue
        yc=(w['top']+w['bottom'])/2;j=min(range(len(items)),key=lambda j:abs(items[j]['yc']-yc))
        if abs(items[j]['yc']-yc)<=22: items[j]['left'].append(w)
    names=[]
    for x in xs:
        cs=sorted([c for c in p.chars if abs(c['x0']-x)<8 and c['top']<items[0]['yc']-14 and c['top']>items[0]['yc']-95],key=lambda c:c['top'])
        names.append(''.join(c['text'] for c in cs).replace('\u3000',''))
    # 2026-11-28：罫線の表があれば、列の境界で番号の列・件名の列を分け、文字単位で行をまとめて読む（cells.py）
    TT=None
    tb=cells.table_for(p,xs[0],items[0]['yc'])
    if tb:
        ed=[e for e in cells.col_edges(tb) if e<=xs[0]-1]
        spans=[(ed[i],ed[i+1]) for i in range(len(ed)-1)]
        if len(spans)>=2:
            res_span=spans[-1]                      # 記号のすぐ左＝議決結果の列
            tspan=max(spans[:-1],key=lambda s:s[1]-s[0])   # 最も広い列＝件名
            nspan=(spans[0][0],tspan[0])            # 件名より左＝番号の列
            y0=min(it['yc'] for it in items)-30;y1=max(it['yc'] for it in items)+30
            cen=[it['yc'] for it in items]
            T=cells.assign(cells.lines(p,tspan[0],tspan[1],y0,y1),cen)
            N=cells.assign(cells.lines(p,nspan[0],nspan[1],y0,y1),cen)
            if mode=='cells': TT=(T,N)
    out=[]
    for k,it in enumerate(items):
        ws_=sorted(it['left'],key=lambda w:(round(w['top']/6),w['x0']))
        txt=''.join(w['text'] for w in ws_)
        if TT: txt=''.join(TT[1].get(k,[]))+''.join(TT[0].get(k,[]))
        t=txt.translate(Z);m=re.search(r'(決議案|承認|議案|同意|報告|諮問|認定|選|請願|発議)第(\d+)号',t)
        no=m.group(0) if m else ''
        if not m:   # 番号の列が縦書き・結合セルで「21号議案第」の順に読めた場合
            m=re.search(r'(\d+)号(承認|議案|同意|報告|諮問|認定|選|請願|発議)第',t)
            if m: no=f'{m.group(2)}第{m.group(1)}号'
        title=(txt[:m.start()]+txt[m.end():]) if m else txt
        title=title.replace('【追加議案】','').strip()
        votes={str(i):{'orig':s,'std':SY[s]} for i,s in enumerate(it['sym'])}
        cnt={}
        for v in votes.values(): cnt[v['std']]=cnt.get(v['std'],0)+1
        out.append({'no':no,'title':title,'result_orig':it['res'],'counts':cnt,'votes':votes,'check':None})
    return {'label':label,'source':{'file':os.path.basename(path),'format':'text-pdf-table','sha256':hashlib.sha256(open(path,'rb').read()).hexdigest(),'kind':'議会だより「定例会結果」'},'members':[{'seat':i+1,'name':n} for i,n in enumerate(names)],'items':out}
if __name__=='__main__':
    s=run(sys.argv[2],int(sys.argv[3]),sys.argv[4]);json.dump(s,open(sys.argv[1],'w'),ensure_ascii=False,indent=1)
    print([m['name'] for m in s['members']])
    for i in s['items']: print(i['no'],'|',i['title'][:40],'|',i['result_orig'],i['counts'])
