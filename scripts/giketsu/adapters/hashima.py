"""羽島市議会。「本会議に提出された事件及び審議結果」PDFの
2表（審議結果一覧／議案の賛否一覧）を読む。凡例: 〇賛成 ●反対 議=議長 欠 棄 除、審議結果 ◎可決 ×否決。
使い方: python3 -I hashima.py <出力json> <pdf>..."""
import sys,re,json,hashlib,os,pdfplumber,subprocess
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import extract_generic_symbol_table as g
CFG={"min_x":390,"result_sym":"◎","name_top":20}
SYM={'〇':'賛成','○':'賛成','●':'反対','×':'反対','欠':'欠席','退':'退席','除':'除斥','棄':'棄権','議':'議長'}
RES={'◎':'可決','×':'否決'}
Z=str.maketrans('０１２３４５６７８９','0123456789')
NO=re.compile(r'^((?:発議|議|報|請|承|認|諮問|諮|同意)第[０-９0-9]+号)')
def label(pdf):
    t=''.join((p.extract_text() or '') for p in pdf.pages).translate(Z)
    m=re.search(r'令和(\d+)年第(\d+)回[（(](\d+)月[）)](定例会|臨時会)',t) or re.search(r'令和(\d+)年第(\d+)回[（(](\d+)月[）)]\s*(臨時会|定例会)',t)
    return (f'令和{m.group(1)}年{m.group(3)}月{m.group(4)}') if m else None,t
def dates(pdf):
    out={}
    for p in pdf.pages:
        for ln in (p.extract_text() or '').translate(Z).split('\n'):
            m=NO.match(ln.strip())
            d=re.findall(r'令[．.]?(\d+)\.(\d+)\.(\d+)',ln)
            if m and len(d)>=2: out[m.group(1)]=f'令和{int(d[-1][0])}年{int(d[-1][1])}月{int(d[-1][2])}日'
    return out
def run(path):
    pdf=pdfplumber.open(path);lab,_=label(pdf);dts=dates(pdf)
    names=None;items=[];warn=[]
    for p in pdf.pages:
        r=g.parse_page(p,CFG)
        if not r: continue
        cols,nm,its=r
        if names is None or len(''.join(nm))>len(''.join(names)): names=nm
        for it in its:
            v=it['votes'];left=it['left']
            m=NO.match(left);no=m.group(1).translate(Z) if m else None
            title=left[m.end():] if m else left
            res=v.get(0);votes={}
            for i in range(1,len(cols)):
                c=v.get(i)
                if c: votes[str(i)]={'orig':c,'std':SYM.get(c)}
            cnt={}
            for x in votes.values(): cnt[x['std']]=cnt.get(x['std'],0)+1
            chk=None
            if RES.get(res)=='可決' and cnt.get('反対',0)>=cnt.get('賛成',0): chk='議決結果と賛否内訳が一致しない'
            elif RES.get(res)=='否決' and cnt.get('賛成',0)>cnt.get('反対',0): chk='議決結果と賛否内訳が一致しない'
            items.append({'no':no,'no_orig':m.group(1) if m else None,'title':title,'result_orig':res,'result':RES.get(res),'date':dts.get(no) if m else None,'counts':cnt,'votes':votes,'check':chk,'note':('議長の記号が%d個'%cnt.get('議長',0)) if cnt.get('議長',0)!=1 else None})
    members=[{'seat':i,'name':n} for i,n in enumerate(names) if i>0]
    return {'label':lab,'source':{'file':os.path.basename(path),'format':'text-pdf-table','sha256':hashlib.sha256(open(path,'rb').read()).hexdigest()},'members':members,'items':items}
if __name__=='__main__':
    out=sys.argv[1];ss=[run(p) for p in sys.argv[2:]]
    json.dump({'council':'羽島市議会','sessions':ss},open(out,'w'),ensure_ascii=False,indent=1)
    for s in ss: print(s['label'],len(s['members']),len(s['items']),sum(1 for i in s['items'] if i['check']),sum(1 for i in s['items'] if not i['no']),sum(1 for i in s['items'] if not i['date']))
