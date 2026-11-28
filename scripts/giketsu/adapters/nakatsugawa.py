"""中津川市議会「本会議に提出された事件及び審議結果」PDFの「賛否の分かれた議案」表（議員別 〇 × 議長、賛N 反N の印字あり）。
採決が分かれた議案のみ議員別を載せる様式。使い方: python3 -I nakatsugawa.py <出力json> <pdf> <会期名>"""
import sys,re,json,hashlib,os,pdfplumber
Z=str.maketrans('０１２３４５６７８９','0123456789')
S={'〇':'賛成','○':'賛成','×':'反対','議長':'議長','欠':'欠席','棄':'棄権'}
def page(p,state):
    ws=p.extract_words()
    if not any(w['text'].startswith('賛否の分かれた') for w in ws) and not state['xs']: return []
    rows={}
    for w in ws: rows.setdefault(round(w['top']/5),[]).append(w)
    srows=[]
    for k,v in sorted(rows.items()):
        sy=sorted([w for w in v if w['text'] in S and w['x0']>200],key=lambda w:w['x0'])
        if len(sy)>=15: srows.append((v[0]['top'],sy,v))
    if not srows: return []
    if state['xs'] is None:
        xs=[w['x0'] for w in srows[0][1]];state['xs']=xs
        ytop=min(w['top'] for w in ws if w['text']=='会派・氏名' or w['text'].startswith('中津川自民'))
        names=[]
        for x in xs:
            cs=sorted([c for c in p.chars if abs(c['x0']-x)<8 and ytop+12<c['top']<srows[0][0]-8],key=lambda c:c['top'])
            names.append(''.join(c['text'] for c in cs if c['text'].strip()))
        state['names']=names
    xs=state['xs'];out=[]
    for y,sy,v in srows:
        if len(sy)!=len(xs): continue
        yc=y;title=[];no='';res='';cnt=None
        for w in ws:
            wc=(w['top']+w['bottom'])/2
            if abs(wc-yc)>26: continue
            if w['x1']<200 or w['x0']>735 or (w['x0']>=735):
                pass
        left=sorted([w for w in ws if w['x1']<262 and w['x0']>120 and abs((w['top']+w['bottom'])/2-yc)<22],key=lambda w:(round(w['top']/4),w['x0']))
        nw=[w for w in ws if w['x0']<120 and abs((w['top']+w['bottom'])/2-yc)<12 and '号' in w['text']]
        rw=[w for w in ws if 735<=w['x0']<800 and -26<(w['top']+w['bottom'])/2-yc<8 and re.search(r'可決|否決|同意|承認|認定|採択',w['text'])]
        cw=[w for w in ws if w['x0']>=730 and 0<(w['top']+w['bottom'])/2-yc<26 and re.match(r'(賛|反)\d+',w['text'].translate(Z))]
        out.append({'y':yc,'no':nw[0]['text'].translate(Z) if nw else '','title':''.join(w['text'] for w in left),'result':rw[0]['text'] if rw else '','counts_printed':[w['text'].translate(Z) for w in cw],'sym':[w['text'] for w in sy]})
    return out
def run(path,label):
    pdf=pdfplumber.open(path);st={'xs':None,'names':None};its=[]
    for p in pdf.pages: its+=page(p,st)
    items=[]
    for it in its:
        votes={str(i):{'orig':s,'std':S[s]} for i,s in enumerate(it['sym'])}
        cnt={}
        for v in votes.values(): cnt[v['std']]=cnt.get(v['std'],0)+1
        pr=dict((a[0],int(a[1:])) for a in it['counts_printed'])
        chk=[]
        if '賛' in pr and pr['賛']!=cnt.get('賛成',0): chk.append(f"賛成数 印字{pr['賛']}≠記号{cnt.get('賛成',0)}")
        if '反' in pr and pr['反']!=cnt.get('反対',0): chk.append(f"反対数 印字{pr['反']}≠記号{cnt.get('反対',0)}")
        items.append({'no':it['no'],'title':it['title'],'result_orig':it['result'],'printed_yes':pr.get('賛'),'printed_no':pr.get('反'),'counts':cnt,'votes':votes,'check':'; '.join(chk) or None})
    return {'label':label,'source':{'file':os.path.basename(path),'format':'text-pdf-table','sha256':hashlib.sha256(open(path,'rb').read()).hexdigest(),'kind':'賛否の分かれた議案（議員別）'},'members':[{'seat':i+1,'name':n} for i,n in enumerate(st['names'] or [])],'items':items}
if __name__=='__main__':
    s=run(sys.argv[2],sys.argv[3]);json.dump(s,open(sys.argv[1],'w'),ensure_ascii=False,indent=1)
    print([m['name'] for m in s['members']])
    for i in s['items']: print(i['no'],'|',i['title'][:30],'|',i['result_orig'],i['printed_yes'],i['printed_no'],i['counts'],i['check'])
