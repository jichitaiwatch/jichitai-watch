"""土岐市「賛否状況」PDFの表の下の注記（※欠席・棄権・除斥の説明）を、注記が名指す議案の note に原文のまま載せる（2026-11-28）。
以前の取り込みは注記を最後の議案の件名に途中までつなげていた（件名は retitle_cells.py で表のセルから読み直した）。
注記の意味（※＝欠席など）は既存の取り込みで賛否の std に反映済み。ここでは説明の原文を議案に付けるだけ（賛否は変えない）。
名指しの読み方：「議第A号～議第B号」は A〜B の全部、「議第A号」「請願第A号」は その議案。注記に番号が無いものは付けない。
使い方: python3 -I toki_footnotes.py [--write]"""
import json,glob,re,os,sys,unicodedata,pdfplumber
H=os.path.dirname(os.path.abspath(__file__))
P=os.path.join(H,'..','..','data','giketsu','21','212121.json')
def nz(s): return unicodedata.normalize('NFKC',re.sub(r'[\s　]','',s or ''))
def notes(path):
    out=[];cur=None
    for p in pdfplumber.open(path).pages:
        for l in p.extract_text_lines():
            t=l['text'].strip()
            if re.match(r'^[0-9０-９元]+請願第[0-9０-９]+号は請願項目',t):
                cur={'x':l['x0'],'top':l['top'],'text':t};out.append(cur)
            elif re.match(r'^※\s*[0-9０-９]?\s*[^○×〇]',t) and not re.match(r'^※(\s*[○×〇※])+',t) and len(re.sub(r'[○×〇※\s]','',t))>6:
                cur={'x':l['x0'],'top':l['top'],'text':t};out.append(cur)
            elif cur and abs(l['x0']-cur['x'])<20 and 0<l['top']-cur['top']<16 and not t.startswith('議'):
                cur['text']+=t;cur['top']=l['top']
            else: cur=None if (cur and l['top']-cur['top']>16) else cur
    return [re.sub(r'\s+','',n['text']) for n in out]
def refs(text):
    t=nz(text);got=set()
    for a,b in re.findall(r'議第(\d+)号[～~〜]議第(\d+)号',t): got|={f'議第{i}号' for i in range(int(a),int(b)+1)}
    for a in re.findall(r'(議第\d+号|請願第\d+号)',t): got.add(a)
    for a,b in re.findall(r'議第(\d+)号・(\d+)号',t): got.add(f'議第{b}号')
    return got
def main(write):
    d=json.load(open(P,encoding='utf-8'));n=0
    for s in d['sessions']:
        fs=glob.glob('/mnt/user-data/uploads/giketsu-*/**/'+glob.escape(s['source']['file']),recursive=True)
        if not fs: continue
        for txt in notes(fs[0]):
            rs=refs(txt)
            if not rs: continue
            for it in s['items']:
                if nz(it.get('no')) in rs or any(r.startswith('請願') and nz(it.get('no')).endswith(r) and re.sub(r'請願.*','',nz(it.get('no')))==re.sub(r'請願.*','',re.search(r'([0-9]+|元)?'+r,nz(txt)).group(0) if re.search(r'([0-9]+|元)?'+r,nz(txt)) else '') for r in rs):
                    note='原文の注記：'+txt
                    if note not in (it.get('note') or ''):
                        it['note']=((it.get('note')+'／') if it.get('note') else '')+note;n+=1
            print(s['label'],len(rs),txt[:70])
    print('注記を付けた議案',n)
    if write: json.dump(d,open(P,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
if __name__=='__main__': main('--write' in sys.argv)
