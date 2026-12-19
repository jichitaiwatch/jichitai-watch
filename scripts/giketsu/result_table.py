"""議決結果の表（議案番号・件名・議決日・結果の4列）PDF → 結果のみの会期データ（汎用）。
対象: 瑞浪市「議決結果一覧表」・養老町「会議結果」など。議員別の賛否は資料に無い（members は空）。
使い方: python3 -I result_table.py <出力json> <資料の種類> <pdf...>   （第2引数は source.kind に入れる文字列）"""
import sys,re,json,hashlib,os,pdfplumber
Z=str.maketrans('０１２３４５６７８９','0123456789')
def dd(s):
    runs=re.findall(r'((.)\2*)',s,re.S)
    if len(s)>=4 and all(len(r[0])%4==0 for r in runs): return ''.join(r[1]*(len(r[0])//4) for r in runs)
    return s
def n(s): return dd(re.sub(r'[\s　]','',s or '')).translate(Z)
HEAD=re.compile(r'(令和|平成)(元|\d+)年第(\d+)回[^\n]{0,12}?(定例会|臨時会)')
def build(path,kind):
    pdf=pdfplumber.open(path);head=n(pdf.pages[0].extract_text()[:300].replace('\n',''))
    m=HEAD.search(head)
    if not m: raise SystemExit(f'見出しなし {path}')
    era=m.group(1);y=1 if m.group(2)=='元' else int(m.group(2));items=[]
    for pg in pdf.pages:
        for t in pg.extract_tables():
            for r in t:
                if len(r)<4: continue
                if len(r)>=5 and re.fullmatch(r'\d*',n(r[0])): r=r[1:]   # 先頭に通し番号の列がある表（関ケ原町 令和6年第8回臨時会以降）
                no=n(r[0])
                if not re.match(r'(承|議|市議|町議|発議|諮|報|選|認|請|陳|同|諸|諮)',no) or no.startswith('議案番号'): continue
                d=n(r[-2])
                if d in ('','-','―','－','—'): d=None                     # 報告で日付の欄が「-」の行
                elif '年' not in d: d=f'{era}{"元" if y==1 else y}年'+d
                title=next((x for x in r[1:-2] if x),'')                  # 件名の列が結合で3つに割れる表（瑞浪市）
                items.append({'no':no,'title':n(title),'date':d,'result_orig':n(r[-1]),'check':None})
    yy=(2018 if era=='令和' else 1988)+y
    lab=f'{era}{"元" if y==1 else y}年第{m.group(3)}回{m.group(4)}'
    return {'label':lab,'year':yy,'source':{'file':os.path.basename(path),'format':'text-pdf-table','sha256':hashlib.sha256(open(path,'rb').read()).hexdigest(),'kind':kind,'fetched_at':os.environ.get('FETCHED_AT','2026-11-27')},'members':[],'items':items}
if __name__=='__main__':
    ss=[build(p,sys.argv[2]) for p in sys.argv[3:]]
    json.dump(ss,open(sys.argv[1],'w'),ensure_ascii=False,indent=1)
    for s in ss: print(s['label'],len(s['items']),sorted({i['result_orig'] for i in s['items']}))
