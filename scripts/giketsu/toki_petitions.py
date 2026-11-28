"""土岐市「賛否状況」PDF：請願の行を議案として取り込む（2026-11-28）。
請願の番号は「５請願」「第１号」の2行に分かれて印字され、以前の取り込みは番号として認識できず、
請願の件名・賛否を前後の議案の件名につなげるか、注記の文から偽の議案を作っていた（請願の賛否が載っていなかった）。
読み方：番号の1行目（「N請願」）から2行目（「第N号」）までの帯の中で、件名の欄・賛否の欄・審査結果の欄を位置で分ける。
賛否は見出しの議席番号の位置に最も近い列に付ける。縦書きの「議 長」（結合されたセル）が掛かる列は議長。
使い方: python3 -I toki_petitions.py [--write]"""
import json,glob,re,os,sys,unicodedata,pdfplumber
H=os.path.dirname(os.path.abspath(__file__))
P=os.path.join(H,'..','..','data','giketsu','21','212121.json')
STD={'○':'賛成','〇':'賛成','×':'反対','欠':'欠席','棄':'棄権','除':'除斥'}
END=re.compile(r'(について|予算|[)）]|決議|意見書|請願|請願書|動議|選挙|条例|同意|承認|認定)$')
def nz(s): return unicodedata.normalize('NFKC',re.sub(r'[\s　]','',s or ''))
def blocks(path):
    out=[]
    for pi,p in enumerate(pdfplumber.open(path).pages):
        ws=p.extract_words(keep_blank_chars=False)
        seats=[(w['x0']+w['x1'])/2 for w in ws if re.fullmatch(r'[0-9]{1,2}',w['text']) and w['top']<115 and w['x0']>380]
        if len(seats)<10: continue
        xs=[]   # 議席番号の位置（左から1,2,…）
        for w in sorted([w for w in ws if re.fullmatch(r'[0-9]{1,2}',w['text']) and w['top']<115 and w['x0']>380],key=lambda w:w['x0']): xs.append((int(w['text']),(w['x0']+w['x1'])/2))
        sp=(xs[-1][1]-xs[0][1])/max(1,len(xs)-1);VL,VR=xs[0][1]-sp/2,xs[-1][1]+sp/2   # 賛否の欄の左右
        chair_x=[(w['x0']+w['x1'])/2 for w in ws if w['text'] in ('議','長') and VL<(w['x0']+w['x1'])/2<VR]
        ls=p.extract_text_lines()
        for i,l in enumerate(ls):
            m=re.match(r'^([0-9０-９]+|元)\s*請願',l['text'].strip())
            if not m or l['x0']>100: continue
            j=next((k for k in range(i+1,min(i+5,len(ls))) if re.match(r'^第\s*[0-9０-９]+\s*号',ls[k]['text'].strip()) and ls[k]['x0']<100),None)
            if j is None: continue
            y0,y1=l['top']-3,ls[j]['bottom']+3
            band=[w for w in ws if y0<=w['top']<=y1]
            title=''.join(w['text'] for w in sorted([w for w in band if 95<w['x0']<VL and w['text'] not in ('議','長')],key=lambda w:(round(w['top']),w['x0'])))
            res=''.join(w['text'] for w in sorted([w for w in band if w['x0']>=VR],key=lambda w:(round(w['top']),w['x0'])))
            vs={}
            for w in band:
                if VL<=(w['x0']+w['x1'])/2<VR and w['text'] in STD:
                    cx=(w['x0']+w['x1'])/2;seat=min(xs,key=lambda s:abs(s[1]-cx))[0];vs[str(seat)]={'orig':w['text'],'std':STD[w['text']]}
            for cx in chair_x:
                seat=min(xs,key=lambda s:abs(s[1]-cx))[0]
                if str(seat) not in vs: vs[str(seat)]={'orig':'議長','std':'議長'}
            no=re.sub(r'\s','',m.group(0))+re.sub(r'\s','',re.match(r'^第\s*[0-9０-９]+\s*号',ls[j]['text'].strip()).group(0))
            prev=None
            for k in range(i-1,-1,-1):
                mm=re.match(r'^(議第|諮第|議題)\s*[0-9０-９]+\s*号',ls[k]['text'].strip())
                if mm and ls[k]['x0']<100: prev=nz(mm.group(0));break
            out.append({'page':pi,'no':no,'title':title,'result':res,'votes':dict(sorted(vs.items(),key=lambda kv:int(kv[0]))),'prev':prev})
    return out
