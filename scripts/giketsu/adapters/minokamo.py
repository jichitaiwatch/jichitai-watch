"""美濃加茂市議会「提出議案・議決結果」PDF（議決年月日・結果・議員別 ○× ―）。
凡例: ○賛成 ×反対 ―議長（採決に加わらない）。会期名は原文（令和N年第M回定例会/臨時会）。
使い方: python3 -I minokamo.py <出力json> <pdf>.. （文字層のないPDFは skip して標準出力に列挙）"""
import sys,re,json,hashlib,os,pdfplumber
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import extract_generic_symbol_table as g
SYM={'〇':'賛成','○':'賛成','×':'反対','―':'議長','－':'議長','ー':'議長','欠':'欠席','退':'退席','除':'除斥','棄':'棄権'}
Z=str.maketrans('０１２３４５６７８９','0123456789')
NO=re.compile(r'((?:発議|議|報|請|承|認|諮問|諮|同意|発委|陳|選)[第]?[０-９0-9]+号|請願第?[０-９0-9]+号)')
DATE=re.compile(r'(令和|R)\s*[０-９0-9]+年\s*[０-９0-9]+月\s*[０-９0-9]+日|[令R]\s*[０-９0-9]+\.[０-９0-9]+\.[０-９0-9]+')
RESW=re.compile(r'((?:原案|修正)?(?:可決|否決|承認|同意|不同意|不採択|採択|不認定|認定|許可|報告|撤回|閉会中継続審査|継続審査|適任|異議なし))(（[^）]*）)?')
HDR=re.compile(r'議案番号|議案名|議決年月日|結果')
def seatrow(p):
    ws=p.extract_words()
    cand={}
    for w in ws:
        if re.fullmatch(r'\d{1,2}',w['text']): cand.setdefault(round(w['top']/3),[]).append(w)
    best=None
    for k,v in cand.items():
        v=sorted(v,key=lambda w:w['x0'])
        if len(v)>=8 and [int(w['text']) for w in v][:5]==[1,2,3,4,5]:
            best=v;break
    return best
def label(pdf):
    t=''.join((p.extract_text() or '')[:300] for p in pdf.pages[:1]).translate(Z)
    m=re.search(r'令和(\d+)年.{0,6}?(?:議会)?第(\d+)回(定例会|臨時会)',t)
    return f'令和{m.group(1)}年第{m.group(2)}回{m.group(3)}' if m else None
def run(path):
    pdf=pdfplumber.open(path);items=[];names=None;seats=None
    for p in pdf.pages:
        sr=seatrow(p)
        if not sr: continue
        cfg={'min_x':sr[0]['x0']-8,'name_top':sr[0]['bottom']-1,'name_window':800,'min_sym':8}
        r=g.parse_page(p,cfg)
        if not r: continue
        cols,nm,its=r
        ws=p.extract_words()
        xd=[w['x0'] for w in ws if w['text'].startswith('議決年月日')]
        xd=xd[0] if xd else None
        xr=[w['x0'] for w in ws if w['text'] in('結果','結') and xd and w['x0']>xd]
        xr=min(xr) if xr else None
        if names is None or len(''.join(nm))>len(''.join(names)): names=nm
        for it in its:
            dl=[c for c in it['lchars'] if abs(c[0]-it['top'])<3.5]
            ol=sorted([c for c in it['lchars'] if abs(c[0]-it['top'])>=3.5],key=lambda c:(round(c[0]/3),c[1]))
            dl=sorted(dl,key=lambda c:c[1])
            if xd and xr:
                left_s=''.join(c[2] for c in dl if c[1]<xd-12).translate(Z)
                date_s=''.join(c[2] for c in dl if xd-12<=c[1]<xr-12).translate(Z)
                res_s=''.join(c[2] for c in dl if c[1]>=xr-12).translate(Z)
            else:
                left_s=''.join(c[2] for c in dl).translate(Z);date_s=left_s;res_s=left_s
            m=NO.match(left_s) or NO.search(left_s);no=m.group(1) if m else None
            d=DATE.search(date_s);date=d.group(0) if d else None
            rs=RESW.search(res_s);res=rs.group(1) if rs else None;rnote=rs.group(2) if rs and rs.group(2) else None
            ds=left_s.replace(no,'',1) if no else left_s
            if not (xd and xr):
                ds=DATE.sub('',ds);ds=RESW.sub('',ds,count=1)
            above=''.join(c[2] for c in ol if c[0]<it['top']-3.5);below=''.join(c[2] for c in ol if c[0]>it['top']+3.5)
            title=HDR.sub('',(above+ds+below).translate(Z))
            votes={str(i):{'orig':c,'std':SYM.get(c)} for i,c in it['votes'].items()}
            cnt={}
            for x in votes.values(): cnt[x['std']]=cnt.get(x['std'],0)+1
            chk=None
            if res and re.search('可決|承認|同意|採択|認定',res) and not re.search('不',res) and cnt.get('反対',0)>=cnt.get('賛成',0): chk='議決結果と賛否内訳が一致しない'
            if res and re.search('否決|不採択|不承認|不同意',res) and cnt.get('賛成',0)>cnt.get('反対',0): chk='議決結果と賛否内訳が一致しない'
            items.append({'no':no,'title':title,'result_orig':res,'result_raw':(res_s.strip() or None),'result_note':rnote,'date_orig':date,'counts':cnt,'votes':votes,'check':chk,'note':None if cnt.get('議長',0)==1 else f"議長の記号が{cnt.get('議長',0)}個"})
    if names is None: return None
    return {'label':label(pdf),'source':{'file':os.path.basename(path),'format':'text-pdf-table','sha256':hashlib.sha256(open(path,'rb').read()).hexdigest()},'members':[{'seat':i+1,'name':n} for i,n in enumerate(names)],'items':items}
if __name__=='__main__':
    out=sys.argv[1];ss=[];skip=[]
    for f in sys.argv[2:]:
        r=run(f)
        (ss.append(r) if r else skip.append(os.path.basename(f)))
    json.dump({'council':'美濃加茂市議会','sessions':ss},open(out,'w'),ensure_ascii=False,indent=1)
    for s in ss: print(s['label'],s['source']['file'],len(s['members']),len(s['items']),'check',sum(1 for i in s['items'] if i['check']),'nores',sum(1 for i in s['items'] if not i['result_orig']),'nono',sum(1 for i in s['items'] if not i['no']),'nodate',sum(1 for i in s['items'] if not i['date_orig']))
    print('skip',skip)
