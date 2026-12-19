"""件名の英訳用テンプレート化。
 件名中の 市町村名→[M]、年度(令和N年度)→[FY]、年(令和N年)→[Y]、数字→[#] に置き換えた文字列（テンプレート）を作り、
 テンプレートごとに英訳を1つ持つ（data/giketsu/title_en/templates.tsv：テンプレート<TAB>英訳、英訳にも同じ順で同じ記号を入れる）。
 表示時は render() が記号を元の値（年度は西暦、[M]は英語の市町村名）に戻す。記号の数と順が日英で合わないものは検査で落とす。"""
import re
MUNI={'岐阜':'Gifu','大垣':'Ogaki','高山':'Takayama','多治見':'Tajimi','関ケ原':'Sekigahara','関':'Seki','中津川':'Nakatsugawa','美濃加茂':'Minokamo','美濃':'Mino','瑞浪':'Mizunami','羽島':'Hashima','恵那':'Ena','土岐':'Toki','各務原':'Kakamigahara','可児':'Kani','山県':'Yamagata','瑞穂':'Mizuho','飛騨':'Hida','本巣':'Motosu','郡上':'Gujo','下呂':'Gero','海津':'Kaizu','岐南':'Ginan','笠松':'Kasamatsu','養老':'Yoro','垂井':'Tarui','神戸':'Godo','輪之内':'Wanouchi','安八':'Anpachi','揖斐川':'Ibigawa','大野':'Ono','池田':'Ikeda','北方':'Kitagata','坂祝':'Sakahogi','富加':'Tomika','川辺':'Kawabe','七宗':'Hichiso','八百津':'Yaotsu','東白川':'Higashishirakawa','白川':'Shirakawa','御嵩':'Mitake'}
KIND={'市':'City','町':'Town','村':'Village'}
# 岐阜・愛知・三重の市町村名 → 英語（i18n/place-names-en.json。区は除く）。2026-12-16 愛知・三重の件名を訳すために足した
import json,os
_P=json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','i18n','place-names-en.json'),encoding='utf-8'))['municipalities']
PLACE={v['ja']:v['en'] for k,v in _P.items() if k[:2] in('21','23','24') and 'Ward' not in v['en']}
for _n,_e in MUNI.items():
    for _k,_v in KIND.items():
        if _n+_k not in PLACE: PLACE[_n+_k]=f'{_e} {_v}'
_names='|'.join(sorted(MUNI,key=len,reverse=True))
_all='|'.join(sorted(PLACE,key=len,reverse=True))
N_=r'[0-9０-９]+(?:[，,][0-9０-９]{3})*'
# 金額（◯億◯万◯千◯円）は1つの値 [AMT] にまとめる。年度は「令和N年度」のほか、資料で字が欠けた「和N年度」（令和の令が欠け）・「令和N度」も年度とする（昭和は対象期間外）
_RX=lambda place:re.compile(r'(?P<amt>(?:'+N_+r'億)?(?:'+N_+r'万)?(?:'+N_+r'千)?(?:'+N_+r')?円)|(?P<fy>(?:令和|平成)(?:元|[０-９0-9]+|[一二三四五六七八九十]+)年度|令和(?:元|[０-９0-9]+)度|(?<![昭令])和(?:元|[０-９0-9]+)年度)|(?P<y>(?:令和|平成)(?:元|[０-９0-9]+|[一二三四五六七八九十]+)年)|(?P<m>'+place+r')|(?P<n>[０-９0-9]+)')
# 「津市」は「大津市」「沼津市」などの一部に当てない
RX=_RX('(?<![大沼焼唐中更会])津市|(?:'+'|'.join(x for x in _all.split('|') if x!='津市')+')')
RX_OLD=_RX('(?:'+_names+')(?:市|町|村)')  # 2026-11-28 の岐阜の訳（manual.tsv）の型。引き当ての予備に残す
Z=str.maketrans('０１２３４５６７８９','0123456789')
_K='一二三四五六七八九十'
def _kan(n):
    if '十' not in n: return int(''.join(str(_K.index(c)+1) for c in n))
    a,b=n.split('十',1);return (_K.index(a)+1 if a else 1)*10+(_K.index(b)+1 if b else 0)
def _year(s):
    era='平成' if s.startswith('平成') else '令和';n=re.search(r'元|[０-９0-9]+|[一二三四五六七八九十]+',s).group();n=1 if n=='元' else _kan(n) if n[0] in _K else int(n.translate(Z))
    return (2018 if era=='令和' else 1988)+n
