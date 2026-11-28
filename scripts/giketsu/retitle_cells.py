"""罫線の表（セル）から件名と番号を読み直す汎用の部品（2026-11-28）。
文字の位置で列を切る取り込みは、件名の先頭の字が番号の列に入る・2行の件名が交互に混ざる等の崩れを起こす。
罫線のある表は pdfplumber の extract_tables でセルごとに読むと、件名がセルの中で正しい順に並ぶ。
差し替えは「番号の数字・議決結果・賛否の記号の並び」がすべて既存と一致する議案だけ（賛否は変えない・推定で合わせない）。
使い方: python3 -I retitle_cells.py <area_code> [--write] [--no]   --no は番号（議案の種類つき）も表の値に直す"""
import sys,os,re,json,glob,unicodedata,difflib,pdfplumber
H=os.path.dirname(os.path.abspath(__file__))
ROOTS=['/mnt/user-data/uploads/giketsu-batch','/mnt/user-data/uploads/giketsu-first']
NUM=re.compile(r'^(議案|発委|発議|承認|認定|同意|諮問|報告|請願|陳情|議|承|認|同|諮|報|請|陳|発|選|市議)?第?([0-9]+)号(議案)?$')
END=re.compile(r'(について|予算|[)）]|決議|意見書|請願|請願書|陳情|動議|選挙|条例|の件|報告|任命|選任|同意|承認|認定)$')
Z=str.maketrans('０１２３４５６７８９','0123456789')
SYM=set('○〇×欠棄除－-・退')
def nz(s): return unicodedata.normalize('NFKC',re.sub(r'[\s　]','',s or ''))
def keep(s): return re.sub(r'[\s　]','',s or '')
RES=re.compile(r'^(可|否|可決|否決|原案可決|修正可決|採択|不採択|同意|不同意|承認|不承認|認定|不認定|継続審査|継続調査|撤回|取下げ|一部採択|趣旨採択|結果報告|報告|選挙|当選)')
def rows(path):
    out=[]
    for p in pdfplumber.open(path).pages:
        for t in p.extract_tables():
            tcol=None
            for r in t:
                cells=[c for c in r]
                ix=next((i for i,c in enumerate(cells) if c and NUM.match(nz(c))),None)
                if ix is None:
                    # 番号の欄が空・「委員会提出」等の行：議決結果の欄があれば番号なしの議案として読む（懲罰・付帯決議など）
                    if tcol is not None and tcol+1<len(cells) and cells[tcol] and RES.match(nz(cells[tcol+1])):
                        ix=tcol-1
                    elif tcol is None and (j:=next((i for i in range(1,len(cells)-1) if cells[i] and nz(cells[i]) and cells[i+1] and RES.match(nz(cells[i+1]))),None)):
                        ix=j-1
                    else:
                        # 番号のない行：直前の議案の件名が終わっていなければ続き（ページをまたぐ件名）
                        tx=[keep(c) for c in cells if c and not set(nz(c))<=SYM]
                        if out and len(tx)==1 and not END.search(nz(out[-1]['title'])):
                            out[-1]['title']+=tx[0]
                        continue
                rest=cells[ix+1:]
                # 件名のセル：かな・漢字を4字以上含み、日付や数だけではないもの（議決日の列を件名と取り違えない）
                ti=next((i for i,c in enumerate(rest) if c and len(re.findall(r'[一-龥ぁ-んァ-ヶ]',c))>=4 and not re.fullmatch(r'(令和|平成)?[0-9元]*年?[0-9]+月[0-9]+日.*',nz(c))),None)
                if ti is None: continue
                tcol=ix+1+ti
                title=keep(rest[ti]);after=[nz(c) if c is not None else None for c in rest[ti+1:]]
                ri=next((i for i,v in enumerate(after) if v and RES.match(v)),None)   # 議決結果の欄（表の右端にある議会もある）
                if ri is None:
                    # 結果の欄が縦に結合されている（複数の議案で同じ結果）→ 同じ表の直前の議案の結果
                    ri=-1;result=(out[-1]['result'] if out and out[-1].get('tid')==id(t) else '')
                else: result=after[ri]
                votes=[('－' if v=='-' else '○' if v=='〇' else v) for i,v in enumerate(after) if i!=ri and v is not None and (v=='' or set(v)<=SYM)]
                no=nz(cells[ix]) if NUM.match(nz(cells[ix] or '')) else None
                out.append({'no':no,'title':title,'result':result,'votes':votes,'tid':id(t)})
    return out
def digits(s): m=re.search(r'([0-9]+)号',nz(s)); return m and m.group(1)
def main(code,write,fix_no):
    P=os.path.join(H,'..','..','data','giketsu','21',code+'.json');d=json.load(open(P,encoding='utf-8'))
    ch=0;skipped=[]
    for s in d['sessions']:
        fs=[f for r in ROOTS for f in glob.glob(r+'/**/'+glob.escape(s['source']['file']),recursive=True)]
        if not fs: skipped.append((s['label'],'資料なし'));continue
        try: R=rows(fs[0])
        except Exception as e: skipped.append((s['label'],'読めない',type(e).__name__));continue
        its=s['items']
        # 既存と表の行を「番号の数字（番号なしは件名の頭）・議決結果」の並びで突き合わせる。件数が違っても一致した行だけ使う
        key=lambda no,t,res:(digits(no) or '*',nz(res)[:1])
        A=[key(it.get('no') or it.get('no_raw'),it.get('title'),it.get('result_orig')) for it in its]
        B=[key(r['no'],r['title'],r['result']) for r in R]
        pairs=[]
        for tag,i1,i2,j1,j2 in difflib.SequenceMatcher(a=A,b=B,autojunk=False).get_opcodes():
            if tag=='equal': pairs+=list(zip(range(i1,i2),range(j1,j2)))
        bad=[];ok=[]
        for i,j in pairs:
            it,r=its[i],R[j]
            # 賛否は ○×欠棄除 の並びで比べる（議長の欄・結合されたセル・空欄の扱いは議会ごとに違うので除く）
            red=lambda xs:''.join('○' if x=='〇' else x for x in xs if x and ('○' if x=='〇' else x) in '○×欠棄除')
            ov=red(nz(v['orig']) if v.get('orig') else '' for v in (it.get('votes') or {}).values())
            rv=red(r['votes'])
            if r['votes'] and ov!=rv: bad.append((it.get('no'),'賛否が違う'));continue
            ok.append((it,r))
        if len(ok)<len(its): skipped.append((s['label'],'突き合わせできない議案',len(its)-len(ok),[b for b in bad][:3]))
        zen=any(re.search('[０-９]',it.get('title') or '') for it in its)
        for it,r in ok:
            if not zen: r['title']=r['title'].translate(Z)   # 既存が半角数字の議会は数字の字形を既存に合わせる（差分を字形の違いで増やさない）
            if nz(it.get('title'))!=nz(r['title']):
                print(f"[{s['label']}] {it.get('no')}\n   旧: {(it.get('title') or '')[:100]}\n   新: {r['title'][:100]}");it['title']=r['title'];ch+=1
            if fix_no and r['no'] and it.get('no')!=r['no']: it['no']=r['no']
    print('changed',ch,'skipped',len(skipped))
    for x in skipped: print('  ',x)
    if write: json.dump(d,open(P,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
if __name__=='__main__': main(sys.argv[1],'--write' in sys.argv,'--no' in sys.argv)
