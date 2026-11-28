"""件名の英訳（規則＋語彙）。title_template.templ() の出力（テンプレート）を英訳する。
訳せた場合は英訳テンプレート、訳せない場合は None を返す（推定で埋めない。未訳は日本語原文のみ表示）。
語彙は data/giketsu/title_en/vocab.tsv（日本語<TAB>英語）。個別訳は data/giketsu/title_en/manual.tsv（テンプレート<TAB>英訳）が優先。"""
import re,os,sys
D=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','data','giketsu','title_en')
def _load(n):
    p=os.path.join(D,n);r={}
    if os.path.exists(p):
        for l in open(p,encoding='utf-8'):
            l=l.rstrip('\n')
            if l and '\t' in l: a,b=l.split('\t',1);r[a]=b
    return r
VOCAB=_load('vocab.tsv');MANUAL=_load('manual.tsv')
_keys=sorted(VOCAB,key=len,reverse=True)
def seg(s):
    """語彙の最長一致で分割。全部を覆えなければ None。"""
    out=[];i=0
    while i<len(s):
        if s[i:i+3]=='[M]': out.append('[M]');i+=3;continue
        for k in _keys:
            if s.startswith(k,i): out.append(VOCAB[k]);i+=len(k);break
        else: return None
    return out
def noun(s):
    """名詞句の訳。「AのB」「AおよびB」「AにするB」などの語順を英語に直す。"""
    s=s.strip()
    if not s: return None
    if s in VOCAB: return VOCAB[s]
    for sep,fmt in (('及び','{0} and {1}'),('並びに','{0} and {1}'),('、','{0}, {1}'),('・','{0}/{1}')):
        if sep in s:
            a,b=s.split(sep,1);x,y=noun(a),noun(b)
            return fmt.format(x,y) if x and y else None
    m=re.fullmatch(r'(.+?)に関する(.+)',s)
    if m:
        x,y=noun(m.group(1)),noun(m.group(2));return f'{y} on {x}' if x and y else None
    m=re.fullmatch(r'(.+?)の(.+)',s)
    if m:
        x,y=noun(m.group(1)),noun(m.group(2));return f'{y} of {x}' if x and y else None
    p=seg(s)
    return ' '.join(p) if p else None
ACCT=lambda a:noun(a)
def tr(t):
    if t in MANUAL: return MANUAL[t]
    m=re.fullmatch(r'(?:専決処分(?:した事件)?の(?:報告及び承認|報告並びにその承認|承認を求めること|承認)について[（(]?)?(.*?)[）)]?',t) if False else None
    # 補正予算・予算・決算
    m=re.fullmatch(r'(\[FY\])(\[M\])(.+?)補正予算[（(]第\[#\]号[）)](?:について)?',t)
    if m:
        a=noun(m.group(3));return f'{m.group(1)} {m.group(2)} {a} Supplementary Budget (No. [#])' if a else None
    m=re.fullmatch(r'(\[FY\])(\[M\])(.+?)予算(?:について)?',t)
    if m:
        a=noun(m.group(3));return f'{m.group(1)} {m.group(2)} {a} Budget' if a else None
    m=re.fullmatch(r'(\[FY\])(\[M\])(.+?)(?:歳入歳出)?決算の?認定について',t)
    if m:
        a=noun(m.group(3));return f'Approval of the {m.group(1)} {m.group(2)} {a} Settlement of Accounts' if a else None
    # 条例の改正・制定・廃止
    for pat,fmt in ((r'(.+?)の一部を改正する条例の制定について','Enactment of an Ordinance Partially Amending {0}'),(r'(.+?)の一部を改正する条例について?','Ordinance Partially Amending {0}'),(r'(.+?)の一部改正について','Partial Amendment of {0}'),(r'(.+?)を廃止する条例について?','Ordinance Repealing {0}'),(r'(.+?)の制定について','Enactment of {0}'),(r'(.+?)の一部を改正する(?:規則|条例)について?','Rule Partially Amending {0}')):
        m=re.fullmatch(pat,t)
        if m:
            a=noun(m.group(1));return fmt.format(a) if a else None
    return noun(t.replace('について',''))

