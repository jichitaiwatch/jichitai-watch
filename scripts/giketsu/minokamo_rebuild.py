"""美濃加茂市「提出議案・議決結果」PDFを罫線のセルで読み直す（2026-11-28）。
以前の取り込みは ①各PDFの1ページ目しか読んでおらず、2ページ目以降の議案（多い会期で33件）が無かった
②議決結果の欄を文字の位置で切って「不採択」を「採択」と読むなど結果の語が欠けていた ③件名に別の行（選挙の結果など）が混ざっていた。
表の列：番号｜件名｜議決日｜議決結果｜議員ごとの賛否（見出しの議席番号の列）。
名簿は既存の会期の名簿を使い、見出しの氏名（縦書き・途中まで）と前方一致することを確かめる。一致しない会期は作り直さない。
既存と重なる議案の賛否が1つでも違えば、その会期は作り直さず報告する。
使い方: python3 -I minokamo_rebuild.py [--write]"""
import sys,os,re,json,glob,unicodedata,pdfplumber
H=os.path.dirname(os.path.abspath(__file__))
P=os.path.join(H,'..','..','data','giketsu','21','212113.json')
ROOTS=['/mnt/user-data/uploads/giketsu-batch','/mnt/user-data/uploads/giketsu-first']
STD={'○':'賛成','〇':'賛成','×':'反対','欠':'欠席','棄':'棄権','除':'除斥','―':'議長','－':'議長','-':'議長','ー':'議長','退':'退席'}
NO=re.compile(r'^(議|承|諮|請|選|発|報|認|同|陳|議員発議|発議)第[0-9]+号$')
def nz(s): return unicodedata.normalize('NFKC',re.sub(r'[\s　]','',s or ''))
def keep(s): return re.sub(r'[\s　]','',s or '')
def parse(path,members):
    cols=None;rows=[];hdr=[]
    for p in pdfplumber.open(path).pages:
        for T in p.find_tables():
            t=T.extract()
            for ri,r in enumerate(t):
                seats=[i for i,c in enumerate(r) if c and re.fullmatch(r'[0-9]{1,2}',nz(c))]
                if len(seats)>=5 and [int(nz(r[i])) for i in seats]==list(range(1,len(seats)+1)):
                    cols=seats;nameat=ri+1;continue
                if cols is not None and ri==locals().get('nameat') and not NO.match(nz(r[0]).replace('※','')) and sum(1 for i in cols if i<len(r) and r[i] and re.search(r'[一-龥ぁ-ん]',r[i]))>=len(cols)//2:
                    hdr.append([nz(r[i]) if i<len(r) else '' for i in cols]);continue
                if cols is None: continue
                no=nz(r[0]);star='※' in no;no=no.replace('※','')
                if NO.match(no) and not (r[1] and nz(r[1])):
                    # ページの先頭の行で、件名・議決日・結果のセルが空（文字が罫線の少し上にはみ出している）→ その列の位置の文字を上下に広げて読む
                    cells=T.rows[ri].cells
                    ref=next((R.cells for R in T.rows if all(R.cells[k] for k in (1,2,3))),None)   # 列の左右は同じ表の他の行から
                    for k in (1,2,3):
                        if cells[k] is None and (ref is None or cells[0] is None): continue
                        x0,_,x1,_=cells[k] if cells[k] else ref[k]
                        _,top,_,bot=cells[k] if cells[k] else cells[0]
                        txt=p.within_bbox((x0,max(0,top-14),x1,min(p.height,bot+14))).extract_text() or ''
                        r[k]=txt
                if NO.match(no):
                    vs=[nz(r[i]) if i<len(r) and r[i] is not None else None for i in cols]
                    rows.append({'no':no,'title':keep(r[1]) if r[1] else None,'date':nz(r[2]) or None,'res':keep(r[3]) if r[3] else None,'vs':vs,'star':star})
                elif not no and rows and not nz(r[1]) and r[3] and any(r[i] for i in cols if i<len(r)):
                    # 番号・件名の欄が空で、結果と賛否だけがある行＝直前の議案の2つ目の採決（例：上＝修正動議、下＝修正部分を除く原案）
                    vs=[nz(r[i]) if i<len(r) and r[i] is not None else None for i in cols]
                    pv=rows[-1];pv['note']='原文の2行のうち上の行の採決'
                    rows.append({'no':pv['no'],'title':pv['title'],'date':nz(r[2]) or pv['date'],'res':keep(r[3]),'vs':vs,'star':False,'note':'原文の2行のうち下の行の採決'})
                elif not no and rows and r[1] and not any(r[i] for i in cols if i<len(r)):
                    rows[-1]['title']=(rows[-1]['title'] or '')+keep(r[1])   # 件名の続きの行
    # 見出しの氏名の確認（名簿の人数と列の数）
    return cols,rows,hdr
