"""画像PDF（議員が列・議案が行の罫線つき賛否表）を読む。
1) pdftoppm -r 300 で描画 2) 罫線から行・列を切る 3) マスの形で記号を分類 4) 賛成/反対の印字数をOCRして検算。
D-25: 判定できないマスは '?' とし、推定で埋めない。使い方: python3 -I read_image_grid.py <pdf> <page> <議員列数>"""
import sys,subprocess,tempfile,os,numpy as np
from PIL import Image
def groups(v,g=3):
    out=[]
    for x in v:
        if out and x-out[-1][-1]<=g: out[-1].append(x)
        else: out.append([x])
    return [(o[0]+o[-1])//2 for o in out]
def render(pdf,page,dpi=300):
    d=tempfile.mkdtemp();subprocess.run(['pdftoppm','-r',str(dpi),'-f',str(page),'-l',str(page),'-png',pdf,os.path.join(d,'p')],check=True)
    f=[x for x in os.listdir(d) if x.endswith('.png')][0];im=Image.open(os.path.join(d,f)).convert('L')
    rot=int(os.environ.get('GIKETSU_ROT','0'))
    return im.rotate(-rot,expand=True) if rot else im
def classify(c):
    ys,xs=np.nonzero(c)
    if len(ys)<6: return ' '
    h=ys.max()-ys.min()+1;w=xs.max()-xs.min()+1
    bb=c[ys.min():ys.max()+1,xs.min():xs.max()+1]
    if h<=w*0.5 and w>=8 and h<=6: return '－'
    ctr=bb[h//3:2*h//3+1,w//3:2*w//3+1].mean()
    ink=bb.mean()
    if ink>0.55: return '●'
    ar=w/h
    if 0.7<ar<1.4 and ctr<0.10 and ink<0.5: return '○'
    return None   # ○でも－でもない: × または漢字。呼び出し側でさらに判定
def ocr(img,psm=10,lang='jpn',wl=None):
    f=tempfile.mktemp(suffix='.png');img.save(f)
    cmd=['tesseract',f,'-','--psm',str(psm),'-l',lang]
    if wl: cmd+=['-c','tessedit_char_whitelist='+wl]
    r=subprocess.run(cmd,capture_output=True,text=True).stdout.strip();os.remove(f);return r
def read(pdf,page,n):
    im=render(pdf,page);a=np.array(im)<140;H,W=a.shape
    cs=a.sum(0);rs=a.sum(1)
    vx=groups([x for x in range(W) if cs[x]>0.35*cs.max()]);hy=groups([y for y in range(H) if rs[y]>0.35*rs.max()])
    d=[q-p_ for p_,q in zip(vx,vx[1:])];sp=sorted(x for x in d if 45<=x<=80);sp=sp[len(sp)//2]
    best=[];cur=[vx[0]]
    for p_,q in zip(vx,vx[1:]):
        if abs((q-p_)-sp)<=7: cur.append(q)
        else:
            if len(cur)>len(best): best=cur
            cur=[q]
    if len(cur)>len(best): best=cur
    mv=best
    while len(mv)<n+1: mv=mv+[mv[-1]+sp]
    mv=mv[:n+1]
    rows=[(hy[i],hy[i+1]) for i in range(len(hy)-1) if 50<=hy[i+1]-hy[i]<=140]
    if os.environ.get('GIKETSU_REG'):
        # 左欄（件名欄など連続罫線の領域）で水平線を取り直す（記号欄の欠けた線に影響されない）
        seg=a[:,vx[0]+6:mv[0]-6];hy2=groups([y for y in range(H) if seg[y].mean()>0.85]);
        hy2=[y for y in hy2]
        rows=[(hy2[i],hy2[i+1]) for i in range(len(hy2)-1) if 40<=hy2[i+1]-hy2[i]<=140 and hy2[i]>=(rows[0][0]-3 if rows else 0)]
        hy=hy2
    out=[]
    for y0,y1 in rows:
        cells=[]
        for j in range(n):
            c=a[y0+7:y1-6,mv[j]+7:mv[j+1]-6]
            k=classify(c)
            if k is None:
                ys,xs=np.nonzero(c);bb=c[ys.min():ys.max()+1,xs.min():xs.max()+1]
                if bb.shape[0]<17: k='×'
                else:
                    img=Image.fromarray((~bb*255).astype('uint8')).resize((bb.shape[1]*3,bb.shape[0]*3))
                    pad=Image.new('L',(img.width+60,img.height+60),255);pad.paste(img,(30,30))
                    t=ocr(pad,10,'jpn')
                    k=t if t in list('欠退除棄') else '?'
            cells.append(k)
        out.append({'y':(y0,y1),'cells':''.join(cells),'mv':mv})
    return out,vx,hy,im
if __name__=='__main__':
    o,vx,hy,im=read(sys.argv[1],int(sys.argv[2]),int(sys.argv[3]))
    for r in o: print(r['y'],r['cells'])
