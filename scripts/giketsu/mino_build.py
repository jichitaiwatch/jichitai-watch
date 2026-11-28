"""美濃市「議案一覧」PDF（議案番号・議案名・上程日・議決日・結果の表）→ 結果のみの会期データ。
使い方: python3 -I mino_build.py <出力json> <pdf...>   （議員別の賛否は資料に無い。members は空）"""
import sys,re,json,hashlib,os,pdfplumber
Z=str.maketrans('０１２３４５６７８９','0123456789')
def dd(s):  # 太字の重ね印字（各文字が4重）を1文字へ戻す
    runs=re.findall(r'((.)\2*)',s,re.S)
    if len(s)>=4 and all(len(r[0])%4==0 for r in runs): return ''.join(r[1]*(len(r[0])//4) for r in runs)
    return s
def n(s): return dd(re.sub(r'[\s\u3000]','',s or '')).translate(Z)
def build(path):
    pdf=pdfplumber.open(path)
    head=n(pdf.pages[0].extract_text()[:200])
    m=re.search(r'令和(\d+|元)年第(\d+)回美濃市議会(定例会|臨時会)',head)
    if not m: raise SystemExit(f'見出しなし {path}')
    y=1 if m.group(1)=='元' else int(m.group(1));items=[]
    for pg in pdf.pages:
        for t in pg.extract_tables():
            for r in t:
                if len(r)<5: continue
                no=n(r[0])
                if no=='議案番号' or not re.match(r'(承|議|市議|発議|諮|報|選|認|請|陳)',no): continue
                title=n(r[1])
                items.append({'no':no.replace('第','第',1),'title':title,'date':f'令和{y}年'+n(r[3]),'result_orig':n(r[4]),'check':None})
    lab=f'令和{y}年第{m.group(2)}回{m.group(3)}（議案一覧）'
    return {'label':lab,'year':2018+y,'source':{'file':os.path.basename(path),'format':'text-pdf-table','sha256':hashlib.sha256(open(path,'rb').read()).hexdigest(),'kind':'市公表「議案一覧」（議案番号・議決日・結果）','fetched_at':'2026-11-27'},'members':[],'items':items}
if __name__=='__main__':
    ss=[build(p) for p in sys.argv[2:]]
    json.dump(ss,open(sys.argv[1],'w'),ensure_ascii=False,indent=1)
    for s in ss: print(s['label'],len(s['items']),sorted({i['result_orig'] for i in s['items']}),s['items'][0]['no'])