# ---- 拡張: 条例・人事・専決処分 ----
PERSON={'人権擁護委員':'Human Rights Volunteer','農業委員会委員':'Agricultural Committee Member','農業委員会の委員':'Agricultural Committee Member','教育委員会委員':'Board of Education Member','教育委員会の委員':'Board of Education Member','固定資産評価審査委員会委員':'Fixed Asset Evaluation Review Committee Member','公平委員会委員':'Personnel Commission Member','監査委員':'Audit Commissioner','固定資産評価員':'Fixed Asset Assessor','副議長':'Vice Chairperson','教育長':'Superintendent of Education','副市長':'Vice Mayor','副町長':'Vice Mayor','副村長':'Vice Mayor'}
ACT={'任命':'Appointment','選任':'Selection','推薦':'Recommendation','候補者の推薦':'Recommendation of Candidate'}
def ordn(n):
    n=n.strip();pre=''
    if n.startswith('[M]'): pre='[M] ';n=n[3:]
    if not n.endswith('条例'): return None
    b=n[:-2]
    if b.endswith('に関する'):
        x=noun(b[:-3]);r=f'Ordinance on {x}' if x else None
    else:
        x=noun(b);r=f'{x} Ordinance' if x else None
    if r is None: return None
    return (pre+('the ' if pre else '')+r).strip() if False else (pre+r)
_tr0=tr
def tr(t):
    r=_tr0(t)
    if r: return r
    s=t
    m=re.fullmatch(r'専決処分(?:した事件|事項)?の(報告及び承認|報告並びにその承認|承認を求めること|承認を求める|承認|報告)(?:について)?(?:[（(]|)(専第\[#\]号)?(.*?)[）)]?(?:について)?',s)
    if m and m.group(3):
        kind={'承認':'Approval of','承認を求めること':'Approval of','承認を求める':'Approval of','報告':'Report on','報告及び承認':'Report and Approval of','報告並びにその承認':'Report and Approval of'}[m.group(1)]
        inner=tr(m.group(3)) or ordn(m.group(3).rstrip('）)')) 
        if inner:
            no=' No. [#]' if m.group(2) else ''
            return f'{kind} Emergency Disposition{no}: {inner}'
    if t in('専決処分の承認について','専決処分の承認を求めることについて','専決処分の承認を求めるについて'): return 'Approval of Emergency Disposition'
    if t in('専決処分の報告について',): return 'Report on Emergency Disposition'
    # 条例の一部改正・制定
    for pat,fmt in ((r'(.+条例)の一部を改正する条例(?:の制定|制定)?について','Ordinance Partially Amending the {0}'),(r'(.+条例)の一部改正について','Partial Amendment of the {0}'),(r'(.+条例)の一部を改正する(?:条例)?について','Ordinance Partially Amending the {0}'),(r'(.+条例)の制定について','Enactment of the {0}'),(r'(.+条例)を廃止する条例について','Ordinance Repealing the {0}'),(r'(.+条例)について','{0}')):
        m=re.fullmatch(pat,t)
        if m:
            x=ordn(m.group(1).replace('等の','の') if False else m.group(1))
            if x: return fmt.format(x)
    # 人事
    m=re.fullmatch(r'(\[M\])?(.+?)の(任命|選任|推薦|候補者の推薦)(同意|につき同意を求めること|につき意見を求めること)?(?:について)?',t)
    if m and m.group(2) in PERSON:
        a=ACT[m.group(3)];p=PERSON[m.group(2)]
        pre=''
        suf=' ([M])' if m.group(1) else ''
        if m.group(3)=='候補者の推薦': base=f'Recommendation of Candidate for {p}'
        else: base=f'{a} of {p}'
        if m.group(4)=='同意' or (m.group(4) or '').startswith('につき同意'): base='Consent to '+base
        elif m.group(4): base='Opinion on '+base
        return base+suf
    m=re.fullmatch(r'(\[M\])?(.+?)(任命同意|選任同意|任命)について',t)
    if m and m.group(2) in PERSON:
        a={'任命同意':'Consent to Appointment of','選任同意':'Consent to Selection of','任命':'Appointment of'}[m.group(3)]
        return f'{a} {PERSON[m.group(2)]}'+(' ([M])' if m.group(1) else '')
    return None
