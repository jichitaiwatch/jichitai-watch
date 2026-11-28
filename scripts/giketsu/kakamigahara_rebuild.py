"""各務原市「賛否が分かれた議案一覧」PDF：令和3〜5年の7会期を文字の位置で読み直す（2026-11-28）。
以前の取り込みは ①「〇」（漢数字のゼロの形の賛成の記号）を記号と認めず、賛成が空欄になっていた
②2行の件名の議案を2件ずつ1件につないでいた（例「議第61号議第67号」、賛否は片方の議案のものだけ）。
読み方：番号（x<70）の行ごとに議案。賛否はその行の記号を、議員の列（記号の x 位置の22列）の最寄りに付ける。
件名は番号の行の上下（前後の議案の行との中間まで）にある、件名の欄（番号の右〜賛否の欄の左）の文字。
名簿は既存の会期の名簿。見出しの縦書きの氏名と列ごとに一致することを確かめる。
検証：既存の賛否が正しい会期（令和5年12月など）で、この読み方の結果が既存と一致することを確かめてから使う。
使い方: python3 -I kakamigahara_rebuild.py [--check] [--write]"""
import sys,os,re,json,glob,unicodedata,pdfplumber
H=os.path.dirname(os.path.abspath(__file__))
P=os.path.join(H,'..','..','data','giketsu','21','212130.json')
ROOTS=['/mnt/user-data/uploads/giketsu-batch','/mnt/user-data/uploads/giketsu-first']
SYM={'〇':'賛成','○':'賛成','×':'反対','－':'議長','-':'議長','ー':'議長','※':'議長','欠':'欠席','退':'退席','除':'除斥','棄':'棄権'}
NO=re.compile(r'^(議第|認第|請願第|市議第|諮第|承第|報第|発議第)[0-9０-９]+号')
def nz(s): return unicodedata.normalize('NFKC',re.sub(r'[\s　]','',s or ''))
def parse(path,members):
    n=len(members);items=[]
    for p in pdfplumber.open(path).pages:
        ws=p.extract_words()
        sy=[w for w in ws if w['text'] in SYM and w['x0']>250]
        first=min((w['top'] for w in ws if NO.match(w['text']) and w['x0']<70),default=None)
        if first is None: continue
        # 議員の列：見出しの縦書きの氏名の文字の x 位置（記号の位置は字形〇/○で数ptずれるので使わない）
        hc=[c for c in p.chars if 60<c['top']<first-4 and c['x0']>250 and re.match(r'[一-龥々ぁ-んァ-ヶー]',c['text'])]
        xs=sorted((c['x0']+c['x1'])/2 for c in hc)
        cols=[]
        for x in xs:
            if cols and x-cols[-1][-1]<6: cols[-1].append(x)
            else: cols.append([x])
        cols=[c for c in cols if len(c)>=2]          # 縦書きの氏名は2字以上（会派名の横書きの字は除く）
        cx=[sum(c)/len(c) for c in cols]
        heads=[''.join(ch['text'] for ch in sorted([c for c in hc if abs((c['x0']+c['x1'])/2-x)<4],key=lambda c:c['top'])) for x in cx]
        # 列ごとの氏名を名簿の氏名に当てる（並びではなく氏名で）
        bym={nz(m.get('name')):m for m in members}
        colm=[]
        for h in heads:
            hit=[m for nm,m in bym.items() if nm and nm in nz(h)]
            if len(hit)!=1: raise ValueError(f'見出しの氏名 {h} を名簿に当てられない')
            colm.append(hit[0])
        if len({id(m) for m in colm})!=len(colm): raise ValueError('同じ議員が2列に当たった')
        # 議案の行：番号、または番号の欄が「-」の行（修正案など。賛否の記号が同じ行にあるもの）
        lines=[w for w in ws if w['x0']<70 and (NO.match(w['text']) or (w['text'] in ('-','－') and sum(1 for t in sy if abs(t['top']-w['top'])<4)>=len(cx)//2))]
        lines.sort(key=lambda w:w['top'])
        L,R=70,min(cx)-12
        for i,w in enumerate(lines):
            top=w['top']
            lo=(lines[i-1]['top']+top)/2 if i else top-30
            hi=(top+lines[i+1]['top'])/2 if i+1<len(lines) else top+30
            title=''.join(t['text'] for t in sorted([t for t in ws if L<t['x0']<R and lo<t['top']<=hi and t is not w],key=lambda t:(round(t['top']),t['x0'])))
            title=re.split(r'議長は表決|（※）|※',title)[0]   # 表の下の凡例の文を件名に入れない
            vs={}
            for t in sy:
                if abs(t['top']-top)<4:
                    k=min(range(len(cx)),key=lambda j:abs(cx[j]-(t['x0']+t['x1'])/2))
                    if abs(cx[k]-(t['x0']+t['x1'])/2)>9: raise ValueError(f"記号 {t['text']} が議員の列から離れている")
                    key=str(colm[k]['seat'])
                    if key in vs: raise ValueError(f'同じ議員に記号が2つ {w["text"]}')
                    vs[key]={'orig':t['text'],'std':SYM[t['text']]}
            for k,m in enumerate(colm):
                if str(m['seat']) in vs: continue
                # 記号の無い列に縦書きで「議長は表決に加わりません」とある → 議長
                col=''.join(c['text'] for c in sorted([c for c in p.chars if c['top']>first-6 and abs((c['x0']+c['x1'])/2-cx[k])<5],key=lambda c:c['top']))
                vs[str(m['seat'])]={'orig':'議長は表決に加わりません','std':'議長'} if '議長は表決に加わ' in col else {'orig':None,'std':None}
            vs=dict(sorted(vs.items(),key=lambda kv:int(kv[0])))
            counts={}
            for v in vs.values():
                if v['std']: counts[v['std']]=counts.get(v['std'],0)+1
            items.append({'no':w['text'],'title':title,'result_orig':None,'counts':counts,'votes':vs,'check':None})
    return items
def main(check,write):
    d=json.load(open(P,encoding='utf-8'));n=0
    for s in d['sessions']:
        bad=any(v['orig'] is None for it in s['items'] for v in (it.get('votes') or {}).values()) or any(len(nz(it.get('no')))>8 for it in s['items'])
        if not bad and not check: continue
        fs=[f for r in ROOTS for f in glob.glob(r+'/**/'+glob.escape(s['source']['file']),recursive=True)]
        if not fs: print('資料なし',s['label']);continue
        try: items=parse(fs[0],s['members'])
        except Exception as e: print('読めない',s['label'],e);continue
        if not bad:
            same=len(items)==len(s['items']) and all(a['votes']=={k:v for k,v in b['votes'].items()} or {k:x['orig'] for k,x in a['votes'].items()}=={k:x['orig'] for k,x in b['votes'].items()} for a,b in zip(s['items'],items))
            print('検証',s['label'],'一致' if same else '不一致',len(s['items']),len(items))
            continue
        print(f"{s['label']}: 議案 {len(s['items'])}→{len(items)}")
        for it in items: print('   ',it['no'],it['title'][:50],''.join((v['orig'] or '_') for v in it['votes'].values()))
        s['items']=items;n+=1
    print('作り直した会期',n)
    if write: json.dump(d,open(P,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
if __name__=='__main__': main('--check' in sys.argv,'--write' in sys.argv)
