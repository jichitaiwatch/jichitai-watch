"""八百津町議会だより「議案の審議結果」新レイアウト（議員名が縦書き・列、行頭に◎結果、右端に斜線列あり）。
使い方: python3 -I yaotsu2.py <出力json> <pdf> <ページ番号(1始まり)> <会期名>
斜線（／）の列は凡例に説明がないため std=null（推定しない）。"""
import sys,re,json,hashlib,os,pdfplumber
Z=str.maketrans('０１２３４５６７８９','0123456789')
SY={'〇':'賛成','○':'賛成','✕':'反対','×':'反対','X':'反対','－':'議長','−':'議長','ー':'議長','―':'議長'}
def run(path,pg,label):
    p=pdfplumber.open(path).pages[pg-1]
    ch=p.chars
    res=sorted([c for c in ch if c['text'] in ('◎','✕','×') and 200<c['x0']<300 and c['top']>140],key=lambda c:c['top'])
    if not res: raise SystemExit('no rows')
    # 列x: 最初の行の記号。行ごと記号数が最多の行を基準に
    rows=[]
    for r in res:
        sy=sorted([c for c in ch if c['text'] in SY and abs(c['top']-r['top'])<4 and c['x0']>r['x0']+8],key=lambda c:c['x0'])
        rows.append(sy)
    base=max(rows,key=len);xs=[c['x0'] for c in base]
    step=(xs[-1]-xs[0])/(len(xs)-1)
    # 氏名は縦書き・字間に空白あり。記号の列x（基準行）ごとに、直近の氏名列を割り当てる
    top0=res[0]['top']
    hd=[c for c in ch if 100<c['top']<top0-3 and xs[0]-6<c['x0']<xs[-1]+step and c['text'].strip()]
    cols=[]
    for c in sorted(hd,key=lambda c:c['x0']):
        if cols and abs(c['x0']-cols[-1][0])<4: cols[-1][1].append(c)
        else: cols.append([c['x0'],[c]])
    cols=[(x,''.join(t['text'] for t in sorted(cs,key=lambda t:t['top']))) for x,cs in cols if len(cs)>=2]
    names=[];xcol=list(xs)
    for x in xs:
        n=min(cols,key=lambda c:abs(c[0]-x))
        names.append(n[1])
    seps=sorted(set(round(o['top']) for o in p.lines+p.rects if o['bottom']-o['top']<2 and 125<o['x0']<140 and o['x1']-o['x0']>100))
    items=[]
    for k,r in enumerate(res):
        lo=(res[k-1]['top']+r['top'])/2 if k else r['top']-20
        hi=(r['top']+res[k+1]['top'])/2 if k+1<len(res) else r['top']+20
        below=[y for y in seps if y>r['top']];above=[y for y in seps if y<r['top']]
        if below and above: lo=above[-1]-0.5;hi=below[0]+0.5
        elif below and k==0 and above==[]: hi=below[0]+0.5
        def band(x0,x1):
            cs=sorted([c for c in ch if x0<=c['x0']<x1 and lo<=c['top']<hi and c['text'].strip()],key=lambda c:c['top'])
            lines=[]
            for c in cs:
                if lines and c['top']-lines[-1][0]<4: lines[-1][1].append(c)
                else: lines.append([c['top'],[c]])
            return ''.join(t['text'] for _,l in lines for t in sorted(l,key=lambda t:t['x0']))
        no=band(r['x0']-200,r['x0']-152).translate(Z).replace('　','')
        title=re.sub(r'^議案名','',band(r['x0']-151,r['x0']-4))
        votes={}
        for i,x in enumerate(xcol):
            m=[c for c in rows[k] if abs(c['x0']-x)<step/2.2]
            if m: votes[str(i)]={'orig':m[0]['text'],'std':SY[m[0]['text']]}
            else: votes[str(i)]={'orig':'／','std':None}
        cnt={}
        for v in votes.values():
            if v['std']: cnt[v['std']]=cnt.get(v['std'],0)+1
        chk=None
        if len(rows[k])>len(xcol) or len(rows[k])<len(xcol)-1: chk='記号数と議員数が不一致'
        items.append({'no':no,'title':title,'result_orig':r['text'],'result':'可決等' if r['text']=='◎' else '否決等','counts':cnt,'votes':votes,'check':chk})
    return {'label':label,'source':{'file':os.path.basename(path),'format':'text-pdf-table','sha256':hashlib.sha256(open(path,'rb').read()).hexdigest(),'kind':'議会だより「議案の審議結果」','fetched_at':'2026-11-22','page':pg},'members':[{'seat':i+1,'name':n} for i,n in enumerate(names)],'items':items}
if __name__=='__main__':
    s=run(sys.argv[2],int(sys.argv[3]),sys.argv[4]);json.dump(s,open(sys.argv[1],'w'),ensure_ascii=False,indent=1)
    print(len(s['items']),[m['name'] for m in s['members']])
    for i in s['items']: print(i['no'],i['title'][:25],i['counts'],i['check'])
