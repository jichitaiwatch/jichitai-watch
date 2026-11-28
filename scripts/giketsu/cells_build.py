"""罫線の表（セル）から会期をまるごと読み直す汎用の部品（2026-11-28・瑞穂市で作成）。
議員名の行（縦書きの名前のセルが並ぶ行）で議員の列を決め、議案の行は同じ列のセルから賛否を読む。
文字の位置で列を切る取り込みは、賛否の欄が空の行（継続審査・注記だけの行）を飛ばして下の行の賛否を上の議案に付ける崩れを起こす。
列で読むと空の行は空のまま残る。読めた内容は既存と比べ、違いを全部表示する（--write で保存）。
使い方: python3 -I cells_build.py <area_code> [会期名 ...] [--write]   会期名を省くと全会期を比べる（保存は違いのある会期だけ）"""
import sys,os,re,json,glob,unicodedata,pdfplumber
H=os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0,H)
from retitle_cells import ROOTS,NUM,RES,nz,keep,Z
STD={'○':'賛成','〇':'賛成','×':'反対','欠':'欠席','棄':'棄権','除':'除斥','退':'退席','－':'議長','-':'議長','―':'議長'}
RSTD={'可':'可決','否':'否決'}
def is_name(c):
    t=(c or '').replace('◎','').strip()
    return bool(t) and '\n' in t and all(len(x.strip())<=1 for x in t.split('\n')) and re.fullmatch(r'[一-龥々ぁ-んァ-ヶー\n]+',t) is not None
def parse(path,era_year):
    """era_year: 例 ('令和',3)。戻り値 (members, items)"""
    members=None;mcols=None;items=[];tcol=None
    for p in pdfplumber.open(path).pages:
        for t in p.extract_tables():
            for r in t:
                nm=[i for i,c in enumerate(r) if is_name(c)]
                if len(nm)>=5:
                    ms=[nz(r[i]).replace('◎','') for i in nm]
                    if members is None: members,mcols=ms,nm
                    elif ms!=members: raise ValueError(f'議員名の並びがページで違う: {path}')
                    else: mcols=nm
                    continue
                if mcols is None: continue
                ix=next((i for i,c in enumerate(r) if c and NUM.match(nz(c))),None)
                if ix is None:
                    if tcol is not None and r[tcol] and tcol+1<len(r) and r[tcol+1] and RES.match(nz(r[tcol+1])): ix=tcol-1
                    elif tcol is None and (j:=next((i for i in range(1,len(r)-1) if r[i] and nz(r[i]) and r[i+1] and RES.match(nz(r[i+1]))),None)): ix=j-1
                    else:
                        continue
                tcol=ix+1
                while tcol<len(r) and not (r[tcol] and nz(r[tcol])): tcol+=1
                if tcol>=len(r)-1: continue
                res=nz(r[tcol+1])
                raw=[r[i] if i<len(r) else None for i in mcols]
                vs=[nz(x) if x is not None else None for x in raw]
                note=None
                if all(v in (None,'') for v in vs):
                    votes=None
                elif all((v in STD) or v in (None,'') for v in vs):
                    votes={str(k+1):({'orig':v,'std':STD[v]} if v else {'orig':None,'std':None}) for k,v in enumerate(vs)}
                else:
                    # 議員の欄に文が書かれている（例：一部の委員に対して不同意・棄権あり）→ 賛否ではなく注記
                    votes=None;note=''.join(keep(x) for x in raw if x and nz(x) not in STD)
                last=nz(r[-1]) if r[-1] else ''
                m=re.fullmatch(r'([0-9]+)/([0-9]+)',last)
                date=f'{era_year[0]}{era_year[1]}年{int(m.group(1))}月{int(m.group(2))}日' if m else None
                counts=None
                if votes:
                    counts={}
                    for v in votes.values():
                        if v['std']: counts[v['std']]=counts.get(v['std'],0)+1
                no=nz(r[ix]) if r[ix] and NUM.match(nz(r[ix])) else None
                items.append({'no_raw':keep(r[ix]) if r[ix] else None,'no':no,'title':keep(r[tcol]),'result_orig':res,'result':RSTD.get(res,res),
                              'date':date,'counts':counts,'check':None,'note':note,'votes':votes})
    return members,items
def dg(s):
    m=re.search(r'([0-9]+)号',nz(s or '')); return m and m.group(1)
def era(label):
    m=re.search(r'(令和|平成)([0-9]+|元)年',label)
    return (m.group(1),1 if m.group(2)=='元' else int(m.group(2))) if m else ('',0)
def main(code,labels,write):
    P=os.path.join(H,'..','..','data','giketsu','21',code+'.json');d=json.load(open(P,encoding='utf-8'));nchg=0
    for s in d['sessions']:
        if labels and s['label'] not in labels: continue
        fs=[f for r in ROOTS for f in glob.glob(r+'/**/'+glob.escape(s['source']['file']),recursive=True)]
        if not fs: print('資料なし',s['label']);continue
        try: members,items=parse(fs[0],era(s['label']))
        except Exception as e: print('対象外（読めない）',s['label'],type(e).__name__);continue
        old_m=[m['name'] for m in s.get('members') or []]
        if not members or not items or abs(len(members)-len(old_m))>2:
            print('対象外（表の形が違う）',s['label']);continue
        old_m=[m['name'] for m in s.get('members') or []]
        zen=any(re.search('[０-９]',it.get('title') or '') for it in s['items'])
        if not zen:
            for it in items: it['title']=it['title'].translate(Z)
        diff=[]
        if members!=old_m: diff.append(('議員',old_m,members))
        if len(items)!=len(s['items']): diff.append(('件数',len(s['items']),len(items)))
        for a,b in zip(s['items'],items):
            av=[(v['orig'] if v['orig'] not in ('-','〇') else {'-':'－','〇':'○'}[v['orig']]) for v in (a.get('votes') or {}).values()]
            bv=[(v['orig'] if v['orig'] not in ('-','〇') else {'-':'－','〇':'○'}[v['orig']]) for v in (b.get('votes') or {}).values()]
            if nz(a.get('result_orig'))!=b['result_orig'] or av!=bv or dg(a.get('no'))!=dg(b.get('no')):
                diff.append(('議案',a.get('no'),a.get('result_orig'),''.join(str(x) for x in av),'→',b.get('no'),b['result_orig'],''.join(str(x) for x in bv),b['title'][:20]))
        if diff:
            nchg+=1;print('==',s['label'])
            for x in diff: print('   ',x)
            if members!=old_m and len(members)>=len(old_m): s['members']=[{'seat':i+1,'name':n} for i,n in enumerate(members)]
            # 賛否・結果の違う会期は表から作り直す（件名・番号も表の値）
            s['items']=items
    print('違いのある会期',nchg)
    if write: json.dump(d,open(P,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
if __name__=='__main__':
    a=[x for x in sys.argv[2:] if x!='--write'];main(sys.argv[1],a,'--write' in sys.argv)
