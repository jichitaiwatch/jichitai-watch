"""高山市議会ぎかいだより「議案賛否一覧」（○×●の文字表・名前は縦書き）。賛否が分かれた議案のみ議員別。
使い方: python3 -I takayama.py <出力json> <pdf> <号ラベル>"""
import sys,re,json,hashlib,os,pdfplumber
SYM='○●×✕'
def run(path,label):
    out=[];sha=hashlib.sha256(open(path,'rb').read()).hexdigest()
    with pdfplumber.open(path) as pdf:
        for pi,p in enumerate(pdf.pages):
            ws=p.extract_words(keep_blank_chars=False)
            import collections
            ccnt=collections.Counter(c['text'] for c in p.chars if re.fullmatch(r'\(cid:\d+\)',c['text']))
            ccnt={k:v for k,v in ccnt.items() if v>=15}
            if ccnt and not any(w['text'] in tuple(SYM) for w in ws):
                top=sorted(ccnt,key=lambda k:-ccnt[k])
                mp={top[0]:'○'}
                if len(top)>1: mp[top[1]]='●'
                ws=[w for w in ws if not re.search(r'\(cid:',w['text'])]+[{'text':mp[c['text']],'x0':c['x0'],'x1':c['x1'],'top':c['top'],'bottom':c['bottom']} for c in p.chars if c['text'] in mp]
            # 行: top でまとめ、記号 >=10
            lines={}
            for w in ws: lines.setdefault(round(w['top']/3),[]).append(w)
            rows=[]
            for k in sorted(lines):
                l=sorted(lines[k],key=lambda w:w['x0'])
                sy=[w for w in l if w['text'] in tuple(SYM)]
                if len(sy)>=10: rows.append((min(w['top'] for w in sy),l,sy))
            prev=0
            for ry,l,sy in rows:
                import collections
                cnt=collections.Counter(round(e['top']) for e in p.edges if e['orientation']=='h')
                hz=sorted(t for t,n in cnt.items() if n>=8 and t<ry-1)
                e1=hz[-1];e2=hz[-2]
                segs=sorted({(round(e['x0'],1),round(e['x1'],1)) for e in p.edges if e['orientation']=='h' and abs(e['top']-e1)<1.5})
                segs=[g for g in segs if g[1]-g[0]<40]
                segs=[g for i,g in enumerate(segs) if i==0 or g[0]-segs[i-1][0]>5]
                lab=''.join(w['text'] for w in l if w['text'] not in tuple(SYM) and w['x0']<segs[0][0])
                names=[];orig=[]
                for x0,x1 in segs:
                    cs=sorted([c for c in p.chars if e2-1<c['top']<e1 and x0-1<=(c['x0']+c['x1'])/2<=x1+1 and c['text'].strip()],key=lambda c:c['top'])
                    names.append(''.join(c['text'] for c in cs))
                    if os.environ.get('NAMES_JSON') and '(cid' in names[-1]: names[-1]=''
                    sy1=[w['text'] for w in l if w['text'] in ('○','●','×','✕','退','欠') and x0-1<=(w['x0']+w['x1'])/2<=x1+1]
                    if sy1: orig.append(sy1[0])
                    else:
                        nm=names[-1]
                        mm=re.search(r'([^\s「」※。、]{1,4})議長は採決に加わり',(p.extract_text() or '').replace('\n',''))
                        orig.append('／' if (mm and nm and nm.startswith(mm.group(1)[-len(nm.split()[0]) if False else -2:]) or (mm and mm.group(1) in nm)) else '?')
                prev=ry+6
                if os.environ.get('NAMES_JSON') and all(not x for x in names): names=json.loads(os.environ['NAMES_JSON'])
                if sum(len(re.sub('[○●×✕退欠／?]','',x)) for x in names)<4 and out and out[-1]['page']==pi+1: names=out[-1]['names']
                notes=[m for m in re.findall(r'※[^※]*?(?:ません。|ます。|です。)',(p.extract_text() or '').replace('\n',''))]
                out.append({'notes':notes,'page':pi+1,'label':lab,'names':names,'orig':orig})
                prev=ry+6
    return out,sha
if __name__=='__main__':
    o,sha=run(sys.argv[2],sys.argv[3]);json.dump(o,open(sys.argv[1],'w'),ensure_ascii=False,indent=1)
    for r in o: print(r['page'],r['label'],len(r['names']),r['names'],''.join(r['orig']))
