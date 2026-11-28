"""八百津町 議会だより（文字層あり・縦書き氏名・行ごとに記号10個）の「議案等の審議結果」表を読む。
使い方: python3 -I yaotsu_old.py <out.json> <pdf> <ページ(1始まり)> <年(西暦)>
会期見出し「N月定例会／N月臨時会 議案等の審議結果」ごとに区切る。氏名は見出し直下の縦書き文字列。"""
import sys,re,json,hashlib,os,collections,pdfplumber
Z=str.maketrans('０１２３４５６７８９','0123456789')
SYM={'○':'賛成','〇':'賛成','×':'反対','✕':'反対','−':'議長','－':'議長','ー':'議長','-':'議長'}
RES=['原案可決','可決','否決','承認','同意','認定','採択','不採択','適任','適']
def run(path,pg):
    pdf=pdfplumber.open(path);p=pdf.pages[pg-1]
    ch=[c for c in p.chars if len(c['text'])==1 and c['text'].strip()]
    ls=collections.defaultdict(list)
    for c in ch: ls[round(c['top']/3)].append(c)
    lines={k*3:''.join(c['text'] for c in sorted(v,key=lambda c:c['x0'])) for k,v in ls.items()}
    heads=sorted([(t,re.search(r'(\d+)月(定例会|臨時会)',s.translate(Z))) for t,s in lines.items() if '議案等の審議結果' in s],key=lambda x:x[0])
    heads=[(t,m) for t,m in heads if m]
    srows=collections.defaultdict(list)
    for c in ch:
        if c['text'] in SYM and c['x0']>300: srows[round(c['top']/3)].append(c)
    rows=sorted([(k*3,sorted(v,key=lambda c:c['x0'])) for k,v in srows.items() if len(v)>=8],key=lambda x:x[0])
    out=[]
    for hi,(ht,m) in enumerate(heads):
        nxt=heads[hi+1][0] if hi+1<len(heads) else 9999
        rs=[r for r in rows if ht<r[0]<nxt]
        if not rs: continue
        n=len(rs[0][1]);xs=[c['x0'] for c in rs[0][1]];first=rs[0][0]
        hd=[c for c in ch if ht+20<c['top']<first-2 and c['x0']>xs[0]-8]
        cols=[]
        for x in xs:
            cs=sorted([c for c in hd if abs(c['x0']-x)<6],key=lambda c:c['top']);cols.append(''.join(c['text'] for c in cs))
        tops=[r[0] for r in rs];items=[]
        for k,(tp,sy) in enumerate(rs):
            lo=(tops[k-1]+tp)/2-4 if k else tp-14;hi2=(tp+tops[k+1])/2-4 if k+1<len(tops) else tp+16
            rb=[c for c in ch if lo<=c['top']<hi2 and xs[0]-30<=c['x0']<xs[0]-3 and abs(c['top']-tp)<5]
            rtxt=''.join(c['text'] for c in sorted(rb,key=lambda c:c['x0']))
            def J(cs):
                d=collections.defaultdict(list)
                for c in cs: d[round(c['top']/3)].append(c)
                return ''.join(''.join(c['text'] for c in sorted(v,key=lambda c:c['x0'])) for _,v in sorted(d.items()))
            allb=[c for c in ch if lo<=c['top']<hi2 and c['x0']<xs[0]-30]
            nol=J([c for c in allb if c['x0']<58]).translate(Z)
            mk=re.search(r'(議案|承認|同意|諮問|報告|請願|陳情|発議|議員提出議案)',nol);mn=re.search(r'第(\d+)号',nol)
            no=((mk.group(1) if mk else '')+('第'+mn.group(1)+'号' if mn else ''))
            title=J([c for c in allb if c['x0']>=58]).translate(Z).strip()
            res=next((r for r in RES if r in rtxt),None)
            votes={};cnt=collections.Counter()
            for j,c in enumerate(sy[:n]):
                s=SYM[c['text']];votes[str(j)]={'orig':c['text'],'std':s};cnt[s]+=1
            items.append({'no':no,'title':title.strip(),'result_orig':res,'counts':dict(cnt),'votes':votes,'check':(None if len(sy)==n else f'記号数{len(sy)}≠{n}') or (None if res else '結果欄を読めず')})
        out.append({'month':int(m.group(1)),'kind':m.group(2),'names':cols,'items':items,'page':pg,'sha':hashlib.sha256(open(path,'rb').read()).hexdigest(),'file':os.path.basename(path)})
    return out
if __name__=='__main__':
    R=run(sys.argv[2],int(sys.argv[3]));json.dump(R,open(sys.argv[1],'w'),ensure_ascii=False,indent=1)
    for r in R: print(r['month'],r['kind'],r['names'],len(r['items']),[(i['no'],i['title'][:15],i['result_orig'],i['check']) for i in r['items'][:3]])