def item(r,members):
    votes={}
    if not any(r['vs']): votes=None
    for m,v in zip(members,r['vs'] if votes is not None else []):
        if v: votes[str(m['seat'])]={'orig':v,'std':STD.get(v)}
        else: votes[str(m['seat'])]={'orig':None,'std':None}
    counts={}
    for v in (votes or {}).values():
        if v['std']: counts[v['std']]=counts.get(v['std'],0)+1
    res=r['res'] or ''
    m=re.match(r'^(.*?)(（[^）]*）)?$',res)
    return {'no':r['no'],'title':r['title'],'result_orig':res or None,'result_raw':res or None,'result_note':m.group(2) if m else None,
            'date_orig':r['date'],'counts':counts,'votes':votes,'check':None,'note':r.get('note')}
def main(write):
    d=json.load(open(P,encoding='utf-8'));n=0
    for s in d['sessions']:
        fs=[f for r in ROOTS for f in glob.glob(r+'/**/'+glob.escape(s['source']['file']),recursive=True)]
        if not fs: print('資料なし',s['label']);continue
        ms=s.get('members') or []
        try: cols,rows,hdr=parse(fs[0],ms)
        except Exception as e: print('読めない',s['label'],e);continue
        if not rows or not cols: print('表なし',s['label']);continue
        if len(cols)!=len(ms): print('名簿と列の数が違う',s['label'],len(ms),len(cols));continue
        # 見出しの氏名（縦書き・途中まで）が名簿の氏名と前方一致するか（全ページの見出しで）
        if not hdr or any(not all(h and nz(m.get('name')).startswith(h) for h,m in zip(hh,ms)) for hh in hdr):
            print('見出しの氏名が名簿と合わない',s['label'],hdr[0][:5] if hdr else None,[m.get('name') for m in ms][:5]);continue
        if any(r['title'] is None or r['res'] is None for r in rows):
            print('件名・結果の欠けた行あり',s['label'],[r['no'] for r in rows if r['title'] is None or r['res'] is None]);continue
        new=[item(r,ms) for r in rows]
        # 番号に「※」が付いた議案：表の下の注記（※番号…）を原文のまま note に
        foot=[l['text'].replace(' ','') for p_ in pdfplumber.open(fs[0]).pages for l in p_.extract_text_lines() if l['text'].strip().startswith('※')]
        for r,it in zip(rows,new):
            if r.get('star'):
                fn=[x for x in foot if nz(r['no']) in nz(x)]
                if fn: it['note']='原文の注記：'+'／'.join(fn)
        ex={it['no']:it for it in s['items']}
        bad=[]
        for it in new:
            o=ex.get(it['no'])
            if not o: continue
            ov={k:v['orig'] for k,v in (o.get('votes') or {}).items()};nv={k:v['orig'] for k,v in (it['votes'] or {}).items() if v['orig'] is not None}
            if {k:v for k,v in ov.items() if v is not None}!=nv: bad.append(it['no'])
        if bad: print('賛否が既存と違う',s['label'],bad[:5]);continue
        lost=[no for no in ex if no and no not in {it['no'] for it in new}]
        if lost: print('既存にあって表に無い',s['label'],lost);continue
        add=len(new)-len(s['items']);fixres=sum(1 for it in new if ex.get(it['no']) and nz(ex[it['no']].get('result_orig'))!=nz(it['result_orig']))
        if add or fixres or any(ex.get(it['no']) and nz(ex[it['no']].get('title'))!=nz(it['title']) for it in new):
            print(f"{s['label']}: 議案 {len(s['items'])}→{len(new)}（追加{add}） 結果の語を直す{fixres}")
            s['items']=new;n+=1
    print('作り直した会期',n)
    if write: json.dump(d,open(P,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
if __name__=='__main__': main('--write' in sys.argv)
