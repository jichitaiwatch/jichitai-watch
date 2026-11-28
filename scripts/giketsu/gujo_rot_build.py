"""郡上 回転済み画像PDF（A4縦に横向き表）を読む。GIKETSU_ROT=90 で直立化し、左欄は表の左端比率で切る。
使い方: GIKETSU_ROT=90 python3 -I gujo_rot_build.py <出力json> <n議員> <pdf>..  （出力は gujo_image.py と同形式）"""
import sys,os,re,json,hashlib,subprocess
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'adapters'))
import read_image_grid as r, gujo_image as g
import numpy as np, pypdfium2 as pdfium
COLS=[int(x) for x in os.environ.get('GIKETSU_COLS','570,636,704,1166,1250,1346,1394,1440').split(',')]
def DATE(T,HI,F,cx,y0,y1):
    from PIL import Image
    got=[]
    for sc,m in ((1,4),(1,8),(0.7,6),(0.5,4)):
        c=HI.crop((round((cx[3]+m)*F),round((y0+3)*F),round((cx[4]-m)*F),round((y1-3)*F)));c=c.resize((int(c.width*sc),int(c.height*sc)))
        pad=Image.new('L',(c.width+80,c.height+80),255);pad.paste(c,(40,40))
        t=r.ocr(pad,7,'jpn').translate(g.Z).replace(' ','')
        mm=re.search(r'(\d{1,2})月(\d{1,2})',t)
        if mm: got.append((mm.group(1),mm.group(2)))
    return f'{got[0][0]}月{got[0][1]}日' if got and len(set(got))==1 and len(got)>=3 else None
def run(pdf,n):
    pages=int(re.search(r'Pages:\s+(\d+)',subprocess.run(['pdfinfo',pdf],capture_output=True,text=True).stdout).group(1))
    items=[];names=None;label=None
    for pg in range(1,pages+1):
        o,vx,hy,im=r.read(pdf,pg,n)
        if not o: continue
        mv=o[0]['mv'];L=min(x for x in vx if x<mv[0]);W=mv[0]-L
        cx=[L+round((c-COLS[0])/(COLS[-1]-COLS[0])*W) for c in COLS]
        if names is None:
            ytop=[y for y in hy if y<o[0]['y'][0]]
            ytop=(ytop[-2] if len(ytop)>=2 else ytop[0])+4
            names=[]
            for j in range(n):
                c=im.crop((mv[j]+4,ytop,mv[j+1]-3,o[0]['y'][0]-4));c=c.resize((c.width*3,c.height*3))
                names.append(r.ocr(c,5,'jpn_vert').replace(' ','').replace('\n',''))
        if label is None:
            band=im.crop((0,0,im.width,max(hy[0]-4,200)));t=r.ocr(band,6,'jpn').translate(g.Z).replace(' ','')
            m=re.search(r'令和(\d+)年第(\d+)回.{0,8}?(定例会|臨時会)',t);label=f'令和{m.group(1)}年第{m.group(2)}回{m.group(3)}' if m else None
        HI=pdfium.PdfDocument(pdf)[pg-1].render(scale=6).to_pil().convert('L')
        if int(os.environ.get('GIKETSU_ROT','0')): HI=HI.rotate(-int(os.environ['GIKETSU_ROT']),expand=True)
        F=HI.width/im.width
        for row in o:
            y0,y1=row['y'];cells=list(row['cells'])
            for j,ch in enumerate(cells):
                if ch=='?': cells[j]=g.resolve(im,(mv[j],y0,mv[j+1],y1))
            def T(i,psm,lang,wl=None,fx=(0,1)):
                x0=cx[i]+4+round((cx[i+1]-cx[i]-7)*fx[0]);x1=cx[i]+4+round((cx[i+1]-cx[i]-7)*fx[1])
                c=HI.crop((round(x0*F),round((y0+3)*F),round(x1*F),round((y1-3)*F)));return r.ocr(c,psm,lang,wl).replace('\n','')
            kind=T(0,7,'jpn');no=T(1,7,'jpn').translate(g.Z).replace(' ','')
            mm=re.search(r'(\d+)号',no);no=mm.group(1) if mm else no;title=T(2,6,'jpn').replace(' ','');date=DATE(T,HI,F,cx,y0,y1);res=T(4,7,'jpn').replace(' ','')
            yes=T(5,7,'eng','0123456789');nn=T(6,7,'eng','0123456789')
            votes={str(j):{'orig':ch,'std':g.SYM.get(ch)} for j,ch in enumerate(cells) if ch and ch.strip()}
            cnt={}
            for x in votes.values(): k=x['std'] or ('斜線' if x['orig']=='／' else '?');cnt[k]=cnt.get(k,0)+1
            chk=[];py,pn=g.num(yes),g.num(nn)
            if set(cnt)=={'斜線'}: py=pn=None;cnt={};votes={}
            else:
                if py is None or pn is None: chk.append('印字数OCR不能')
                if py is not None and py!=cnt.get('賛成',0): chk.append(f'賛成数 印字{py}≠記号{cnt.get("賛成",0)}')
                if pn is not None and pn!=cnt.get('反対',0): chk.append(f'反対数 印字{pn}≠記号{cnt.get("反対",0)}')
                if cnt.get('?'): chk.append('判定できない記号あり')
            items.append({'no':kind+no+('号' if no else ''),'title':title,'date':date,'result_orig':res,'printed_yes':py,'printed_no':pn,'counts':cnt,'votes':votes,'check':'; '.join(chk) or None,'pg':pg})
    return {'label':label,'source':{'file':os.path.basename(pdf),'format':'image-pdf-table','sha256':hashlib.sha256(open(pdf,'rb').read()).hexdigest()},'members':[{'seat':i+1,'name_ocr':nm} for i,nm in enumerate(names)],'items':items}
if __name__=='__main__':
    n=int(sys.argv[2]);ss=[run(f,n) for f in sys.argv[3:]]
    json.dump(ss,open(sys.argv[1],'w'),ensure_ascii=False,indent=1)
