"""各務原市「賛否が分かれた議案一覧」(横向き・記号が○×※欠の表) を読む。
使い方: python3 -I kakamigahara_old.py <out.json> <pdf>...   出力: セッション候補(list)"""
import sys,re,json,hashlib,collections,pdfplumber
SY={'○':'賛成','〇':'賛成','×':'反対','欠':'欠席','※':'議長','－':'議長','-':'議長','棄':'棄権'}
Z=str.maketrans('０１２３４５６７８９','0123456789')
def build(path):
    pdf=pdfplumber.open(path);sha=hashlib.sha256(open(path,'rb').read()).hexdigest();out=[]
    for pi,p in enumerate(pdf.pages):
        p=p.crop((max(0,p.bbox[0]),0,p.bbox[2],p.bbox[3]))
        ch=[c for c in p.chars if c['text'].strip()]
        syms=[c for c in ch if c['text'] in SY and c['x0']>150]
        rows=collections.defaultdict(list)
        for c in syms: rows[round(c['top']/3)].append(c)
        rws=sorted([sorted(v,key=lambda c:c['x0']) for v in rows.values() if len(v)>=15],key=lambda v:v[0]['top'])
        if not rws: continue
        n=len(rws[0]);cx=[(c['x0']+c['x1'])/2 for c in rws[0]]
        first=rws[0][0]['top']
        # 見出し（縦書きの氏名）: 最初の行より上、列ごとに文字を縦に連結
        gh=p.search('クラブ');gt=max([m['bottom'] for m in gh],default=0)
        hd=[c for c in ch if c['top']>gt-0.5 and c['top']<first-4 and c['top']>first-110 and c['x0']>150 and c['text'] not in SY]
        names=[]
        for x in cx:
            cs=sorted([c for c in hd if abs((c['x0']+c['x1'])/2-x)<3.2],key=lambda c:c['top']);names.append(''.join(c['text'] for c in cs))
        full=(p.extract_text() or '').translate(Z)
        mt=re.search(r'（令和(\d+|元)年(\d+)月(定例会|臨時会)）',full) 
        mdate=re.search(r'[（(]R(\d+)\.(\d+)\.(\d+)議決分',full)
        tops=[r[0]['top'] for r in rws];items=[]
        for k,r in enumerate(rws):
            lo=(tops[k-1]+tops[k])/2 if k else tops[k]-16;hi=(tops[k]+tops[k+1])/2 if k+1<len(tops) else tops[k]+16
            band=[c for c in ch if lo<=c['top']<hi and c['x1']<cx[0]-4]
            ls=collections.defaultdict(list)
            for c in band: ls[round(c['top']/3)].append(c)
            lines=[''.join(c['text'] for c in sorted(v,key=lambda c:c['x0'])) for _,v in sorted(ls.items())]
            noline=[l for l in lines if re.match(r'議第|市議第|請願|認第|専第|発議',l.replace(' ',''))]
            ln=noline[0] if noline else lines[0]
            m=re.match(r'((?:市)?議第[0-9０-９]+号|請願第[0-9０-９]+号|認第[0-9０-９]+号|専第[0-9０-９]+号)\s*(.*)',ln.translate(Z))
            no=m.group(1) if m else ''
            tl=[(m.group(2) if m else ln)] if noline else []
            above=[l for l in lines if l is not ln]
            # 折り返しの前後行を連結（行頭順）
            title=''.join(l for l in lines if l is not ln and False)
            idx=lines.index(ln);parts=lines[:idx]+[(m.group(2) if m else ln)]+lines[idx+1:]
            title=''.join(parts).replace(' ','')
            votes={};cnt=collections.Counter()
            for j,c in enumerate(r[:n]):
                s=SY[c['text']];votes[str(j+1)]={'orig':c['text'],'std':s};cnt[s]+=1
            items.append({'no':no.translate(Z),'title':title,'result_orig':None,'counts':dict(cnt),'votes':votes,'check':None if len(r)==n else f'記号数{len(r)}≠{n}'})
        out.append({'page':pi+1,'file':path.split('/')[-1],'sha256':sha,'names':names,'n':n,'head':full.split('\n')[0],'date':mdate.groups() if mdate else None,'items':items})
    return out
if __name__=='__main__':
    R=[]
    for f in sys.argv[2:]: R+=build(f)
    json.dump(R,open(sys.argv[1],'w'),ensure_ascii=False,indent=1)
    for r in R: print(r['file'][:12],r['n'],r['names'],r['head'][:40],r['date'],len(r['items']),[ (i['no'],i['title'][:12],i['check']) for i in r['items'][:2]])
