"""八百津町議会だより「議案の審議結果」（議決結果 ◎可決 ✕否決／賛否 ○賛成 ✕反対 ー議長）。
1号分の会期のみ（議会だよりの1ページ）。使い方: python3 -I yaotsu.py <出力json> <pdf> <ページ番号(1始まり)> <会期名>"""
import sys,re,json,hashlib,os,pdfplumber
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import extract_generic_symbol_table as g
Z=str.maketrans('０１２３４５６７８９','0123456789')
SY={'〇':'賛成','○':'賛成','✕':'反対','×':'反対','－':'議長','ー':'議長','―':'議長'}
RS={'◎':'可決等','✕':'否決等','×':'否決等'}
def run(path,pg,label):
    p=pdfplumber.open(path).pages[pg-1]
    cols,nm,_=g.parse_page(p,{'min_x':0,'name_top':0,'name_window':800,'min_sym':8})
    names=[re.sub(r'^[^぀-ヿ一-鿿]*','',x) for x in nm[1:]]
    ws=p.extract_words()
    nos=sorted([w for w in ws if re.fullmatch(r'(議案)?第\d+号',w['text'].translate(Z)) and w['x0']<110],key=lambda w:w['top'])
    syms=[w for w in ws if w['text'] in SY or w['text'] in RS]
    out=[]
    for n in nos:
        yc=(n['top']+n['bottom'])/2
        row=sorted([w for w in syms if abs((w['top']+w['bottom'])/2-yc)<7],key=lambda w:w['x0'])
        if len(row)<5: continue
        res,vs=row[0],row[1:]
        # 件名: 同一議案に属する語（x 140〜295）。次の議案番号との中間まで
        out.append({'xn':n['x1'],'xr':res['x0'],'yc':yc,'no':('議案' if not n['text'].startswith('議案') else '')+n['text'].translate(Z),'res':RS.get(res['text']),'res_orig':res['text'],'votes':{str(i):{'orig':w['text'],'std':SY[w['text']]} for i,w in enumerate(vs)}})
    for k,o in enumerate(out):
        lo=(out[k-1]['yc']+o['yc'])/2 if k else o['yc']-30;hi=(o['yc']+out[k+1]['yc'])/2 if k+1<len(out) else o['yc']+30
        tw=sorted([w for w in ws if o['xn']<=w['x0']+1 and w['x1']<=o['xr']+1 and lo<=(w['top']+w['bottom'])/2<hi and w['text'] not in SY and w['text'] not in RS],key=lambda w:(round(w['top']/3),w['x0']))
        o['title']=''.join(w['text'] for w in tw)
    items=[]
    for o in out:
        cnt={}
        for v in o['votes'].values(): cnt[v['std']]=cnt.get(v['std'],0)+1
        items.append({'no':o['no'],'title':o['title'],'result_orig':o['res_orig'],'result':o['res'],'counts':cnt,'votes':o['votes'],'check':None})
    return {'label':label,'source':{'file':os.path.basename(path),'format':'text-pdf-table','sha256':hashlib.sha256(open(path,'rb').read()).hexdigest(),'kind':'議会だより「議案の審議結果」'},'members':[{'seat':i,'name':x} for i,x in enumerate(names)],'items':items}
if __name__=='__main__':
    s=run(sys.argv[2],int(sys.argv[3]),sys.argv[4]);json.dump(s,open(sys.argv[1],'w'),ensure_ascii=False,indent=1)
    print(len(s['items']),[m['name'] for m in s['members']]);print(s['items'][0]['title'],s['items'][-1]['title'],s['items'][-1]['counts'])
