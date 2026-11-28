"""郡上市議会「議員別採決結果一覧表」（画像PDF）。罫線で行列を切り、マスの形で記号を分類、
左側の欄（議案番号・件名・議決日・審議結果・賛成数・反対数）と議員名はOCR（要人手確認）。
検算: 記号から数えた賛成/反対と、紙面に印字された賛成数・反対数を突き合わせる（食い違いは check）。
凡例: ○賛成 ×反対 欠 棄 除 －議長。使い方: python3 -I gujo_image.py <出力json> <n議員> <pdf>.."""
import sys,re,json,hashlib,os,numpy as np
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import read_image_grid as r
from PIL import Image
SYM={'／':None,'○':'賛成','×':'反対','欠':'欠席','退':'退席','除':'除斥','棄':'棄権','－':'議長'}
Z=str.maketrans('０１２３４５６７８９','0123456789')
def num(s):
    d=re.sub(r'\D','',s.translate(Z));return int(d) if d else None
TPL=np.load(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),'templates','ketsu.npy'))
def norm(im,box):
    c=im.crop(box).convert('L');c=c.crop((8,8,c.width-8,c.height-8));a=np.array(c)<140
    ys,xs=np.nonzero(a)
    if len(ys)<20: return None
    b=Image.fromarray((a[ys.min():ys.max()+1,xs.min():xs.max()+1]*255).astype('uint8')).resize((32,32));return (np.array(b)>127).astype(float)
def diag(im,box):
    c=im.crop(box).convert('L');a=np.array(c.resize((40,40)))<140
    return np.mean([a[i,i] for i in range(4,36)])>0.8
def resolve(im,box):
    if diag(im,box): return '／'
    a=norm(im,box)
    if a is None: return '?'
    best=max(((a-a.mean())*(t-t.mean())).sum()/np.sqrt(((a-a.mean())**2).sum()*((t-t.mean())**2).sum()+1e-9) for t in TPL)
    return '欠' if best>0.6 else '?'
def run(pdf,n):
    import subprocess
    pages=int(re.search(r'Pages:\s+(\d+)',subprocess.run(['pdfinfo',pdf],capture_output=True,text=True).stdout).group(1))
    items=[];names=None;label=None
    for pg in range(1,pages+1):
        try: o,vx,hy,im=r.read(pdf,pg,n)
        except Exception as e: continue
        if not o: continue
        mv=o[0]['mv'];_l=[x for x in vx if x<mv[0]]
        left=[]
        for x in _l:
            if not left or x-left[-1]>12: left.append(x)
        left=left[-7:]
        print('left',left,flush=True)
        a=np.array(im)<140
        # 会期名（表の上の帯）
        if label is None:
            band=im.crop((0,0,im.width,max(hy[0]-4,200)));band=band.resize((band.width,band.height))
            t=r.ocr(band,6,'jpn').translate(Z);m=re.search(r'令和\s*(\d+)\s*年\s*第\s*(\d+)\s*回.{0,8}?(定例会|臨時会)',t.replace(' ',''))
            label=f'令和{m.group(1)}年第{m.group(2)}回{m.group(3)}' if m else None
        if names is None:
            top=[y for y in hy if y<o[0]['y'][0]]
            ytop=((top[-2] if len(top)>=2 else top[0])+4) if top else max(o[0]['y'][0]-260,0)
            names=[]
            for j in range(n):
                c=im.crop((mv[j]+4,ytop,mv[j+1]-3,o[0]['y'][0]-4));c=c.resize((c.width*3,c.height*3))
                names.append(r.ocr(c,5,'jpn_vert').replace(' ','').replace('\n',''))
        # '?' を同一頁の既知グリフとの照合で補う
        for row in o:
            y0,y1=row['y']
            row['cells']=list(row['cells'])
            for j,ch in enumerate(row['cells']):
                if ch=='?': row['cells'][j]=resolve(im,(row['mv'][j],y0,row['mv'][j+1],y1))
            texts=[]
            for x0,x1 in zip(left,left[1:]+[mv[0]]):
                c=im.crop((x0+4,y0+4,x1-3,y1-3));c=c.resize((c.width*2,c.height*2))
                isnum=x1-x0<130 and len(texts)>=5
                texts.append(r.ocr(c,7 if isnum else (6 if x1-x0>300 else 7),'eng' if isnum else 'jpn','0123456789' if isnum else None))
            if len(texts)<7: continue
            kind,no,title,date,res,yes,no_n=texts[-7:]
            votes={str(j):{'orig':ch,'std':SYM.get(ch)} for j,ch in enumerate(row['cells']) if ch and ch.strip()}
            cnt={}
            for x in votes.values(): k=x['std'] or ('斜線' if x.get('orig')=='／' else '?');cnt[k]=cnt.get(k,0)+1
            chk=[]
            py,pn=num(yes),num(no_n)
            if cnt and set(cnt)=={'斜線'}: py=pn=None
            if py is not None and py!=cnt.get('賛成',0): chk.append(f'賛成数 印字{py}≠記号{cnt.get("賛成",0)}')
            if pn is not None and pn!=cnt.get('反対',0): chk.append(f'反対数 印字{pn}≠記号{cnt.get("反対",0)}')
            if cnt.get('?'): chk.append('判定できない記号あり')
            items.append({'no_ocr':(kind+no).replace('\n',''),'title_ocr':title.replace('\n',''),'date_ocr':date.replace(' ','').replace('\n',''),'result_ocr':res.replace(' ','').replace('\n',''),'printed_yes':py,'printed_no':pn,'counts':cnt,'votes':votes,'check':'; '.join(chk) or None,'ocr':True})
    return {'label':label,'source':{'file':os.path.basename(pdf),'format':'image-pdf-table','sha256':hashlib.sha256(open(pdf,'rb').read()).hexdigest()},'members':[{'seat':i,'name_ocr':nm} for i,nm in enumerate(names or [])],'items':items}
if __name__=='__main__':
    n=int(sys.argv[2]);ss=[]
    for f in sys.argv[3:]:
        try: s=run(f,n)
        except Exception as e:
            print('ERR',os.path.basename(f),repr(e),flush=True);continue
        ss.append(s)
        print(s['label'],os.path.basename(f),len(s['items']),'check',sum(1 for i in s['items'] if i['check']),flush=True)
    json.dump({'council':'郡上市議会','sessions':ss},open(sys.argv[1],'w'),ensure_ascii=False,indent=1)