def main(write):
    d=json.load(open(P,encoding='utf-8'));add=0
    for s in d['sessions']:
        fs=glob.glob('/mnt/user-data/uploads/giketsu-*/**/'+glob.escape(s['source']['file']),recursive=True)
        if not fs: continue
        for b in blocks(fs[0]):
            if any(nz(it.get('no'))==nz(b['no']) for it in s['items']): continue
            n=len(s['members']);got=len(b['votes'])
            blank=[str(m['seat']) for m in s['members'] if str(m['seat']) not in b['votes'] and not m.get('vacant')]
            # 空欄：説明のない空白は std null（土岐市の既存の扱い）。この請願を名指す注記に「○○議員は採決を棄権」があり、姓が一致すれば棄権
            fn=''.join(l['text'] for p_ in pdfplumber.open(fs[0]).pages for l in p_.extract_text_lines() if '※' in l['text'] and nz(b['no'])[-6:] in nz(l['text']))
            ab=re.findall(r'([一-龥々]+)議員は採決を棄権',fn)
            for k in blank:
                nm=next((m['name'] for m in s['members'] if str(m['seat'])==k),'') or ''
                b['votes'][k]={'orig':None,'std':'棄権'} if any(nm.startswith(a) for a in ab) else {'orig':None,'std':None}
            blank=[k for k in blank if b['votes'][k]['std'] is None]
            b['votes']=dict(sorted(b['votes'].items(),key=lambda kv:int(kv[0])))
            # 議長の列は同じ会期の他の議案と同じか
            ch=[k for it2 in s['items'] for k,v in (it2.get('votes') or {}).items() if v.get('std')=='議長']
            mine=[k for k,v in b['votes'].items() if v['std']=='議長']
            if ch and mine and max(set(ch),key=ch.count)!=mine[0]: print('  !! 議長の列が他の議案と違う',s['label'],b['no'],mine,max(set(ch),key=ch.count))
            counts={}
            for v in b['votes'].values():
                if v['std']: counts[v['std']]=counts.get(v['std'],0)+1
            it={'no':b['no'],'title':b['title'],'result_orig':b['result'],'counts':counts,'check':('空欄の議席:'+','.join(blank)) if blank else None,'votes':b['votes']}
            # 偽の議案（注記の文から作られたもの・番号が重複）を除く
            bogus=[x for x in s['items'] if nz(x.get('no'))==nz(b['prev'] or '') and x is not next((y for y in s['items'] if nz(y.get('no'))==nz(b['prev'] or '')),None)]
            for x in bogus: print('  偽の議案を除く',s['label'],x['no'],x['title'][:40]);s['items'].remove(x)
            # 直前の議案の件名に請願の文がつながっていれば切る
            pos=next((k for k,x in enumerate(s['items']) if nz(x.get('no'))==(b['prev'] or '')),len(s['items'])-1)
            pv=s['items'][pos]
            for frag in (re.sub(r'\s','',b['no'].split('第')[0]),b['title'][:8]):
                t=pv.get('title') or ''
                if frag and frag in t and t.index(frag)>4:
                    cut=t[:t.index(frag)]
                    if END.search(cut): print('  直前の件名を切る',pv['no'],t[:60],'→',cut);pv['title']=cut
            s['items'].insert(pos+1,it);add+=1
            print(s['label'],b['no'],'←',b['prev'],b['title'],b['result'],''.join(v['orig'] or '_' for v in b['votes'].values()),it['check'])
    print('追加した請願',add)
    if write: json.dump(d,open(P,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
if __name__=='__main__': main('--write' in sys.argv)
