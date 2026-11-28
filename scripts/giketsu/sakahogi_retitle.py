"""坂祝町 議会だより：件名だけを読み直す（2026-11-28）。表の件名は「番号＋件名1行目」の次の行に続き（2行目）があり、
その後に概要（説明文）の行が同じ左端で並ぶ。以前の取り込みは1行目だけを件名にしていた。
件名が「について」等で終わるまで次の行をつなぐ（概要の行は件名が終わった後なので混ざらない）。
既存の件名が新しい件名の先頭部分と一致する議案だけ差し替える。使い方: python3 -I sakahogi_retitle.py [--write]"""
import sys,os,re,json,glob,unicodedata,pdfplumber
H=os.path.dirname(os.path.abspath(__file__))
KEY=re.compile(r'^(議案|認定|同意|発議|承認|報告|諮問|請願|陳情)第\s*([0-9０-９]+)\s*号\s*(.*)$')
END=re.compile(r'(について|ついて|予算|決算の認定|[)）]|決議|意見書|請願|協議|選任|任命|推薦)$')
Z=str.maketrans('０１２３４５６７８９','0123456789')
def titles(path):
    out={}
    for p in pdfplumber.open(path).pages:
        L=[l for l in p.extract_text_lines(return_chars=True)]
        for i,l in enumerate(L):
            m=KEY.match(l['text'].strip())
            if not m: continue
            no=f"{m.group(1)}第{m.group(2).translate(Z)}号";t=m.group(3).replace(' ','')
            if not t or t[0] in '◎△×':
                # 一覧形式（令和8年〜）：番号の行は「承認第1号 ◎承認」だけで、件名は番号の行の上下に（縦の中央そろえで）書かれている
                near=[x for x in L if abs(x['top']-l['top'])<=16 and x is not l and 100<x['x0']<140 and not KEY.match(x['text'].strip())]
                t=''.join(x['text'].replace(' ','') for x in sorted(near,key=lambda x:x['top']))
                t=unicodedata.normalize('NFKC',t);t=re.split(r'[◎△※]',t)[0]
                out.setdefault(no,t);continue
            x_title=None
            for c in l['chars']:
                if c['text'] not in '議案認定同意発議承認報告諮問請願陳情第号０１２３４５６７８９0123456789 ': x_title=c['x0'];break
            j=i+1
            while not END.search(t) and j<len(L) and L[j]['top']-L[i]['top']<62:
                nl=L[j]
                if x_title and abs(nl['x0']-x_title)<6 and not KEY.match(nl['text'].strip()):
                    seg=''.join(c['text'] for c in nl['chars'] if c['x0']<p.width*0.62 and c['text'] not in '◎△×╳○―－— ')
                    t+=seg
                j+=1
            t=unicodedata.normalize('NFKC',t)          # 既存データと同じ字形（全角英数→半角）にそろえる
            t=re.split(r'[◎△※]',t)[0]                  # 一覧形式：件名の後ろの議決結果の記号以降は件名ではない
            out.setdefault(no,t)
    return out
def main(write):
    P=os.path.join(H,'..','..','data','giketsu','21','215015.json');d=json.load(open(P,encoding='utf-8'));ch=0;left=[]
    for s in d['sessions']:
        fs=glob.glob('/mnt/user-data/uploads/giketsu-batch/**/'+glob.escape(s['source']['file']),recursive=True)
        if not fs: continue
        T=titles(fs[0])
        for it in s['items']:
            old=(it.get('title') or '').replace(' ','');new=T.get((it.get('no') or '').translate(Z))
            junk=(not old) or ('◎' in old) or ('△' in old)
            if new and new!=old and (junk or new.startswith(old[:max(6,len(old)-2)])):
                print(f"[{s['label']}] {it['no']}\n   旧: {old}\n   新: {new}");it['title']=new;ch+=1
            if not END.search((it.get('title') or '')): left.append((s['label'],it.get('no'),it.get('title')))
    print('changed',ch,'残り',len(left))
    for x in left: print('  ',x)
    if write: json.dump(d,open(P,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
if __name__=='__main__': main('--write' in sys.argv)
