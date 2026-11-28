import pdfplumber,sys,re,json,glob,os,unicodedata
SYM={'〇':'賛成','○':'賛成','×':'反対','除':'除斥','退':'退席','欠':'欠席','－':'議長','―':'議長','-':'議長','ー':'議長'}
def parse(path):
    pdf=pdfplumber.open(path)
    out={'file':os.path.basename(path),'pages':[],'title':None,'legend':None,'parties':{},'items':[],'warn':[]}
    cols=None;names={};party={};pagecols={}
    for pi,p in enumerate(pdf.pages):
        ws=p.extract_words(); ch=[c for c in p.chars if c['text'].strip()]
        txt=p.extract_text() or ''
        if pi==0:
            m=re.search(r'（(.+?)）',txt.split('\n')[0]);out['title']=m.group(1) if m else txt.split('\n')[0]
            lg=[l for l in txt.split('\n') if l.strip().startswith('賛成は')];out['legend']=lg[0].strip() if lg else None
            for l in txt.split('\n'):
                if '：' in l and '略称' not in l and '賛成' not in l and '議案' not in l:
                    for a,b in re.findall(r'(\S+?)：(\S+)',l): out['parties'][a]=b
        sb=[w for w in ws if w['text'].startswith('議席番号')]
        seat=[w for w in ws if sb and re.fullmatch(r'\d+',w['text']) and abs(w['top']-sb[0]['top'])<4 and w['x0']>sb[0]['x1']-1]
        hdr=[w for w in ws if w['text'].startswith('議案等の番号')]
        if seat and hdr:
            seat.sort(key=lambda w:w['x0'])
            cols=[((w['x0']+w['x1'])/2,int(w['text'])) for w in seat]
            hy=hdr[0]['top']; sy=seat[0]['bottom']
            par=[c for c in ch if c['text']=='(' and c['top']>hy and c['x0']>cols[0][0]-8]
            py=min(c['top'] for c in par)
            nm={};ptmp={}
            def near(x):
                return min(cols,key=lambda c:abs(c[0]-x))
            for c in ch:
                if c['x0']<cols[0][0]-8: continue
                x=(c['x0']+c['x1'])/2; cc=near(x)
                if abs(cc[0]-x)>6: continue
                if sy<c['top']<py-1: nm.setdefault(cc[1],[]).append(c)
            pn={s:''.join(c['text'] for c in sorted(v,key=lambda c:c['top'])) for s,v in nm.items()}
            for s,v in pn.items():
                if s not in names or len(v.replace(' ','').replace('\u3000',''))>len(names[s].replace(' ','').replace('\u3000','')): names[s]=v
            # parties: from py to first data row
            res=[w for w in ws if w['x0']>320 and w['x1']<365 and w['text'] in('可決','否決','承認','同意','採択','不採択','認定','不承認','不同意','原案可決','撤回','閉会中継続審査','継続審査','不認定','修正可決','否認') and w['top']>py]
            firstres=min([w['top'] for w in res],default=10**6)
            # party rows end where first result row begins, but party/ 議決結果 label region
            for c in ch:
                if c['x0']<cols[0][0]-8 or not(py-1<c['top']<firstres-6): continue
                x=(c['x0']+c['x1'])/2; cc=near(x)
                if abs(cc[0]-x)>6: continue
                if c['text'] in '()（）': continue
                ptmp.setdefault(cc[1],[]).append(c)
            for s,v in ptmp.items(): party.setdefault(s,''.join(c['text'] for c in sorted(v,key=lambda c:c['top'])))
            pagecols[pi]=[c[1] for c in cols]
            out['pages'].append({'p':pi,'seats':len(cols)})
        if cols is None: out['warn'].append(f'p{pi} no header');continue
        # result rows
        resw=[w for w in ws if w['x0']>320 and w['x1']<cols[0][0]-4 and w['top']>py and not re.fullmatch('[議決結果]+',w['text']) ]
        resw=[w for w in resw if w['top']>firstres-3] if False else resw
        resw.sort(key=lambda w:w['top'])
        # collapse words on same row
        rowsR=[];
        for w in resw:
            if rowsR and abs(rowsR[-1]['top']-w['top'])<4: rowsR[-1]['text']+=w['text']
            else: rowsR.append(dict(w))
        for i,r in enumerate(rowsR):
            lo=(rowsR[i-1]['top']+r['top'])/2 if i else r['top']-14
            hi=(r['top']+rowsR[i+1]['top'])/2 if i+1<len(rowsR) else r['top']+16
            # title & number words
            left=[w for w in ws if w['x1']<r['x0']-1 and lo-1<=w['top']<hi+1 and w['top']>py]
            num=''.join(w['text'] for w in sorted([w for w in left if w['x0']<90],key=lambda w:(round(w['top']/3),w['x0'])))
            tit=''.join(w['text'] for w in sorted([w for w in left if w['x0']>=90],key=lambda w:(round(w['top']/3),w['x0'])))
            # symbols
            sy_={}
            for c in ch:
                if c['x0']>cols[0][0]-8 and abs((c['top']+c['bottom'])/2-(r['top']+r['bottom'])/2)<5:
                    x=(c['x0']+c['x1'])/2; cc=min(cols,key=lambda q:abs(q[0]-x))
                    if abs(cc[0]-x)<6: sy_[cc[1]]=c['text']
            if not sy_ and out['items'] and out['items'][-1]['page']==pi:
                prev=out['items'][-1]; prev['title']+=tit; prev['result']+=r['text']; continue
            out['items'].append({'page':pi,'no':num,'title':tit,'result':r['text'],'sym':sy_})
    out['names']=names;out['party']=party;out['pagecols']=pagecols
    return out
if __name__=='__main__':
    for f in sorted(glob.glob('/mnt/user-data/uploads/gifu-shi-sanpi/*.pdf')):
        o=parse(f)
        from collections import Counter
        cnt=Counter(v for it in o['items'] for v in it['sym'].values())
        print(o['file'],o['title'],'pages',len(o['pages']),'seats',len(o['names']),'items',len(o['items']),dict(cnt),o['warn'])
    json.dump(o,open('last.json','w'),ensure_ascii=False)
