"""本巣市議会だより「議案および審議結果等」の賛否表（○×は図形描画）。賛否が分かれた議案のみ議員別。
記号の判別: ○=同位置に2曲線(5点) / ×=1曲線(13点) / ／=1曲線(5点,やや大) / 無し=－(欠席等)。
使い方: python3 -I motosu.py <出力json> <pdf> <発行号>  ※全ページを走査し 表のあるページごとに会期として取り込む"""
import sys,re,json,hashlib,os,collections,pdfplumber
Z=str.maketrans('０１２３４５６７８９','0123456789')
def table_on(p):
    ks=[k for k in p.curves if k['x0']>0]
    ws=p.extract_words()
    return [w for w in ws if w['text']=='議員名（議席番号順）']
def run_page(p,hdr):
    ws=p.extract_words()
    y0=hdr['top']-14
    # 列: 議員名の縦書き文字
    top0=hdr['bottom']+25
    kk=[k for k in p.curves if k['top']>top0-30 and k['x0']>hdr['x1']-20]
    sx=min(k['x0'] for k in kk)
    cx=sorted({round(k['x0']) for k in kk if k['top']<top0+40 and k['top']>top0-5})
    # 近接列(±3)を統合
    cl=[]
    for x in cx:
        if cl and x-cl[-1][-1]<=4: cl[-1].append(x)
        else: cl.append([x])
    colx=[sum(g)/len(g) for g in cl]
    names=[]
    for cxv in colx:
        cs=sorted([c for c in p.chars if abs(c['x0']-cxv)<=5 and y0<c['top']<top0-8 and c['text'].strip()],key=lambda c:c['top'])
        names.append(''.join(c['text'] for c in cs))
    n=len(colx)
    # 記号
    xmin=min(colx)-6
    top=hdr['bottom']+25
    ks=[k for k in p.curves if k['x0']>=xmin and k['top']>top-30]
    # 表の下端: 「（全会一致」
    ends=[w['top'] for w in ws if w['text'].startswith('（全会一致') and w['top']>top]
    bot=min(ends) if ends else p.height
    ks=[k for k in ks if k['top']<bot]
    rows=collections.defaultdict(list)
    for k in ks:
        rows[round(k['top']/9)].append(k)
    # 行をy順にまとめ、列に割付
    ylist=sorted({round(k['top']) for k in ks})
    rr=[]
    for y in ylist:
        if rr and y-rr[-1]<8: continue
        rr.append(y)
    items=[]
    for y in rr:
        cells={}
        for k in ks:
            if abs(k['top']-y)<8:
                ci=min(range(n),key=lambda i:abs(colx[i]-k['x0']))
                cells.setdefault(ci,[]).append(k)
        votes={}
        for i in range(n):
            c=cells.get(i)
            if not c: o,s='－','欠席等'
            elif len(c)>=2: o,s='○','賛成'
            elif len(c[0]['pts'])>=10: o,s='×','反対'
            else: o,s='／','議長'
            votes[str(i)]={'orig':o,'std':s}
        # 件名・結果
        band=[w for w in ws if y-6<=(w['top']+w['bottom'])/2<y+14 and w['x1']<xmin+2]
        band=sorted(band,key=lambda w:w['x0'])
        txt=''.join(w['text'] for w in band)
        m=re.search(r'(議案第[０-９0-9]+号|発議第[０-９0-9]+号|請願第?[０-９0-9]+号|陳情第?[０-９0-9]+号|認定第[０-９0-9]+号|諮問第[０-９0-9]+号)',txt)
        no=m.group(1).translate(Z) if m else None
        res=re.search(r'(可決|否決|同意|承認|認定|採択|不採択|撤回|継続審査)',txt)
        title=txt[m.end():] if m else txt
        if res: title=title[:title.rfind(res.group(1))] if title.rfind(res.group(1))>0 else title
        title=re.sub(r'^(予|総|文|産|建|民|[A-Z])+(?=\S)','',title) if False else title
        cnt={}
        for v in votes.values(): cnt[v['std']]=cnt.get(v['std'],0)+1
        items.append({'no':no,'title':title,'result_orig':res.group(1) if res else None,'counts':cnt,'votes':votes,'check':None if (no and res) else 'no/result not parsed'})
    return names,items
def session_label(p,hdr):
    ws=[w for w in p.extract_words() if abs(w['top']-hdr['top'])<45 and w['x0']>hdr['x0']-300 and w['top']<hdr['top']+2]
    t=''.join(w['text'] for w in sorted(ws,key=lambda w:(round(w['top']/4),w['x0'])))
    m=re.search(r'(令和|平成)\s*(\d+)年第(\d+)回(定例会|臨時会)',t.translate(Z))
    return m.group(0) if m else None
if __name__=='__main__':
    path=sys.argv[2];issue=sys.argv[3]
    sha=hashlib.sha256(open(path,'rb').read()).hexdigest()
    sess=[];seen=[]
    with pdfplumber.open(path) as pdf:
        for pi,p in enumerate(pdf.pages):
            for h in table_on(p):
                names,items=run_page(p,h)
                if any(x['names']==names and x['sig']==[(i['no'],i['title']) for i in items] for x in seen): continue
                seen.append({'names':names,'sig':[(i['no'],i['title']) for i in items]})
                sess.append({'label':(session_label(p,h) or '')+f'（議会だより第{issue}号）','page':pi+1,'source':{'file':os.path.basename(path),'format':'text-pdf-vector','sha256':sha,'page':pi+1},'members':[{'seat':i,'name':x} for i,x in enumerate(names)],'items':items})
    json.dump(sess,open(sys.argv[1],'w'),ensure_ascii=False,indent=1)
    for s in sess: print(s['page'],len(s['members']),[m['name'] for m in s['members']],[(i['no'],i['result_orig'],i['counts'],i['title'][:20]) for i in s['items']])
