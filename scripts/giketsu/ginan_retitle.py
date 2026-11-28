"""岐南町：件名だけを読み直す（2026-11-28）。号ごとに表の作りが違うため、語の位置で読む方式（words）と
文字単位の行で読む方式（cells）の両方で読み、議案ごとに件名が正しく終わっている方を採る（pick）。
どちらも正しく終わらない議案は旧の件名を残し、一覧に出す（推定で直さない）。賛否は変えない（retitle.py）。
使い方: python3 -I ginan_retitle.py [--write]"""
import sys,json,glob,os,re,pdfplumber
H=os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0,os.path.join(H,'adapters'));sys.path.insert(0,H)
import ginan,retitle
END=re.compile(r'(について|予算|[)）]|決議|意見書|請願|動議|選挙|任命|選任)$')
JUNK=re.compile(r'[ＱＡ]|[？?。]|^[QA]|ください|思う|ます|ことについてに|ことについて土木|について.+について.+について')
def ok(t): return bool(t) and bool(END.search(t)) and not JUNK.search(t)
FRAG=re.compile(r'^(.{1,3}?について)(?=.{6,})')   # 前の行の件名の末尾（「る協議について」等）が先頭に付いたもの
def clean(t):
    m=FRAG.match(t)
    if m and not re.search(r'(議案|承認|同意|選|請願)第',m.group(1)): t=t[m.end():]
    if t.count('について')>=2 and '専決' not in t and '（' not in t and '(' not in t: t=t[t.index('について')+4:]   # 2件の件名がつながったもの＝後ろが賛否の行の件名
    return t
def pick(o,a,b):
    for t in (b,a):
        t=clean(t)
        if ok(t): return t
    return o
# PDF を目で確かめて決めた件名（自動では直らなかった3件。2026-11-28 Claude がPDFの文字の並びで確認）
OVR={('令和6年第3回定例会',5,''):'議会運営委員会の閉会中の継続調査について',   # 第56号p3：見開き右側の表の行（左の表の文字が混ざっていた）
     ('令和6年第3回定例会',3,''):'岐南町監査委員の選任同意を求めることについて',   # 同上：右側の表の「同意第4号」の行
     ('令和6年第3回定例会',2,'議案第40号'):'工事請負契約の締結について（下印食雨水幹線整備工事）',  # 2行の件名が別の行に分かれていた
     ('令和7年10月定例会',None,'議案第54号'):'岐阜県市町村職員退職手当組合を組織する地方公共団体の数の減少及び岐阜県市町村職員退職手当組合規約の変更に関する協議について',  # 第60号p5：末尾「る協議について」が離れた位置にある
     ('令和6年第4回定例会',None,'議案第49号'):'岐南町指定介護予防支援等の事業の人員及び運営並びに指定介護予防支援等に係る介護予防のための効果的な支援の方法に関する基準等を定める条例の一部を改正する条例について'}  # 第57号p3：末尾「条例について」が次の行に付いていた
def main(write):
    P=os.path.join(H,'..','..','data','giketsu','21','213021.json')
    d=json.load(open(P));new={};left=[]
    for s in d['sessions']:
        if s.get('issue') in (53,54): continue
        fn=s['source']['file']
        f=(glob.glob('/mnt/user-data/uploads/giketsu-batch/*/*/'+glob.escape(fn))+glob.glob('/mnt/user-data/uploads/giketsu-batch/*/'+glob.escape(fn)))[0]
        pages=[s['source']['page']] if s['source'].get('page') else range(1,len(pdfplumber.open(f).pages)+1)
        for pg in pages:
            try: A=ginan.run(f,pg,s['label'],mode='words');B=ginan.run(f,pg,s['label'],mode='cells')
            except Exception: continue
            if len(A['items'])==len(s['items']): break
        else: print('no page',s['label']);continue
        items=[]
        for k,(o,a,b) in enumerate(zip(s['items'],A['items'],B['items'])):
            t=pick(o.get('title') or '',a['title'],b['title'])
            for (lb,idx,no),v in OVR.items():
                if lb==s['label'] and (o.get('no') or '')==no and (idx is None or idx==k): t=v
            if not ok(t): left.append((s['label'],o.get('no'),t))
            items.append({**a,'title':t,'no':o.get('no') or b['no'] or a['no']})   # 番号は既存を優先（新方式の番号列は選挙の行とずれることがある）
        new[s['label']]=items
    # 第56号p3 右側の表の2行は、番号・議決結果も同じ行にある（PDFで確認）
    for it,(no,res) in zip([new['令和6年第3回定例会'][3],new['令和6年第3回定例会'][5]],[('同意第4号','同意'),('','継続調査')]):
        it['no']=no or it.get('no','');it['result_orig']=res
    retitle.apply(P,new,write)
    if write:
        d=json.load(open(P));s=[x for x in d['sessions'] if x['label']=='令和6年第3回定例会'][0]
        s['items'][3]['no']='同意第4号';s['items'][3]['result_orig']=s['items'][3].get('result_orig') or '同意'
        s['items'][5]['result_orig']=s['items'][5].get('result_orig') or '継続調査'
        json.dump(d,open(P,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
    print('残り（自動で直らない）',len(left))
    for x in left: print('  ',x)
if __name__=='__main__': main('--write' in sys.argv)
