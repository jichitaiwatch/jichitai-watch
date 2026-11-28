"""郡上市 文字のあるPDF（議員別採決結果一覧表）を罫線のセルで読み直す（2026-11-28）。
以前の取り込み（文字の位置で列を切る）は、令和8年の表で ①2行の件名が隣の議案と混ざって議案が欠ける
②議長の「-」と欠員の空欄を飛ばして賛否を詰め、後ろの議員に1〜2列ずれて付ける ③賛否のキーが議席番号とずれる、を起こしていた。
表の列：番号（「議案第」と「3号」が別セルのことあり）｜件名｜議決日｜審議結果｜賛成数｜反対数｜議員ごとの賛否（議席番号の列）。
議員の列は見出しの議席番号と縦書きの氏名で決める。欠員の議席（氏名が空）は vacant として残し、賛否は付けない。
検算：表に印字された賛成数・反対数と、読んだ○・×の数が一致しない議案は差し替えずに報告する。
使い方: python3 -I gujo_text_rebuild.py [--write]   （format が text-pdf-table の会期だけ）"""
import sys,os,re,json,glob,unicodedata,pdfplumber
H=os.path.dirname(os.path.abspath(__file__))
P=os.path.join(H,'..','..','data','giketsu','21','212199.json')
ROOTS=['/mnt/user-data/uploads/giketsu-batch','/mnt/user-data/uploads/giketsu-first']
STD={'○':'賛成','〇':'賛成','×':'反対','欠':'欠席','棄':'棄権','除':'除斥','－':'議長','-':'議長','―':'議長','ー':'議長'}
def nz(s): return unicodedata.normalize('NFKC',re.sub(r'[\s　]','',s or ''))
def keep(s): return re.sub(r'[\s　]','',s or '')
def is_name(c):
    t=(c or '').strip()
    return bool(t) and '\n' in t and re.fullmatch(r'[一-龥々ぁ-んァ-ヶー\n]+',t) is not None
KIND=r'(議案|議発|議報告|報告|議選挙|議選任|議諮問|発議|請願|陳情|要望|諮問|承認|同意|認定|選挙|選任)'
NOK=re.compile(r'^'+KIND+r'?第?[0-9]+号$')
def parse(path):
    members=None;cols=None;items=[]
    for p in pdfplumber.open(path).pages:
        for t in p.extract_tables():
            for k,r in enumerate(t):
                nm=[i for i,c in enumerate(r) if is_name(c)]
                if len(nm)>=5:
                    seatrow=next((t[j] for j in range(k-1,-1,-1) if sum(1 for c in t[j] if c and re.fullmatch(r'[0-9]+',nz(c)))>=5),None)
                    lo,hi=min(nm),max(nm)
                    rng=[i for i in range(lo,len(r)) if seatrow and seatrow[i] and re.fullmatch(r'[0-9]+',nz(seatrow[i]))] if seatrow else nm
                    ms=[{'seat':int(nz(seatrow[i])) if seatrow else n+1,'name':nz(r[i]) if is_name(r[i]) else None} for n,i in enumerate(rng)]
                    for m in ms:
                        if m['name'] is None: m['vacant']=True
                    if members is None: members,cols=ms,rng
                    elif [m['name'] for m in ms]!=[m['name'] for m in members]: raise ValueError('議員の並びがページで違う')
                    else: cols=rng
                    continue
                if cols is None: continue
                c=[x if x is not None else '' for x in r]
                # 番号：1つのセル、または「議案第」「3号」の2つのセル
                if NOK.match(nz(c[0])): no,ti=nz(c[0]),1
                elif re.fullmatch(KIND+'第?',nz(c[0])) and re.fullmatch(r'第?[0-9]+号',nz(c[1])): no,ti=nz(c[0])+nz(c[1]),2
                elif not nz(c[0]) and not nz(c[1]) and nz(c[2]) and items:
                    items[-1]['title']+=keep(c[2]);continue     # 件名の続き
                else: continue
                title=keep(c[ti]);date=nz(c[ti+1]);res=nz(c[ti+2]);py=nz(c[ti+3]) or None;pn=nz(c[ti+4]) or None
                vs={}
                for m,i in zip(members,cols):
                    v=nz(c[i]) if i<len(c) else ''
                    if m.get('vacant'): continue
                    if v: vs[str(m['seat'])]={'orig':v,'std':STD.get(v)}
                counts={}
                for v in vs.values(): counts[v['std'] or v['orig']]=counts.get(v['std'] or v['orig'],0)+1
                items.append({'no':no,'title':title,'date':date or None,'result_orig':res,'printed_yes':py,'printed_no':pn,'counts':counts,'votes':vs,'check':None})
    # 前の議案の件名の最後の「いて」が次の議案のセルにはみ出し、1字ずつ交互に入る（「い令て和2年度…」）→ 前の議案へ戻す
    for a,b in zip(items,items[1:]):
        if a['title'].endswith('につ') and len(b['title'])>3 and b['title'][0]=='い' and b['title'][2]=='て':
            a['title']+='いて';b['title']=b['title'][1]+b['title'][3:]
    for it in items:
        y=sum(1 for v in it['votes'].values() if v['std']=='賛成');n=sum(1 for v in it['votes'].values() if v['std']=='反対')
        if it['printed_yes'] is not None and (str(y)!=it['printed_yes'] or str(n)!=(it['printed_no'] or '0')):
            it['check']=f'印字の賛成{it["printed_yes"]}・反対{it["printed_no"]}と読んだ数（賛成{y}・反対{n}）が一致しない'
    return members,items
def main(write):
    d=json.load(open(P,encoding='utf-8'));n=0
    for s in d['sessions']:
        if s['source'].get('format')!='text-pdf-table': continue
        fs=[f for r in ROOTS for f in glob.glob(r+'/**/'+glob.escape(s['source']['file']),recursive=True)]
        if not fs: print('資料なし',s['label']);continue
        try: members,items=parse(fs[0])
        except Exception as e: print('読めない',s['label'],e);continue
        if not items: print('表なし',s['label']);continue
        bad=[it for it in items if it['check']]
        om=[(m['seat'],m.get('name')) for m in s['members']];nm_=[(m['seat'],m.get('name')) for m in members]
        same=om==nm_ and len(items)==len(s['items']) and all(a.get('votes')==b['votes'] and a.get('no')==b['no'] for a,b in zip(s['items'],items))
        tdiff=sum(1 for a,b in zip(s['items'],items) if nz(a.get('title'))!=nz(b['title']))
        print(f"{s['label']}: 既存{len(s['items'])}件/表{len(items)}件 議員{'同じ' if om==nm_ else '違う'} 賛否・番号{'同じ' if same else '違う'} 件名の違い{tdiff} 検算不一致{len(bad)}")
        if om!=nm_: print('    既存',om,'\n    表  ',nm_)
        for b in bad: print('    検算',b['no'],b['check'])
        for b in bad: b['note']='原本どおり記録。原本内で印字の賛成数・反対数と記号の数が一致しない（原因は原本から判別できない）'
        if not same or tdiff:
            s['members']=members;s['items']=items;n+=1
    print('作り直した会期',n)
    if write: json.dump(d,open(P,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
if __name__=='__main__': main('--write' in sys.argv)
