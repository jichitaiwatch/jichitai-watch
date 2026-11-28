"""関市議会だより「本会議で賛否が分かれた議案」（○×欠ー の文字表・名前は縦書き）。
使い方: python3 -I seki.py <出力json> <pdf> <号>"""
import sys,re,json,hashlib,os,pdfplumber
S=set('○×◎欠ー－-')
def run(path):
    out=[];seen=[]
    with pdfplumber.open(path) as pdf:
        for pi,p in enumerate(pdf.pages):
            ws=p.extract_words()
            lines={}
            for w in ws: lines.setdefault(round(w['top']/3),[]).append(w)
            rows=[]
            for k in sorted(lines):
                l=sorted(lines[k],key=lambda w:w['x0'])
                sy=[w for w in l if w['text'] in S]
                if len(sy)>=15 and sum(1 for w in sy if w['text'] in '○×')>=8: rows.append((min(w['top'] for w in sy),sy))
            res=[]
            for idx,(ry,sy) in enumerate(rows):
                cols=[(w['x0']+w['x1'])/2 for w in sy]
                first=(idx==0 or ry-rows[idx-1][0]>70)
                if first:
                    cand=[c for c in p.chars if ry-52<c['top']<ry-4 and c['text'].strip()]
                    names=[]
                    for cx in cols:
                        cs=sorted([c for c in cand if abs((c['x0']+c['x1'])/2-cx)<=4.5],key=lambda c:c['top'])
                        names.append(''.join(c['text'] for c in cs))
                else: names=None
                hl=[e for e in p.edges if e['orientation']=='h' and abs(e['top']-ry)<20 and e['x1']-e['x0']>60 and e['x0']<cols[0]-60]
                left=min([e['x0'] for e in hl]) if hl else cols[0]-190
                nxt=rows[idx+1][0] if idx+1<len(rows) else ry+40
                top=ry-14; bot=min(nxt-14,ry+30)
                titlew=[w for w in ws if left-2<=w['x0'] and w['x1']<cols[0]-8 and top<=w['top']<bot]
                title=' '.join(w['text'] for w in sorted(titlew,key=lambda w:(round(w['top']/4),w['x0'])))
                if names is None: hx=res[-1]['hx'];names=res[-1]['hnames']
                else: hx=cols;res_h=names
                xs=[(w['x0']+w['x1'])/2 for w in sy]
                votes=[]
                for x,w in zip(xs,sy):
                    j=min(range(len(hx)),key=lambda j:abs(hx[j]-x))
                    votes.append((names[j] if abs(hx[j]-x)<=4.5 else '?',w['text']))
                res.append({'ry':ry,'hx':hx,'hnames':names,'votes':votes,'orig':[w['text'] for w in sy],'names':names,'title':title,'page':pi+1})
            for r in res:
                sig=(tuple(r['orig']),r['title'])
                if sig in seen: continue
                seen.append(sig);out.append(r)
    return out
if __name__=='__main__':
    o=run(sys.argv[2]);json.dump(o,open(sys.argv[1],'w'),ensure_ascii=False,indent=1)
    for r in o: print(r['page'],r['title'][:40],len(r['orig']),''.join(r['orig']),r['names'][:4])