def _amt(a):
    a=a.translate(Z).replace('，','').replace(',','')
    m=re.fullmatch(r'(?:(\d+)億)?(?:(\d+)万)?(?:(\d+)千)?(\d+)?円',a)
    if not m or not any(m.groups()): return None
    o,mn,sn,r=(int(x) if x else 0 for x in m.groups())
    return o*100000000+mn*10000+sn*1000+r
def fmt_yen(v):
    """英語版の金額の書き方（lib/format-en.ts と同じ：million・billion を略さず小数2桁で切り捨て、100万円未満は全桁）"""
    import math
    if v>=10**9: return '¥%.2f billion'%(math.floor(v/10**7)/100)
    if v>=10**6: return '¥%.2f million'%(math.floor(v/10**4)/100)
    return '¥{:,}'.format(v)
def templ(t,rx=None):
    vals=[]
    def f(m):
        if m.group('amt'):
            v=_amt(m.group('amt'))
            if v is None: return m.group('amt')
            vals.append(('AMT',str(v)));return '[AMT]'
        if m.group('fy'): vals.append(('FY',str(_year(m.group('fy')))));return '[FY]'
        if m.group('y'): vals.append(('Y',str(_year(m.group('y')))));return '[Y]'
        if m.group('m'): vals.append(('M',m.group('m')));return '[M]'
        vals.append(('#',m.group('n').translate(Z)));return '[#]'
    return (rx or RX).sub(f,t),vals
MON=['January','February','March','April','May','June','July','August','September','October','November','December']
PH=re.compile(r'\[(FY|Y|M|#|AMT)(\d*)(:mon)?\]')
def render(en,vals):
    """英訳テンプレートの記号を値に戻す。[#] は種類ごとに順に、[#2] は2つ目の値（語順を入れ替えるとき）。[#2:mon] は月の英語名。
    [FY] は FY2024、[Y] は 2024、[M] は Gifu City。"""
    it={k:[v for kk,v in vals if kk==k] for k in ('FY','Y','M','#','AMT')};pos={k:0 for k in it}
    def f(m):
        k,i,mod=m.group(1),m.group(2),m.group(3)
        if i: v=it[k][int(i)-1]
        else: v=it[k][pos[k]];pos[k]+=1
        if k=='M':
            return PLACE[v]
        if k=='FY': return 'FY'+v
        if k=='AMT': return fmt_yen(int(v))
        if mod: return MON[int(v)-1]
        return v
    return PH.sub(f,en)
def sig(s): return re.findall(r'\[(?:FY|Y|M|#|AMT)\]',s)
def check(jp,en):
    """日英で記号の使い方が合うか。種類ごとに、番号なしは日本語と同じ数、番号つきは 1..n をちょうど1回ずつ。混在は不可。"""
    for k in ('FY','Y','M','#','AMT'):
        n=len(re.findall(r'\['+re.escape(k)+r'\]',jp))
        uses=[(m.group(2),m.group(3)) for m in PH.finditer(en) if m.group(1)==k]
        idx=[u[0] for u in uses]
        if all(i=='' for i in idx):
            if len(idx)!=n: return False
        elif all(i!='' for i in idx):
            if sorted(int(i) for i in idx)!=list(range(1,n+1)): return False
        else: return False
    return True

import unicodedata
def canon(tp):
    """型の引き当て用のそろえ方：全角半角・空白・かっこの形・末尾の「について」「。」の違いだけをならす（英訳に差が出ないもの）"""
    s=unicodedata.normalize('NFKC',tp)
    s=re.sub(r'[\s\x00-\x1f\x7f\u200b-\u200f\ufeff"”“]+','',s)
    for a,b in(('〔','('),('〕',')'),('【','('),('】',')'),('《','('),('》',')'),('［','('),('］',')'),('〈','('),('〉',')'),('およひ','及び'),('および','及び'),('ならびに','並びに'),('ついて)',')')): s=s.replace(a,b)
    s=re.sub(r'\(cid:\[#\]\)|\(?PDF(?:ファイル)?[:/]?\[#\](?:\.\[#\])?[KM]B\)?|\((?:別紙|新規ウインドウ).*?\)$','',s)
    s=re.sub(r'(?<=.)に\)',')',s)
    s=re.sub(r'(?:について|につい|につ)?[。.]?$','',s)
    m=re.fullmatch(r'\(([^()]+(?:\([^()]*\)[^()]*)*)\)',s)
    return canon(m.group(1)) if m else s
