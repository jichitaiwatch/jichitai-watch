"""海津市議会だより「賛否一覧表」（採決が分かれた議案のみ、議員別 ○ ×。14議員）。
使い方: python3 -I kaizu.py <出力json> <pdf> <ページ(1始まり)> <会期名>"""
import sys,re,json,hashlib,os,pdfplumber
Z=str.maketrans('０１２３４５６７８９','0123456789')
def run(path,pg,label):
    p=pdfplumber.open(path).pages[pg-1];ws=p.extract_words()
    syms=[w for w in ws if w['text'] in('○','×') and w['x0']>320]
    xs=sorted({round(w['x0']) for w in syms});cols=[]
    for x in xs:
        if not cols or x-cols[-1]>8: cols.append(x)
    ytop=min(w['top'] for w in syms)
    nameL=ytop-52
    names=[]
    for x in cols:
        cs=sorted([c for c in p.chars if abs(c['x0']-x)<9 and nameL<c['top']<ytop-8 and c['text'].strip()],key=lambda c:c['top'])
        names.append(''.join(c['text'] for c in cs))
    nos=sorted([w for w in ws if re.fullmatch(r'議案第\d+号',w['text'].translate(Z)) and w['x0']<120],key=lambda w:w['top'])
    items=[]
    for n in nos:
        sy=[w for w in syms if 3<w['top']-n['top']<12]
        by={min(range(len(cols)),key=lambda j:abs(cols[j]-w['x0'])):w['text'] for w in sy}
        res=[w for w in ws if 300<w['x0']<330 and 3<w['top']-n['top']<12]
        date=[w for w in ws if w['x0']<80 and abs(w['top']-n['top'])<4]
        tl=sorted([w for w in ws if w['x0']<300 and 8<w['top']-n['top']<22],key=lambda w:w['x0'])
        votes={str(j):{'orig':by[j],'std':{'○':'賛成','×':'反対'}[by[j]]} for j in range(len(cols)) if j in by}
        cnt={}
        for v in votes.values(): cnt[v['std']]=cnt.get(v['std'],0)+1
        items.append({'no':n['text'].translate(Z),'title':''.join(w['text'] for w in tl),'date':date[0]['text'] if date else '','result_orig':''.join(w['text'] for w in res),'counts':cnt,'votes':votes,'check':None if len(votes)==len(cols) else '記号の欠け'})
    return {'label':label,'source':{'file':os.path.basename(path),'format':'text-pdf-table','sha256':hashlib.sha256(open(path,'rb').read()).hexdigest(),'kind':'議会だより「賛否一覧表」（採決が分かれた議案のみ）'},'members':[{'seat':i+1,'name':n} for i,n in enumerate(names)],'items':items}
if __name__=='__main__':
    s=run(sys.argv[2],int(sys.argv[3]),sys.argv[4]);json.dump(s,open(sys.argv[1],'w'),ensure_ascii=False,indent=1)
    print([m['name'] for m in s['members']],len(s['items']))
    for i in s['items']: print(i['no'],i['date'],i['title'],i['result_orig'],i['counts'],i['check'])
