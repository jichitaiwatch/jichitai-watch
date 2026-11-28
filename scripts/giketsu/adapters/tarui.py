"""垂井町議会「会議結果」（会期ごとの議案番号・件名・議決日・結果の表。文字層あり。議員別の賛否なし＝議決結果のみ）。
使い方: python3 -I tarui.py <出力json> <pdf>..
件名は番号行の直前の行群。直前の議案の説明文（「。」で終わる行）より後を件名とする。"""
import sys,re,json,hashlib,os,pdfplumber
Z=str.maketrans('０１２３４５６７８９','0123456789')
def _sp(w): return r'\s*'.join(w)
RES='('+'|'.join(_sp(w) for w in ['原案可決','修正可決','可決','承認','認定','報告','同意','否決','不承認','不同意','不採択','採択','委員会付託','継続審査','撤回','選挙確定','当選'])+')'
NO=re.compile(r'^(報告第|議第|議案第|発議第|請願第|陳情第|同意第|諮問第|認定第|承認第|選第|発委第|意見書案第)([0-9]+)号\s*(.*?)\s*((?:[0-9]+月[0-9]+日)|[－―ー-])\s*'+RES+r'\s*$')
def label(t):
    t=t.translate(Z)
    m=re.search(r'(令和|平成)(元|\d+)年第(\d+)回垂井町議会(定例会|臨時会)',t)
    return f'{m.group(1)}{m.group(2)}年第{m.group(3)}回{m.group(4)}' if m else None
def run(path):
    pdf=pdfplumber.open(path)
    lines=[]
    for pg in pdf.pages: lines+= [l.strip() for l in (pg.extract_text() or '').split('\n') if l.strip()]
    lab=label(lines[0]) if lines else None
    items=[];buf=[]
    for ln in lines[1:]:
        t=ln.translate(Z)
        if t.startswith('（会期') or t.startswith('議案番号') or re.match(r'^\d+$',t) or t.startswith('(会期'): continue
        m=NO.match(t)
        if m:
            kind,num,mid,date,res=m.groups();res=re.sub(r'\s+','',res)
            # 件名: buf のうち最後の「。」終わりの行より後
            k=max([i for i,b in enumerate(buf) if b.endswith('。') or b.endswith('。）')]+[-1])
            title=''.join(b for b in buf[k+1:] if not re.match(r'^(契約相手方|契約の?金額|契約の方法|工期|契約の相手方)',b.translate(Z)))
            extra=mid.strip()
            items.append({'no':f'{kind}{num}号','title':title,'result_orig':res,'date':date if date not in '－―ー-' else None,'counts':None,'votes':None,'check':None,'_mid':extra})
            buf=[]
        else: buf.append(ln)
    for it in items:
        chk=None
        if not it['title']: chk='件名を読み取れず'
        elif len(it['title'])>80 or '：' in it['title']: chk='件名に説明文が混入している可能性'
        if it['_mid'] and not chk: chk=None
        it['check']=chk;del it['_mid']
    return {'label':lab,'source':{'file':os.path.basename(path),'format':'text-pdf-table','sha256':hashlib.sha256(open(path,'rb').read()).hexdigest(),'kind':'垂井町議会ホームページ「会議結果」','fetched_at':'2026-11-22'},'members':[],'items':items}
if __name__=='__main__':
    ss=[]
    for f in sys.argv[2:]:
        s=run(f);ss.append(s)
        print(os.path.basename(f)[:30],s['label'],len(s['items']),sum(1 for i in s['items'] if i['check']),flush=True)
    json.dump({'council':'垂井町議会','sessions':ss},open(sys.argv[1],'w'),ensure_ascii=False,indent=1)
