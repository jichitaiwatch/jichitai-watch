"""川辺町議会報「賛否が分かれた議案」表（○賛成 ×反対、議員名は縦書き・議長列は記号なし）。
使い方: python3 -I kawabe.py <出力json> <号> <ページ番号(1始まり)> <pdf> [<号> <ページ> <pdf> ...]
表は賛否が分かれた議案のみ（他の議案は賛成7：反対0 等の件数のみ紙面にある）。"""
import sys,re,json,hashlib,os,pdfplumber
Z=str.maketrans('０１２３４５６７８９','0123456789')
def run(path,issue,pg):
    pdf=pdfplumber.open(path);p=pdf.pages[pg-1];ch=p.chars
    ws=p.extract_words()
    cc=[c for c in ch if c['text'].strip()];st=''.join(c['text'] for c in cc);k=st.find('賛否が分かれた議案')
    if k<0: return None
    top=cc[k+8]['bottom']
    sym=[c for c in ch if c['text'] in '○〇×' and c['top']>top+60]
    if not sym: return None
    first=min(c['top'] for c in sym)
    # 名簿: 記号行の上・表の見出し帯
    band=[c for c in ch if top+20<c['top']<first-8 and c['x0']>200 and c['text'].strip()]
    cols=[]
    for c in sorted(band,key=lambda c:c['x0']):
        if cols and abs(c['x0']-cols[-1][0])<6: cols[-1][1].append(c)
        else: cols.append([c['x0'],[c]])
    cols=[(x,''.join(t['text'] for t in sorted(cs,key=lambda t:t['top']))) for x,cs in cols]
    cols=[(x,n) for x,n in cols if len(n)>=3 and '議員名' not in n and '審議' not in n and '結果' not in n]
    # 議長列: 議→長 の縦文字
    chair=[c for c in ch if c['text']=='議' and first-5<c['top']<first+400 and c['x0']>200]
    rows={}
    for c in sym: rows.setdefault(round(c['top']/4),[]).append(c)
    ys=sorted(rows)
    ar=[(sum(c['top'] for c in rows[k])/len(rows[k]),sorted(rows[k],key=lambda c:c['x0'])) for k in ys if len(rows[k])>=5]
    # 行の結合（近い行は同一）
    items=[]
    xs=[x for x,_ in cols]
    for k,(y,r) in enumerate(ar):
        lo=(ar[k-1][0]+y)/2 if k else y-18
        hi=(y+ar[k+1][0])/2 if k+1<len(ar) else y+22
        def tx(x0,x1):
            cs=sorted([c for c in ch if x0<=c['x0']<x1 and lo<=c['top']<hi and c['text'].strip()],key=lambda c:c['top'])
            ls=[]
            for c in cs:
                if ls and c['top']-ls[-1][0]<4: ls[-1][1].append(c)
                else: ls.append([c['top'],[c]])
            return ''.join(t['text'] for _,l in ls for t in sorted(l,key=lambda t:t['x0']))
        title=tx(0,min(xs)-8);res=tx(max(xs)+20,2000)
        title=re.sub(r'^件名','',title)
        res=re.sub(r'結果$','',res)
        votes={};cnt={}
        for i,x in enumerate(xs):
            m=[c for c in r if abs(c['x0']-x)<8]
            if m:
                o='○' if m[0]['text'] in '○〇' else '×'
                s='賛成' if o=='○' else '反対'
                votes[str(i+1)]={'orig':m[0]['text'],'std':s};cnt[s]=cnt.get(s,0)+1
            else: votes[str(i+1)]={'orig':'','std':None}
        none=[k for k,v in votes.items() if v['std'] is None]
        chk=None
        if len(none)==1: v=votes[none[0]];v['orig']='議長';v['std']='議長';cnt['議長']=1
        elif none: chk='記号のない列が複数'
        items.append({'no':None,'title':title,'result_orig':res,'counts':cnt,'votes':votes,'check':chk})
    return {'issue':issue,'members':[{'seat':i+1,'name':n} for i,(x,n) in enumerate(cols)],'items':items,'page':pg}
if __name__=='__main__':
    out=[];a=sys.argv[2:]
    for i in range(0,len(a),3):
        s=run(a[i+2],int(a[i]),int(a[i+1]))
        print(a[i],a[i+1],s and ([m['name'] for m in s['members']],[(it['title'][:20],it['result_orig'],it['counts'],it['check']) for it in s['items']]))
        if s: s['file']=os.path.basename(a[i+2]);s['sha256']=hashlib.sha256(open(a[i+2],'rb').read()).hexdigest();out.append(s)
    json.dump(out,open(sys.argv[1],'w'),ensure_ascii=False,indent=1)
