"""郡上市議会「議員別採決結果一覧表」（文字層のあるPDF）。凡例: ○賛成 ×反対 欠 棄 除 －議長。
行=日付・結果・賛成数・反対数・記号列が並ぶ行。折り返された件名は y が最も近い行へ付ける。
検算: 記号から数えた賛成/反対と印字の賛成数・反対数が違えば check。使い方: python3 -I gujo_text.py <出力json> <pdf>.."""
import sys,re,json,hashlib,os,pdfplumber
Z=str.maketrans('０１２３４５６７８９','0123456789')
SYM={'○':'賛成','〇':'賛成','×':'反対','欠':'欠席','退':'退席','除':'除斥','棄':'棄権','－':'議長','―':'議長','ー':'議長'}
S=set(SYM)
DATE=re.compile(r'^\d{1,2}月\d{1,2}日$')
def label(t):
    t=t.translate(Z).replace(' ','')
    m=re.search(r'(令和|平成)(元|\d+)年第(\d+)回郡上市議会(定例会|臨時会)',t)
    return f'{m.group(1)}{m.group(2)}年第{m.group(3)}回{m.group(4)}' if m else None
def page(p):
    ws=p.extract_words(keep_blank_chars=False,use_text_flow=False)
    # 行（日付語を含み、右側に記号が並ぶ）
    rows={}
    for w in ws: rows.setdefault(round(w['top']/2),[]).append(w)
    main=[]
    for k,v in sorted(rows.items()):
        v=sorted(v,key=lambda w:w['x0'])
        di=[i for i,w in enumerate(v) if DATE.match(w['text'].translate(Z))]
        if not di: continue
        i=di[0];after=v[i+1:]
        sy=[w for w in after if w['text'] in S]
        if len(sy)<5 and sy: continue
        if not sy and not any(re.search(r'報告|終了|報',w['text']) for w in after): continue
        nums=[w for w in after if re.fullmatch(r'[0-9０-９]+',w['text'])]
        res=[w for w in after if w not in sy and not re.fullmatch(r'[0-9０-９]+',w['text'])]
        main.append({'y':(v[i]['top']+v[i]['bottom'])/2,'pre':v[:i],'date':v[i]['text'].translate(Z),'res':''.join(w['text'] for w in res),'yes':nums[0]['text'].translate(Z) if len(nums)>0 else None,'no':nums[1]['text'].translate(Z) if len(nums)>1 else None,'sym':[w['text'] for w in sy],'x_title':v[0]['x0'],'xd':v[i]['x0']})
    if not main: return [],None
    # 折り返し件名: 行にならない左側の語を最寄り行へ
    used={id(w) for r in main for w in r['pre']}
    xd=min(r['xd'] for r in main);x0=min(r['x_title'] for r in main)-3
    extra={}
    hdr_bottom=min(r['y'] for r in main)-40
    for w in ws:
        if id(w) in used or w['x1']>xd+2 or w['x0']<x0 or w['top']<hdr_bottom: continue
        yc=(w['top']+w['bottom'])/2
        j=min(range(len(main)),key=lambda j:abs(main[j]['y']-yc))
        if abs(main[j]['y']-yc)>32: continue
        extra.setdefault(j,[]).append(w)
    out=[]
    for j,r in enumerate(main):
        ws_=sorted(r['pre']+extra.get(j,[]),key=lambda w:(round((w['top']+w['bottom'])/2/6),w['x0']))
        # 先頭の議案番号（議案/報告/請願… + N号）
        toks=[w['text'] for w in sorted(r['pre'],key=lambda w:w['x0'])]
        no='';k=0
        while k<len(toks) and k<2 and (re.search(r'号|第|^議案|^報告|^請願|^発議|^発委|^承認|^諮問|^同意|^陳情',toks[k].translate(Z))): no+=toks[k];k+=1
        pre_title=''.join(toks[k:])
        wrapped=''.join(w['text'] for w in ws_ if w not in r['pre'])
        title=''.join([w['text'] for w in ws_ if w not in r['pre'] and (w['top']+w['bottom'])/2<r['y']-2])+pre_title+''.join([w['text'] for w in ws_ if w not in r['pre'] and (w['top']+w['bottom'])/2>=r['y']-2])
        out.append({'no':no,'title':title,'date':r['date'],'result':r['res'],'printed_yes':r['yes'],'printed_no':r['no'],'sym':r['sym']})
    # 議員名（縦書き見出し）: 議員番号行の上のchars
    return out,ws
def names(p,n):
    ws=p.extract_words()
    nums=[w for w in ws if re.fullmatch(r'\d{1,2}',w['text'])]
    byy={}
    for w in nums: byy.setdefault(round(w['top']/3),[]).append(w)
    row=None
    for k,v in sorted(byy.items()):
        v=sorted(v,key=lambda w:w['x0'])
        if len(v)>=n-1 and [int(w['text']) for w in v][:3]==[1,2,3]: row=v[:n];break
    if not row: return None
    ytop=row[0]['bottom'];chars=[c for c in p.chars if c['top']>=ytop-1 and c['top']<ytop+170 and c['x0']>row[0]['x0']-6]
    xs=[(w['x0']+w['x1'])/2 for w in row];res=[]
    for i,x in enumerate(xs):
        lo=(xs[i-1]+x)/2 if i else x-14;hi=(x+xs[i+1])/2 if i+1<len(xs) else x+14
        cs=sorted([c for c in chars if lo<=(c['x0']+c['x1'])/2<hi],key=lambda c:c['top'])
        res.append(''.join(c['text'] for c in cs if c['text'] not in S))
    return res
def run(path):
    pdf=pdfplumber.open(path);items=[];nm=None;lab=None
    for p in pdf.pages:
        if lab is None: lab=label((p.extract_text() or '')[:200])
        its,_=page(p)
        if not its: continue
        n=max(len(x['sym']) for x in its)
        if nm is None: nm=names(p,n)
        items+=its
    out=[]
    for it in items:
        votes={str(i):{'orig':s,'std':SYM[s]} for i,s in enumerate(it['sym'])}
        cnt={}
        for v in votes.values(): cnt[v['std']]=cnt.get(v['std'],0)+1
        chk=[]
        if it['printed_yes'] and int(it['printed_yes'])!=cnt.get('賛成',0): chk.append(f"賛成数 印字{it['printed_yes']}≠記号{cnt.get('賛成',0)}")
        if it['printed_no'] and int(it['printed_no'])!=cnt.get('反対',0): chk.append(f"反対数 印字{it['printed_no']}≠記号{cnt.get('反対',0)}")
        out.append({'no':it['no'],'title':it['title'],'date':it['date'],'result_orig':it['result'],'printed_yes':it['printed_yes'],'printed_no':it['printed_no'],'counts':cnt,'votes':votes,'check':'; '.join(chk) or None})
    return {'label':lab,'source':{'file':os.path.basename(path),'format':'text-pdf-table','sha256':hashlib.sha256(open(path,'rb').read()).hexdigest()},'members':[{'seat':i+1,'name':x} for i,x in enumerate(nm or [])],'items':out}
if __name__=='__main__':
    ss=[]
    for f in sys.argv[2:]:
        s=run(f);ss.append(s);print(s['label'],os.path.basename(f)[:30],len(s['items']),'check',sum(1 for i in s['items'] if i['check']),flush=True)
    json.dump({'council':'郡上市議会','sessions':ss},open(sys.argv[1],'w'),ensure_ascii=False,indent=1)
