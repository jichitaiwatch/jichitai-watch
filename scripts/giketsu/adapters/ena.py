"""恵那市議会だより「議決結果（採決が分かれたもの）」。○×、議長・除斥は文字、名前は縦書き2段。
使い方: python3 -I ena.py <出力json> <pdf>"""
import sys,re,json,hashlib,os,collections,pdfplumber
def run(path):
    out=[]
    with pdfplumber.open(path) as pdf:
        for pi,p in enumerate(pdf.pages):
            ws=p.extract_words()
            lines=collections.defaultdict(list)
            for w in ws: lines[round(w['top']/4)].append(w)
            rows=[]
            for k in sorted(lines):
                l=sorted(lines[k],key=lambda w:w['x0'])
                sy=[w for w in l if w['text'] in('○','×','〇','◯')]
                if len(sy)>=10: rows.append((min(w['top'] for w in sy),sy,l))
            tab=None
            for idx,(ry,sy,l) in enumerate(rows):
                if tab is None or ry-tab['last']>60:
                    band=[c for c in p.chars if ry-62<c['top']<ry-3 and c['x0']>sy[0]['x0']-40 and c['text'].strip()]
                    cl=collections.defaultdict(list)
                    for c in band: cl[round((c['x0']+c['x1'])/2/3)].append(c)
                    cols=[];nms=[]
                    for k in sorted(cl):
                        cs=cl[k]
                        if len(cs)>=2 and (cs[0]['x1']-cs[0]['x0'])>5:
                            cs=sorted(cs,key=lambda c:c['top']);cx=sum((c['x0']+c['x1'])/2 for c in cs)/len(cs)
                            if cols and cx-cols[-1]<6: continue
                            cols.append(cx);nms.append(''.join(c['text'] for c in cs))
                    tab={'cols':cols,'names':nms,'last':ry}
                tab['last']=ry
                cols=tab['cols']
                vals=[]
                for cx in cols:
                    s=[w for w in sy if abs((w['x0']+w['x1'])/2-cx)<=4]
                    if s: vals.append(s[0]['text'].replace('〇','○').replace('◯','○'));continue
                    ch=''.join(c['text'] for c in p.chars if abs((c['x0']+c['x1'])/2-cx)<=4 and ry-4<c['top']<ry+22 and c['text'] in '議長除斥欠－−-ー〇◯')
                    vals.append(('○' if ch in ('〇','◯') else '欠' if ch=='欠' else '－' if ch in ('－','−','-','ー') else '議長' if ch in('議','長','議長') else '除斥' if ch in('除','斥','除斥') else ('?' if not ch else ch)))
                left=[w for w in ws if w['x1']<cols[0]-8 and ry-12<=w['top']<ry+24 and w['x0']>40]
                mx=min([w['x0'] for w in left if len(w['text'])>=4] or [0])
                left=[w for w in left if w['x0']>=mx-3]
                title=''.join(w['text'] for w in sorted(left,key=lambda w:(round(w['top']/4),w['x0'])))
                out.append({'page':pi+1,'title':title,'names':tab['names'],'vals':vals})
    return out
if __name__=='__main__':
    o=run(sys.argv[2]);json.dump(o,open(sys.argv[1],'w'),ensure_ascii=False,indent=1)
    for r in o: print(r['page'],r['title'][:30],len(r['names']),r['names'][:3],''.join(r['vals']))
