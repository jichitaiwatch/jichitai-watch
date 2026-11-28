"""垂井町ホームページ「会議結果」PDF：件名だけを読み直す（2026-11-28）。
表は「議案の行」と「概要の行（番号なし）」が交互に並ぶ。以前の取り込みは概要の行（説明文・契約の相手方と金額・選挙の当選人）を
前後の議案の件名につなげていた。罫線のセル（extract_tables）で、番号のある行の件名のセルだけを読む。
番号・議決結果が既存と一致する議案だけ件名を差し替える（推定で合わせない）。使い方: python3 -I tarui_retitle.py [--write]"""
import sys,os,re,json,glob,pdfplumber
H=os.path.dirname(os.path.abspath(__file__))
Z=str.maketrans('０１２３４５６７８９','0123456789')
def n(s): return re.sub(r'[\s　]','',s or '').translate(Z)
def keep(s): return re.sub(r'[\s　]','',s or '')   # 件名は字形を変えない（全角数字のまま）
END=re.compile(r'(について|予算|[)）]|決議|意見書|請願|請願書|動議|選挙|の件|報告)$')
def rows(path):
    out=[];pend=None
    for p in pdfplumber.open(path).pages:
        for t in p.extract_tables():
            for r in t:
                if not r or len(r)<3: continue
                no=n(r[0])
                if re.match(r'(議第|報告第|請願第|発議第|選第|同意第|承認第|諮問第|認定第|陳情第)\d+号$',no):
                    pend={'no':no,'title':keep(r[1]),'result':n(r[-1])};out.append(pend)
                elif pend and not r[0] and r[1] and r[-1] is None and not END.search(n(pend['title'])) and n(r[1]) and not re.search(r'(もの。|もの)$',n(r[1])):
                    pend['title']+=keep(r[1])     # 件名がページ・行をまたいで続く場合
    return out
def main(write):
    P=os.path.join(H,'..','..','data','giketsu','21','213616.json');d=json.load(open(P,encoding='utf-8'))
    ch=0;left=[]
    for s in d['sessions']:
        if '会議結果' not in (s['source'].get('kind') or ''): continue
        fs=glob.glob('/mnt/user-data/uploads/giketsu-batch/**/'+glob.escape(s['source']['file']),recursive=True)
        if not fs: left.append((s['label'],'資料なし'));continue
        R={r['no']:r for r in rows(fs[0])}
        for it in s['items']:
            r=R.get(n(it.get('no')))
            if not r: continue
            if n(it.get('result_orig'))!=r['result']: left.append((s['label'],it.get('no'),'結果不一致'));continue
            if r['title'] and r['title']!=keep(it.get('title')):
                print(f"[{s['label']}] {it.get('no')}\n   旧: {it.get('title','')[:100]}\n   新: {r['title'][:100]}");it['title']=r['title'];ch+=1
            if not END.search(it.get('title') or ''): left.append((s['label'],it.get('no'),it.get('title')))
    print('changed',ch);print('残り',len(left))
    for x in left: print('  ',x)
    if write: json.dump(d,open(P,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
if __name__=='__main__': main('--write' in sys.argv)
