"""富加町議会だより「審議の結果」表（議案行×議員列。○賛成 ×反対 除)除斥。議長は結合マス「議長」）を読む。
見開きPDFの文字層はページ外(x<0)にも及ぶため、ページ枠で切る。凡例「○賛成」を含むページだけを表として扱う。
使い方: python3 -I tomika_old.py <出力json> <pdf>..   (1PDFに複数会期があれば会期ごとに分ける)"""
import sys,re,json,hashlib,os,collections,pdfplumber
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import extract_generic_symbol_table as g
Z=str.maketrans('０１２３４５６７８９','0123456789')
NO=re.compile(r'(承認|議案|発議|報告|同意|請願|陳情|諮問)第(\d+)号')
SY={'○':'賛成','〇':'賛成','×':'反対','除':'除斥','欠':'欠席','棄':'棄権'}
def page_tables(p):
    q=p.crop((max(0,p.bbox[0]),0,p.bbox[2],p.bbox[3]))
    t=(q.extract_text() or '')
    if '○賛成' not in t.replace(' ',''): return None
    r=g.parse_page(q,{'min_x':330,'sym':'○×除','min_sym':5})
    return q,t,r
def run(path):
    pdf=pdfplumber.open(path);sha=hashlib.sha256(open(path,'rb').read()).hexdigest();out=[]
    for pi,p in enumerate(pdf.pages):
        pt=page_tables(p)
        if not pt: continue
        q,t,r=pt
        if not r: continue
        cols,names,items=r
        ch=[c for c in q.chars if c['text'].strip()]
        pitch=sorted(b-a for a,b in zip(cols,cols[1:]))[len(cols)//2] if len(cols)>1 else 20
        # 見出し: 8名（記号列7＋結合マス「議長」列1）
        first=items[0]['top']
        ht=[m['top'] for m in q.search(r'富加町議会\s*(定例会|臨時会)')]
        hd=[c for c in ch if not any(abs(c['top']-y)<6 for y in ht) and first-95<=c['top']<first-2 and c['x0']>cols[0]-pitch*1.6 and c['x1']<q.bbox[2]]
        xs=sorted({round(g.cx(c)) for c in hd});grp=[]
        for x in xs:
            if grp and x-grp[-1][-1]<pitch*0.6: grp[-1].append(x)
            else: grp.append([x])
        hx=[sum(a)/len(a) for a in grp]
        names8=[''.join(c['text'] for c in sorted([c for c in hd if abs(g.cx(c)-x)<pitch*0.45],key=lambda c:c['top'])) for x in hx]
        res_x=[c['x0'] for c in ch if c['text']=='結' and first-95<=c['top']<first-2]
        cnt_x=[c['x0'] for c in ch if c['text']=='賛' and first-95<=c['top']<first-2]
        lab=re.findall(r'令和([0-9０-９元]+)年第([0-9０-９]+)回富加町議会(定例会|臨時会)',t.translate(Z))
        out.append({'page':pi+1,'cols':cols,'names8':names8,'hx':hx,'label':lab,'res_x':res_x,'cnt_x':cnt_x,'items':items,'sha':sha,'ch':ch})
    return out
if __name__=='__main__':
    for f in sys.argv[2:]:
        for t in run(f): print(os.path.basename(f)[:14],t['page'],t['label'],t['names8'],len(t['items']),t['res_x'][:1],t['cnt_x'][:1])

def build(path):
    res=[];base=os.path.basename(path)
    for t in run(path):
        cols=t['cols'];ch=t['ch'];items=t['items']
        pitch=sorted(b-a for a,b in zip(cols,cols[1:]))[len(cols)//2]
        pairs=[(x,n) for x,n in zip(t['hx'],t['names8'])]
        pairs=[(x,re.sub(r'議$','',n)) for x,n in pairs if n not in('賛成','反対','賛','反')]
        # 記号列に対応しない見出し=結合マス列（議長など）
        symcol={}
        for j,cx_ in enumerate(cols):
            k=min(range(len(pairs)),key=lambda k:abs(pairs[k][0]-cx_))
            if abs(pairs[k][0]-cx_)<pitch*0.6: symcol[j]=k
        mcol=[k for k in range(len(pairs)) if k not in symcol.values()]
        members=[{'seat':k+1,'name':n} for k,(x,n) in enumerate(pairs)]
        # 結合マス語
        merged={}
        for c in ch:
            if c['text'] in('議','欠','棄','退','除') and c['top']>items[0]['top']-4 and abs(g.cx(c)-0)>=0:
                for k in mcol:
                    if abs(g.cx(c)-pairs[k][0])<pitch*0.6 and c['top']>items[0]['top']-4: merged[k]={'議':'議長','欠':'欠席','棄':'棄権','退':'退席','除':'除斥'}[c['text']]
        heads=sorted([(c['top'],c) for c in ch],key=lambda x:x[0])
        txt=collections.defaultdict(list)
        # 見出し（会期名）の位置
        q2=pdfplumber.open(path).pages[t['page']-1];q2=q2.crop((max(0,q2.bbox[0]),0,q2.bbox[2],q2.bbox[3]))
        hs=[]
        for mm in q2.search(r'富加町議会\s*(定例会|臨時会)'):
            kind='定例会' if '定例' in mm['text'] else '臨時会'
            def near(rx):
                for x in q2.search(rx):
                    if abs(x['top']-mm['top'])<=4 and x['x0']<mm['x0']+2: return x['text'].translate(Z)
            n=near(r'第\s*[0-9０-９]+\s*回');y=near(r'令和\s*[0-9０-９元]+\s*年')
            mn=re.search(r'(\d+)',(n or '').replace(' ',''));my=re.search(r'令和([0-9元]+)',(y or '').replace(' ',''))
            if mn and my: hs.append((mm['top'],f'令和{my.group(1)}年第{mn.group(1)}回{kind}'))
        hs.sort()
        ev=sorted({round(e['x0']) for e in q2.edges if e['orientation']=='v' and (e['bottom']-e['top'])>35 and 30<e['x0']<cols[0]-3})
        hx_=[c['x0'] for c in ch if c['text']=='賛' and tops0-95<=c['top']<tops0-2] if False else []
        yesx=t['cnt_x'][0] if t['cnt_x'] else (ev[-1] if ev else 413)
        e3=max([x for x in ev if x<=yesx+1] or [yesx]);e2=max([x for x in ev if x<e3-25] or [e3-45])
        e1=min([x for x in ev if e2-300<x<e2-100 and x>95] or [100])
        E=[ev[0] if ev else 43,e1,e2,e3]
        stacked=not any(95<x<330 for x in ev)
        if stacked and t['res_x'] and t['cnt_x']:
            E=[0,0,t['res_x'][0]-4,t['cnt_x'][0]-3]
        ht2=[m['top'] for m in q2.search(r'富加町議会\s*(定例会|臨時会)')]
        hz=[(y-5,y+5) for y in ht2]+[(c['top']-3,c['top']+36) for c in ch if c['text']=='結' and t['res_x'] and abs(c['x0']-t['res_x'][0])<8]
        tops=[it['top'] for it in items];outitems=[]
        for k,it in enumerate(items):
            lo=(tops[k-1]+tops[k])/2 if k else tops[k]-14;hi=(tops[k]+tops[k+1])/2 if k+1<len(tops) else tops[k]+16
            band=[c for c in ch if lo<=c['top']<hi and c['x0']<cols[0]-pitch*0.6 and not any(a<=c['top']<=b for a,b in hz)]
            def part(f): 
                cs=[c for c in band if f(c['x0'])];return ''.join(c['text'] for _,l in g.lines(cs,2.5) for c in sorted(l,key=lambda c:c['x0']))
            if stacked and t['res_x'] and t['cnt_x']:
                rx=t['res_x'][0]-25;nx=E[0]+60 if False else None
                lx=min([c['x0'] for c in band if c['x0']>45] or [100])
                def jn2(cs): return ''.join(c['text'] for _,l in g.lines(cs,2.5) for c in sorted(l,key=lambda c:c['x0']))
                no=jn2([c for c in band if c['x0']<105]).translate(Z).replace(' ','')
                mm=re.search(r'((?:議案|承認|同意|諮問|報告|請願|陳情|発議|議発|選挙)第\d+号)',no);no=mm.group(1) if mm else no
                title=jn2([c for c in band if 105<=c['x0']<rx]).replace(' ','')
                result=jn2([c for c in band if rx<=c['x0']<E[3]]).replace(' ','')
                cn=part(lambda x:x>=E[3]).translate(Z)
            else:
                no=part(lambda x:x<E[1]).translate(Z);title=part(lambda x:E[1]<=x<E[2]);result=part(lambda x:E[2]<=x<E[3]);cn=part(lambda x:E[3]<=x).translate(Z)
            result=re.split(r'[○×]',result)[0].strip()
            m=NO.search(no.replace(' ',''))
            nums=re.findall(r'\d',cn);py=int(nums[0]) if len(nums)>0 else None;pn=int(nums[1]) if len(nums)>1 else None
            votes={}
            for j,sym in it['votes'].items():
                votes[str(symcol[j])]={'orig':sym,'std':SY.get(sym)}
            for k2 in mcol:
                if k2 in merged: votes[str(k2)]={'orig':'(結合マス)'+merged[k2],'std':merged[k2]}
            cnt=collections.Counter((v['std'] or '?') for v in votes.values())
            chk=[]
            if py is not None and py!=cnt.get('賛成',0): chk.append(f'賛成数 印字{py}≠記号{cnt.get("賛成",0)}')
            if pn is not None and pn!=cnt.get('反対',0): chk.append(f'反対数 印字{pn}≠記号{cnt.get("反対",0)}')
            if py is None: chk.append('印字数を読み取れず')
            lab=[l for tp,l in hs if tp<=tops[k]+2];lab=lab[-1] if lab else None
            outitems.append({'no':(m.group(1)+'第'+m.group(2)+'号') if m else no,'title':title,'result_orig':result,'printed_yes':py,'printed_no':pn,'counts':dict(cnt),'votes':votes,'check':'; '.join(chk) or None,'_label':lab})
        res.append({'page':t['page'],'file':base,'sha256':t['sha'],'members':members,'items':outitems,'heads':hs})
    return res
if __name__=='__main__' and len(sys.argv)>2 and os.environ.get('BUILD'):
    allr=[]
    for f in sys.argv[2:]:
        try: allr+=build(f)
        except Exception as e: print('ERR',os.path.basename(f)[:20],repr(e)[:100])
    json.dump(allr,open(sys.argv[1],'w'),ensure_ascii=False,indent=1)
