"""瑞穂市議会「議案の審議結果」PDF。凡例: 可…可決 否…否決 ○賛成 ×反対 欠 棄 除、議長は「－」。
会派ごとに列が並ぶ表。会派の対応は PDF の文字配置から確定できないため付けない（D-25）。
議決日は右端の M/D のみ（年は会期の年を使う）。"""
import sys,re,json,hashlib,os,pdfplumber
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import extract_generic_symbol_table as g
SYM={'〇':'賛成','○':'賛成','×':'反対','－':'議長','-':'議長','ー':'議長','―':'議長','欠':'欠席','退':'退席','除':'除斥','棄':'棄権'}
RES={'可':'可決','否':'否決'}
Z=str.maketrans('０１２３４５６７８９','0123456789')
def label(pdf):
    t=''.join((p.extract_text() or '')[:200] for p in pdf.pages[:1]).translate(Z)
    m=re.search(r'令和(\d+)年第(\d+)回瑞穂市議会(定例会|臨時会)',t)
    return (f'令和{m.group(1)}年第{m.group(2)}回{m.group(3)}',int(m.group(1))) if m else (None,None)
def run(path):
    pdf=pdfplumber.open(path);lab,yr=label(pdf);names=None;items=[]
    for p in pdf.pages:
        ws=p.extract_words()
        nm=[w for w in ws if w['text'].startswith('議員名')]
        if not nm: continue
        r0=g.parse_page(p,{'sym':'○〇×欠退除棄','result_sym':'可否','min_x':0,'min_sym':6,'min_top':nm[0]['top']+30})
        if not r0: continue
        cols0=r0[0]
        # 先頭列(結果 可/否)の x を出す: 記号行の最左クラスタ
        minx=cols0[0]-4
        r=g.parse_page(p,{'sym':'○〇×－-ー―欠退除棄','result_sym':'可否','min_x':minx,'min_sym':8,'min_top':nm[0]['top']+30,'name_top':nm[0]['top']+1,'name_window':400})
        cols,names_p,its=r
        if names is None or len(''.join(names_p))>len(''.join(names)): names=names_p
        for it in its:
            v=it['votes'];res=v.get(0)
            band=[c for c in p.chars if abs(c['top']-it['top'])<3.5 and c['x0']>cols[-1]+6 and c['text'].strip()]
            ds=''.join(c['text'] for c in sorted(band,key=lambda c:c['x0'])).translate(Z)
            md=re.search(r'(\d+)[/／](\d+)',ds)
            left=sorted(it['lchars'],key=lambda c:(round(c[0]/3),c[1]))
            numpart=''.join(c[2] for c in left if c[1]<100).translate(Z)
            title=''.join(c[2] for c in left if c[1]>=100).translate(Z)
            m=re.search(r'第?\d+号',numpart)
            votes={str(i):{'orig':c,'std':SYM.get(c)} for i,c in v.items() if i>0}
            cnt={}
            for x in votes.values(): cnt[x['std']]=cnt.get(x['std'],0)+1
            chk=None
            if RES.get(res)=='可決' and cnt.get('反対',0)>=cnt.get('賛成',0): chk='議決結果と賛否内訳が一致しない'
            if RES.get(res)=='否決' and cnt.get('賛成',0)>cnt.get('反対',0): chk='議決結果と賛否内訳が一致しない'
            items.append({'no_raw':numpart or None,'no':m.group(0) if m else None,'title':title,'result_orig':res,'result':RES.get(res),'date':(f'令和{yr}年{md.group(1)}月{md.group(2)}日' if md and yr else None),'counts':cnt,'votes':votes,'check':chk,'note':None if cnt.get('議長',0)==1 else f"議長の記号が{cnt.get('議長',0)}個"})
    if names is None: return None
    members=[{'seat':i,'name':n.replace('◎','')} for i,n in enumerate(names) if i>0]
    return {'label':lab,'source':{'file':os.path.basename(path),'format':'text-pdf-table','sha256':hashlib.sha256(open(path,'rb').read()).hexdigest()},'members':members,'items':items}
if __name__=='__main__':
    ss=[];skip=[]
    for f in sys.argv[2:]:
        r=run(f);(ss.append(r) if r else skip.append(f))
    json.dump({'council':'瑞穂市議会','sessions':ss},open(sys.argv[1],'w'),ensure_ascii=False,indent=1)
    for s in ss: print(s['label'],s['source']['file'],len(s['members']),len(s['items']),'check',sum(1 for i in s['items'] if i['check']),'nores',sum(1 for i in s['items'] if not i['result_orig']),'nonote',sum(1 for i in s['items'] if i['note']),'nodate',sum(1 for i in s['items'] if not i['date']),'notitle',sum(1 for i in s['items'] if not i['title']))
    print('skip',skip)
