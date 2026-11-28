"""多治見市議会だより「議決結果」（賛否が分かれ認定・可決した議案のみ、議員別 ○ × ／欠員 議長=結合マス）。
使い方: python3 -I tajimi.py <出力json> <pdf> <ページ(1始まり)> <会期名>"""
import sys,re,json,hashlib,os,pdfplumber
def run(path,pg,label):
    p=pdfplumber.open(path).pages[pg-1];ws=p.extract_words()
    # 議員番号見出しの下の氏名行: 'o'の行を探す（○×でなく1〜21の数字が並ぶ行は無い想定→見出し先頭文字の行）
    hdr=[w for w in ws if w['text'] in('獅','亀','葉')]
    ytop=min(w['top'] for w in hdr)-2
    syms=[w for w in ws if w['text'] in('○','×') and w['top']>ytop+60]
    xs=sorted({round(w['x0']) for w in ws if abs(w['top']-ytop)<6 and 230<w['x0']<530})
    names=[];vac=set()
    for j,x in enumerate(xs):
        cs=sorted([c for c in p.chars if abs(c['x0']-x)<6 and ytop-3<c['top']<ytop+60],key=lambda c:c['top'])
        t=''.join(c['text'] for c in cs)
        if t in('欠員',):
            vac.add(j);names.append(None)
        else: names.append(re.sub(r'[\s\u3000]','',t))
    chair=[j for j,x in enumerate(xs) if any(w['text']=='議' and abs(w['x0']-x)<6 for w in ws)]
    labs=[w for w in ws if w['x0']<125 and w['x0']>110 and w['top']>ytop+60 and ('会計' in w['text'] )]
    labs=sorted(labs,key=lambda w:w['top'])
    cat=sorted([w for w in ws if w['x0']<110 and w['top']>ytop+60 and w['text'] in('決算認定','補正予算')],key=lambda w:w['top'])
    items=[]
    for lw in labs:
        yc=(lw['top']+lw['bottom'])/2
        row=[w for w in syms if abs((w['top']+w['bottom'])/2-yc)<9]
        by={min(range(len(xs)),key=lambda j:abs(xs[j]-w['x0'])):w['text'] for w in row}
        if lw['text'].endswith(('○','×')): by[0]=lw['text'][-1]
        votes={}
        for j in range(len(xs)):
            if j in by: votes[str(j)]={'orig':by[j],'std':{'○':'賛成','×':'反対'}[by[j]]}
            elif j in vac: votes[str(j)]={'orig':'／','std':None}
            elif j in chair: votes[str(j)]={'orig':'(結合マス)議長','std':'議長'}
            else: votes[str(j)]={'orig':'?','std':None}
        c=min(cat,key=lambda w:abs((w['top']+w['bottom'])/2-yc))['text'] if cat else ''
        cnt={}
        for v in votes.values():
            k=v['std'] or ('欠員' if v['orig']=='／' else '?');cnt[k]=cnt.get(k,0)+1
        t=lw['text'].rstrip('○×')
        # 行末に○が連結（'介護保険事業特別会計（第２号）○'）しないよう切る
        items.append({'no':'','title':f'{c} {t}'.strip(),'counts':cnt,'votes':votes,'check':'判定できない記号あり' if cnt.get('?') else None})
    return {'label':label,'source':{'file':os.path.basename(path),'format':'text-pdf-table','sha256':hashlib.sha256(open(path,'rb').read()).hexdigest(),'kind':'議会だより「議決結果」（賛否が分かれた議案のみ）'},'members':[{'seat':i+1,'name':n,'vacant':n is None} for i,n in enumerate(names)],'items':items}
if __name__=='__main__':
    s=run(sys.argv[2],int(sys.argv[3]),sys.argv[4]);json.dump(s,open(sys.argv[1],'w'),ensure_ascii=False,indent=1)
    print([m['name'] for m in s['members']],len(s['items']))
    for i in s['items']: print(i['title'],i['counts'],i['check'])
