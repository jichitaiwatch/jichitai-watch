"""富加町議会だより「議員別 賛否一覧」（承認/議案/発議ごとに ○ ×。欠席・議長は縦に結合されたマス）。
結合マス: 列の記号が行から欠けている場合、その列の見出し下に1度だけ書かれた語（欠席/議長）を全行に適用する。
使い方: python3 -I tomika.py <出力json> <pdf> <ページ(1始まり。見開き側のページ)> <会期名>"""
import sys,re,json,hashlib,os,pdfplumber
Z=str.maketrans('０１２３４５６７８９','0123456789')
def run(path,pg,label):
    p=pdfplumber.open(path).pages[pg-1];ws=p.extract_words()
    sy=[w for w in ws if w['text'] in('○','×') and w['x0']>1000]
    xs=sorted({round(w['x0']/14) for w in sy})
    cols=[1038,1052,1066,1080,1094,1108,1122,1136]
    cs=[c for c in p.chars if c['x0']>1030 and c['top']<172]
    names=[re.sub(r'[\s　]','',''.join(c['text'] for c in sorted([c for c in cs if abs(c['x0']-x)<7],key=lambda c:c['top']))) for x in cols]
    # 結合マスの語
    merged={}
    for w in ws:
        if w['x0']>1030 and w['text'] in('欠','議','棄','退','除'):
            j=min(range(8),key=lambda j:abs(cols[j]-w['x0']))
            merged[j]={'欠':'欠席','議':'議長','棄':'棄権','退':'退席','除':'除斥'}[w['text']]
    nos=[w for w in ws if re.fullmatch(r'(承認|議案|発議|報告|同意|請願)第\d+号',w['text'].translate(Z)) and w['x0']>600]
    items=[]
    for n in sorted(nos,key=lambda w:w['top']):
        yc=(n['top']+n['bottom'])/2
        row=[w for w in sy if abs((w['top']+w['bottom'])/2-yc)<6]
        by={min(range(8),key=lambda j:abs(cols[j]-w['x0'])):w['text'] for w in row}
        votes={};
        for j in range(8):
            if j in by: votes[str(j)]={'orig':by[j],'std':{'○':'賛成','×':'反対'}[by[j]]}
            elif j in merged: votes[str(j)]={'orig':'(結合マス)'+merged[j],'std':{'欠席':'欠席','議長':'議長'}.get(merged[j],merged[j])}
        near=[w for w in ws if 690<=w['x0']<965 and abs((w['top']+w['bottom'])/2-yc)<14]
        title=''.join(w['text'] for w in sorted(near,key=lambda w:(round(w['top']/5),w['x0'])))
        rw=[w for w in ws if 965<=w['x0']<1008 and abs((w['top']+w['bottom'])/2-yc)<8]
        res=''.join(w['text'] for w in sorted(rw,key=lambda w:w['x0']))
        cw=sorted([w for w in ws if 1008<=w['x0']<1034 and abs((w['top']+w['bottom'])/2-yc)<6],key=lambda w:w['x0'])
        py=int(cw[0]['text']) if len(cw)>0 and cw[0]['text'].isdigit() else None;pn=int(cw[1]['text']) if len(cw)>1 and cw[1]['text'].isdigit() else None
        cnt={}
        for v in votes.values(): cnt[v['std']]=cnt.get(v['std'],0)+1
        chk=[]
        if py is not None and py!=cnt.get('賛成',0): chk.append(f"賛成数 印字{py}≠記号{cnt.get('賛成',0)}")
        if pn is not None and pn!=cnt.get('反対',0): chk.append(f"反対数 印字{pn}≠記号{cnt.get('反対',0)}")
        items.append({'no':n['text'].translate(Z),'title':title,'result_orig':res,'printed_yes':py,'printed_no':pn,'counts':cnt,'votes':votes,'check':'; '.join(chk) or None})
    return {'label':label,'source':{'file':os.path.basename(path),'format':'text-pdf-table','sha256':hashlib.sha256(open(path,'rb').read()).hexdigest(),'kind':'議会だより「議員別 賛否一覧」'},'members':[{'seat':i+1,'name':n} for i,n in enumerate(names)],'items':items}
if __name__=='__main__':
    s=run(sys.argv[2],int(sys.argv[3]),sys.argv[4]);json.dump(s,open(sys.argv[1],'w'),ensure_ascii=False,indent=1)
    print([m['name'] for m in s['members']],len(s['items']))
    for i in s['items']: print(i['no'],'|',i['title'][:24],'|',i['result_orig'],i['printed_yes'],i['printed_no'],i['counts'],i['check'])
