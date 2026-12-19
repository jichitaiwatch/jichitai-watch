"""件名の型（title_template.canon）を、骨組みの規則と部品の訳で英訳する（2026-12-16・愛知・三重の件名のため）。
 - 骨組み（〜条例の一部改正／〜を求める意見書 など）はこのファイルの規則。
 - 部品（条例の名前・要望の中身・施設や工事の名前など）は data/giketsu/title_en/parts_en.tsv（種類<TAB>日本語<TAB>英訳）。
 - 部品の訳が無いものは訳さない（None）。未訳の部品は MISS に数える。推定で埋めない。
記号には番号を付けて処理する（[#1] など）ので、語順が入れ替わっても値は元の位置のものが入る。"""
import re,os,collections
import title_template as TT
D=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','data','giketsu','title_en')
PARTS={}
_p=os.path.join(D,'parts_en.tsv')
if os.path.exists(_p):
    for l in open(_p,encoding='utf-8'):
        l=l.rstrip('\n')
        if l.count('\t')==2: k,a,b=l.split('\t');PARTS[(k,a)]=b
WHOLE={}
for n in('templates_en.tsv','manual.tsv','manual_tokai.tsv'):
    for l in open(os.path.join(D,n),encoding='utf-8'):
        a,b=l.rstrip('\n').split('\t',1)
        if b!='!UNREADABLE' and '…' not in b and TT.check(a,b): WHOLE[TT.canon(a)]=b
MISS=collections.Counter()
PHI=re.compile(r'\[(FY|Y|M|#|AMT)(\d+)\]')
PHN=re.compile(r'\[(FY|Y|M|#|AMT)(\d*)(:mon)?\]')
def index(s):
    c=collections.Counter()
    def f(m): c[m.group(1)]+=1;return f'[{m.group(1)}{c[m.group(1)]}]'
    return re.sub(r'\[(FY|Y|M|#|AMT)\]',f,s)
def strip(s): return PHI.sub(lambda m:f'[{m.group(1)}]',s)
def bind(en,s):
    """部品の訳の記号に、その部品が元の件名で持っていた番号を戻す"""
    it=collections.defaultdict(list);pos=collections.Counter()
    for m in PHI.finditer(s): it[m.group(1)].append(m.group(2))
    def f(m):
        k,i,mod=m.group(1),m.group(2),m.group(3) or ''
        if i: v=it[k][int(i)-1]
        else: v=it[k][pos[k]];pos[k]+=1
        return f'[{k}{v}{mod}]'
    return PHN.sub(f,en)
def lc(e):
    m=re.match(r"([A-Z])([a-z'’-]+)\b(?:\s+([A-Z]))?",e)
    return e[0].lower()+e[1:] if m and not m.group(3) and m.group(1)+m.group(2) not in PROPER else e
PROPER={'Japan','Japanese','Aichi','Mie','Gifu','Human','Article','Act','Assembly','Bill','Petition','Ordinance'}-{'Petition','Ordinance'}
def uc(e): return e[0].upper()+e[1:] if e else e
WK={'建設':'construction','新築':'new construction','改築':'reconstruction','増築':'extension','増改築':'extension and reconstruction','改修':'renovation','大規模改修':'large-scale renovation','大規模改造':'large-scale remodelling','改造':'remodelling','耐震補強':'seismic reinforcement','耐震改修':'seismic retrofit','耐震':'seismic works','解体':'demolition','移転':'relocation','更新':'renewal','整備':'development','再整備':'redevelopment','造成':'land preparation','長寿命化':'service life extension','長寿命化改良':'service life extension and improvement','長寿命化改修':'service life extension and renovation','防災':'disaster prevention','修繕':'repair','補修':'repair','舗装':'paving','復旧':'restoration','災害復旧':'disaster recovery','道路改良':'road improvement','橋梁架替':'bridge replacement','設置':'installation','架替':'replacement','架替え':'replacement','撤去':'removal','施設整備':'facility development','外壁改修':'exterior wall renovation','保全改修':'maintenance and renovation','施設保全改修':'facility maintenance and renovation','空調設備':'air-conditioning equipment','空調設備改修':'air-conditioning equipment renovation','空調設備設置':'air-conditioning equipment installation','空調設備整備':'air-conditioning equipment development','空調設備更新':'air-conditioning equipment renewal','電気設備':'electrical equipment','機械設備':'mechanical equipment','給排水衛生設備':'plumbing and sanitary equipment','管':'piping','建設管':'construction piping','改修管':'renovation piping','新築管':'new construction piping','改築等管':'reconstruction, etc. piping','建築':'building','電気':'electrical','屋根改修':'roof renovation','防水改修':'waterproofing renovation','トイレ改修':'toilet renovation','受変電設備更新':'power receiving and transforming equipment renewal','増築等':'extension, etc.','改修等':'renovation, etc.','新築等':'new construction, etc.','建設等':'construction, etc.','整備等':'development, etc.','改築等':'reconstruction, etc.','空調設備等改修':'renovation of air-conditioning equipment, etc.','外壁等改修':'exterior wall, etc. renovation','電気設備改修':'electrical equipment renovation','電気設備更新':'electrical equipment renewal','電気設備等改修':'electrical equipment, etc. renovation','機械設備改修':'mechanical equipment renovation','建設電気設備':'construction electrical equipment','新築電気設備':'new construction electrical equipment','建設機械設備':'construction mechanical equipment','耐震補強改修':'seismic reinforcement and renovation','照明LED化':'LED lighting conversion','LED化':'LED lighting conversion','バリアフリー化改修':'barrier-free renovation','内部改修':'interior renovation','橋梁整備':'bridge development','橋梁耐震対策':'bridge seismic measures','管渠':'pipe laying','護岸':'revetment','河川改修':'river improvement'}
_WK='|'.join(sorted(map(re.escape,WK),key=len,reverse=True))
NUMT=[(r'\(?週休(\[#\d+\])日(?:交代制)?(?:工事)?\)?$',lambda m:f' ([#]-day weekends)'),(r'\(?その(\[#\d+\])\)?$',None)]
def phrase(s):
    """部品の訳が無いとき：末尾の決まった言い方（工事・購入・用地など）を外して訳す"""
    m=re.fullmatch(r'(.+?)\(([^()]+)\)',s)
    if m:
        a=phrase2(m.group(1)); 
        if a is None: return None
        b=phrase2(m.group(2)); return b and f'{a} ({b})'
    return phrase2(s,False)
def phrase2(s,rec=True):
    k=('np',strip(s))
    if k in PARTS: return bind(PARTS[k],s)
    m=re.fullmatch(r'週休(\[#\d+\])日(交代制)?(?:工事)?',s)
    if m: return f'{m.group(1)}-day weekends'+(' in rotation' if m.group(2) else '')
    m=re.fullmatch(r'その(\[#\d+\])',s)
    if m: return f'part {m.group(1)}'
    m=re.fullmatch(r'第?(\[#\d+\])(期|工区|年|回|次)(?:工事)?',s)
    if m: return {'期':f'phase {m.group(1)}','工区':f'section {m.group(1)}','年':f'year {m.group(1)}','回':f'No. {m.group(1)}','次':f'phase {m.group(1)}'}[m.group(2)]
    m=re.fullmatch('('+_WK+')(工事)?',s)
    if m: return WK[m.group(1)]+(' works' if m.group(2) else '')
    m=re.fullmatch('(.+?)(?:の)?('+_WK+')(工事|事業)?(?:の|に係る)?(?:工事)?(?:請負変更|請負)?(その\\[#\\d+\\])?',s)
    if m and len(strip(m.group(1)))>1 and not re.search(r'[をはがにで]',m.group(1)):
        x=fac(m.group(1)); t=f' part {m.group(4)[2:]}' if m.group(4) else ''
        return x and f'{x} {WK[m.group(2)]}'+({'工事':' works','事業':' project'}.get(m.group(3),''))+t
    m=re.fullmatch(r'(.+?)(?:の)?(購入|買入れ?|取得|売買|用地|地内|用備品|車両|用地取得|用地購入)',s)
    if m and not re.search(r'[をはがにで]',m.group(1)):
        x=fac(m.group(1)); w=m.group(2)
        if x is None: return None
        return f'site in {x}' if w=='地内' else f'{x} '+{'用地':'site','用備品':'equipment','車両':'vehicles','用地取得':'site acquisition','用地購入':'site purchase','売買':'sale and purchase','取得':'acquisition'}.get(w,'purchase')
    m=re.fullmatch(r'(.+?)(?:ほか|他|外)(\[#\d+\])(施設|箇所|か所|校|園|館|件|路線|品目|点|棟)',s)
    if m:
        x=fac(m.group(1)); return x and f'{x} and {m.group(2)} other '+{'施設':'facilities','箇所':'locations','か所':'locations','校':'schools','園':'nursery schools','館':'halls','件':'items','路線':'routes','品目':'items','点':'items','棟':'buildings'}[m.group(3)]
    if re.search('(公民館|センター|会館|図書館|体育館|児童館|老人憩の家|集会所|公園|広場|小学校|中学校|保育園|保育所|幼稚園|こども園|グラウンド|グランド|プール|住宅|駐車場|庁舎|病院|学校|施設|ホール|資料館|美術館|博物館|斎場|火葬場|球場|武道場|武道館|消防署|会館|市民館|の里|の家|の館|橋)$',s) and not re.search(r'[をはが]',s): return fac(s)
    if rec:
        MISS[k]+=1
    return None
def part(k,s):
    key=strip(s)
    if re.fullmatch(r'(\[(M|#|FY|Y|AMT)\d*\])+',s): return s.replace('][','] [')
    e=PARTS.get((k,key))
    if e is None and k=='np':
        b=collections.Counter(MISS);x=npx(s)
        if x: return x
        if MISS!=b: return None
        x=phrase(s)
        if x: return x
        if MISS!=b: return None
    if e is None: MISS[(k,key)]+=1;return None
    return bind(e,s)
# 「Xの充実」「Xを図ること」など、要望の中身の末尾。X と分けて訳す
NT={'充実':'enhancement of {}','拡充':'expansion of {}','充実強化':'enhancement and strengthening of {}','拡充強化':'expansion and strengthening of {}','充実・強化':'enhancement and strengthening of {}','充実及び強化':'enhancement and strengthening of {}','強化':'strengthening of {}','改善':'improvement of {}','堅持':'maintenance of {}','堅持及び拡充':'maintenance and expansion of {}','堅持と拡充':'maintenance and expansion of {}','堅持・拡充':'maintenance and expansion of {}','維持':'maintenance of {}','継続':'continuation of {}','存続':'continuation of {}','確保':'securing of {}','推進':'promotion of {}','促進':'promotion of {}','整備':'development of {}','創設':'creation of {}','新設':'creation of {}','実現':'realisation of {}','実施':'implementation of {}','早期実現':'early realisation of {}','早期実施':'early implementation of {}','早期制定':'early enactment of {}','制定':'enactment of {}','早期成立':'early enactment of {}','成立':'enactment of {}','見直し':'review of {}','抜本的見直し':'fundamental review of {}','改革':'reform of {}','廃止':'abolition of {}','撤廃':'abolition of {}','中止':'cancellation of {}','撤回':'withdrawal of {}','削減':'reduction of {}','増額':'an increase in {}','増員':'an increase in {}','減額':'a reduction in {}','引き上げ':'an increase in {}','引上げ':'an increase in {}','引き下げ':'a reduction in {}','引下げ':'a reduction in {}','軽減':'reduction of {}','解決':'resolution of {}','早期解決':'early resolution of {}','根絶':'eradication of {}','防止':'prevention of {}','支援':'support for {}','設置':'establishment of {}','提出':'submission of {}','改正':'amendment of {}','一部改正':'partial amendment of {}','廃絶':'abolition of {}','導入':'introduction of {}','確立':'establishment of {}','向上':'improvement of {}','拡大':'expansion of {}','縮小':'reduction of {}','是正':'correction of {}','延長':'extension of {}','無償化':'making {} free of charge','締結':'conclusion of {}','施行':'enforcement of {}','保障':'guarantee of {}','救済':'relief for {}','育成':'development of {}','活用':'use of {}','復活':'restoration of {}','復元':'restoration of {}','凍結':'freezing of {}','公開':'disclosure of {}','開催':'holding of {}','採択':'adoption of {}','承認':'approval of {}','変更':'change to {}','設立':'establishment of {}','選任':'selection of {}','批准':'ratification of {}','助成':'subsidies for {}','補助':'subsidies for {}','増設':'increase in {}','委託':'entrustment of {}','処分':'disposal of {}','補正':'amendment of {}','策定':'formulation of {}','運営':'operation of {}','管理':'management of {}','再開':'resumption of {}','処遇改善':'improvement of the working conditions of {}','待遇改善':'improvement of the working conditions of {}','一部変更':'partial change to {}','締結に関する協議':'consultation on the conclusion of {}','追加補正':'additional amendment of {}','問責':'censure of {}','額の決定':'determination of the amount of {}'}
_NT='|'.join(sorted(map(re.escape,NT),key=len,reverse=True))
NV=[(r'(.+)を(?:求める|要請する|要望する)(?:意見書|こと|件)?','calling for {}'),(r'(.+)を図る(?:こと|ための.{0,0})?','pursuing {}'),(r'(.+)を(?:行う|実施する)(?:こと)?','implementing {}'),(r'(.+)を定める(?:こと)?','establishing {}'),(r'(.+)に関する(?:こと|件)','{}'),(r'(.+)に関する協議','consultation on {}'),(r'(.+)に関する協定','agreement on {}'),(r'(.+)に関する規約','articles on {}'),(r'(.+)に伴う財産処分','disposal of property following {}'),(r'(.+)に伴う規約の変更','change to the articles following {}'),(r'(.+)に対する支援','support for {}'),(r'(.+)に対する補助','subsidies for {}'),(r'(.+)に抗議する(?:こと)?','protesting against {}'),(r'(.+)に反対する(?:こと)?','opposing {}'),(r'(.+)に対する市町の負担','contributions by municipalities to {}'),(r'(.+)を(?:変更|改正)する(?:こと)?','amending {}'),(r'(.+)を設置する(?:こと)?','establishing {}'),(r'(.+)を提出すること','submitting {}')]
TW=re.compile('(条例|規則|予算|決算|決算認定|決議|決議案|意見書|意見書の提出|意見書提出|請願書?|陳情書?|の選任|の任命|継続調査|計算書|計画の変更|条例の制定|一部改正|路線の認定)$')
_npd=0
def npx(s):
    global _npd
    if _npd>12 or len(s)<4: return None
    _npd+=1
    try: return npx2(s)
    finally: _npd-=1
def _split(s):
    """かっこの外の 、 及び 並びに と ・で、前が末尾語で終わるところだけ切る"""
    out=[];d=0;i=0;b=0
    while i<len(s):
        if s[i] in '(「『': d+=1
        elif s[i] in ')」』': d-=1
        elif d==0 and i>b:
            m=re.match('(、及び|、並びに|及び|並びに|、|と|・)',s[i:])
            if m and re.search('の(?:'+_NT+')$',s[b:i]): out.append(s[b:i]);i+=len(m.group(1));b=i;continue
        i+=1
    return out+[s[b:]]
def npx2(s):
    if TW.search(s):
        x=tr(s,top=False)
        if x: return lc(x)
    m=re.fullmatch(r'「([^「」]+)」',s)
    if m: return q(part('np',m.group(1)),lambda x:f'"{x}"')
    P=_split(s)
    if len(P)>1 and all(len(p)>3 for p in P):
        o=[part('np',p) for p in P]
        return None if None in o else ', '.join(o[:-1])+(' and ' if len(o)==2 else ', and ')+o[-1]
    for rx,t in NV:
        m=re.fullmatch(rx,s)
        if m and not re.search('[をは]',m.group(1)) and len(m.group(1))>2: return q(part('np',m.group(1)),t.format)
    m=re.fullmatch('(.+)の('+_NT+')(?:を図ること|をすること|すること)?',s)
    if m and not re.search('[をは]',m.group(1)) and len(m.group(1))>1: return q(part('np',m.group(1)),NT[m.group(2)].format)
    return None
# ---- 条例の名前 ----
PREFN={'愛知県':'Aichi Prefecture','三重県':'Mie Prefecture','岐阜県':'Gifu Prefecture'}
def org(s):
    """先頭の団体名。戻り値＝(英語＋空白, 残り)"""
    m=re.match(r'(?:(?:愛知県|三重県|岐阜県)?[^\[\]()（）、]{1,4}郡)(?=\[M\d)',s)
    if m: s=s[m.end():]
    m=re.match(r'(?:愛知県|三重県|岐阜県)(?=\[M\d)',s)
    if m: s=s[m.end():]
    m=re.match(r'\[M\d+\]',s)
    if m: return m.group()+' ',s[m.end():]
    for a,b in PREFN.items():
        if s.startswith(a): return b+' ',s[len(a):]
    return '',s
KN={'条例':'Ordinance','規則':'Rules','要綱':'Guidelines','規程':'Regulations'}
TAIL=[('の設置及び管理等','the Establishment, Management, etc. of {}'),('の設置、管理及び運営','the Establishment, Management and Operation of {}'),('の設置及び管理運営','the Establishment, Management and Operation of {}'),('の設置及び運営','the Establishment and Operation of {}'),('の設置並びに管理','the Establishment and Management of {}'),('の設置、管理','the Establishment and Management of {}'),('の設置及び管理','the Establishment and Management of {}'),('の設置、管理等','the Establishment, Management, etc. of {}'),('設置及び管理','the Establishment and Management of {}'),('の設置と管理','the Establishment and Management of {}'),('の管理及び運営','the Management and Operation of {}'),('の設置等','the Establishment, etc. of {}'),('の設置','the Establishment of {}'),('の管理','the Management of {}'),('の運営','the Operation of {}'),('管理','the Management of {}')]
def oname(s):
    """条例の名前の中身。「Xの設置及び管理」は X（施設の名前）だけを訳す"""
    k=('ord',strip(s))
    if k in PARTS: return bind(PARTS[k],s)
    for a,b in TAIL:
        if s.endswith(a) and len(s)>len(a)+1:
            x=fac(s[:-len(a)]);return x and b.format(x)
    for a,b in OSUF:
        if s.endswith(a) and len(s)>len(a)+1:
            h=s[:-len(a)].rstrip('の')
            if re.search(r'[をはが]',h): break
            x=oname(h); return x and b.format(x)
    if s.endswith('設置') and len(s)>3 and not re.search(r'[をはが]',s):
        x=oname(s[:-2]); return x and f'Establishment of {x}'
    if any(s.endswith(a) for a,_ in SUF) and not re.search(r'[をはが]|[()「」、]',s): return fac(s)
    return part('ord',s)
OSUF=sorted([('審議会設置','Establishment of the {} Council'),('審議会','{} Council'),('協議会設置','Establishment of the {} Conference'),('協議会','{} Conference'),('委員会設置','Establishment of the {} Committee'),('委員会','{} Committee'),('基金','{} Fund'),('基金設置','Establishment of the {} Fund'),('特別会計設置','Establishment of the {} Special Account'),('特別会計','{} Special Account'),('の設置、管理及び処分','the Establishment, Management and Disposal of the {}'),('分担金徴収','Collection of {} Contributions'),('受益者負担金','{} Beneficiary Contributions')],key=lambda x:-len(x[0]))
def fac(s):
    """施設・団体の名前。「AとB」は分けて訳し、立・営は Municipal とする"""
    k=('fac',strip(s))
    if k in PARTS: return bind(PARTS[k],s)
    P=re.split(r'、|及び|並びに',s)
    if len(P)>1 and all(len(p)>1 for p in P) and s.count('(')==s.count(')')==0:
        out=[fac(p) for p in P]
        return None if None in out else ', '.join(out[:-1])+' and '+out[-1]
    o,r=org(s)
    if o and re.match(r'[立営]',r): o+='Municipal ';r=r[1:]
    if not r: return o.strip()
    if o or r!=s:
        x=fac(r); return x and o+x
    for a,b in SUF:
        if s.endswith(a) and len(s)>len(a):
            h=s[:-len(a)].rstrip('の')
            m=re.fullmatch(r'\(仮称\)(.*)',h); pre='(provisional name) ' if m else ''
            if m: h=m.group(1)
            if not h: return pre+b
            m=re.fullmatch(r'旧(.+)',h)
            if m: pre+='Former ';h=m.group(1)
            if re.search(r'[をはがに]|[()、・「」]',h) and not re.fullmatch('[ぁ-んァ-ヶー]+',h): break
            x=part('name',h);return x and f'{pre}{x} {b}'
    return part('fac',s)
SUF=sorted([('コミュニティセンター','Community Centre'),('コミュニティーセンター','Community Centre'),('生涯学習センター','Lifelong Learning Centre'),('ふれあいセンター','Fureai Centre'),('老人福祉センター','Welfare Centre for the Elderly'),('福祉センター','Welfare Centre'),('保健センター','Health Centre'),('保健福祉センター','Health and Welfare Centre'),('市民センター','Civic Centre'),('地区市民センター','District Civic Centre'),('文化センター','Cultural Centre'),('子育て支援センター','Child-Rearing Support Centre'),('地域子育て支援センター','Community Child-Rearing Support Centre'),('学校給食センター','School Lunch Centre'),('給食センター','School Lunch Centre'),('デイサービスセンター','Day Service Centre'),('農村環境改善センター','Rural Environment Improvement Centre'),('高齢者生きがい活動センター','Activity Centre for the Elderly'),('勤労青少年ホーム','Working Youth Home'),('青少年センター','Youth Centre'),('防災センター','Disaster Prevention Centre'),('児童センター',"Children's Centre"),('環境センター','Environment Centre'),('クリーンセンター','Clean Centre'),('浄化センター','Purification Centre'),('センター','Centre'),('地区公民館','District Community Learning Centre'),('公民館','Community Learning Centre'),('中央公民館','Central Community Learning Centre'),('地区市民館','District Civic Hall'),('市民館','Civic Hall'),('市民会館','Civic Hall'),('文化会館','Cultural Hall'),('会館','Hall'),('図書館','Library'),('体育館','Gymnasium'),('総合体育館','General Gymnasium'),('児童館',"Children's Hall"),('老人憩の家','Rest House for the Elderly'),('老人いこいの家','Rest House for the Elderly'),('集会所','Assembly Hall'),('小規模集会施設','Small Assembly Facility'),('公園','Park'),('運動公園','Sports Park'),('緑地','Green Space'),('広場','Plaza'),('運動広場','Sports Ground'),('多目的広場','Multipurpose Plaza'),('小学校','Elementary School'),('小学校校舎','Elementary School building'),('小学校体育館','Elementary School gymnasium'),('中学校','Junior High School'),('中学校校舎','Junior High School building'),('中学校体育館','Junior High School gymnasium'),('高等学校','High School'),('特別支援学校','Special Needs School'),('保育園','Nursery School'),('保育所','Nursery School'),('幼稚園','Kindergarten'),('こども園','Centre for Early Childhood Education and Care'),('グラウンド','Ground'),('グランド','Ground'),('プール','Swimming Pool'),('市営住宅','Municipal Housing'),('住宅','Housing'),('駐車場','Car Park'),('自転車等駐車場','Bicycle Parking'),('自転車駐車場','Bicycle Parking'),('庁舎','Office Building'),('支所','Branch Office'),('市民病院','Municipal Hospital'),('病院','Hospital'),('診療所','Clinic'),('歴史民俗資料館','Museum of History and Folklore'),('資料館','Museum'),('美術館','Museum of Art'),('博物館','Museum'),('斎場','Funeral Hall'),('火葬場','Crematorium'),('霊園','Cemetery'),('墓地','Cemetery'),('球場','Baseball Stadium'),('野球場','Baseball Ground'),('武道場','Martial Arts Hall'),('武道館','Martial Arts Hall'),('消防署','Fire Station'),('消防団','Fire Corps'),('橋','Bridge'),('大橋','Ohashi Bridge'),('トンネル','Tunnel'),('財産区','property ward'),('衛生組合','Sanitation Association'),('環境組合','Environmental Association'),('消防組合','Fire Services Association'),('広域消防組合','Wide-Area Fire Services Association'),('広域事務組合','Wide-Area Administrative Association'),('広域行政事務組合','Wide-Area Administrative Association'),('事務組合','Administrative Association'),('水道企業団','Water Supply Authority'),('組合','Association'),('広域連合','Wide-Area Local Public Body'),('土地開発公社','Land Development Corporation'),('土地区画整理事業','Land Readjustment Project'),('町地内','-cho'),('地内','area'),('駅','Station'),('放課後児童クラブ',"After-School Children's Club"),('ホール','Hall'),('スポーツセンター','Sports Centre'),('配水池','Distributing Reservoir'),('浄水場','Water Purification Plant'),('ポンプ場','Pumping Station'),('処理場','Treatment Plant'),('漁港','Fishing Port'),('道の駅','Roadside Station'),('児童公園',"Children's Park"),('小学校校舎等','Elementary School buildings, etc.'),('小学校屋内運動場','Elementary School gymnasium'),('養護老人ホーム','Nursing Home for the Elderly'),('特別養護老人ホーム','Special Nursing Home for the Elderly'),('基金','Fund')],key=lambda x:-len(x[0]))
def ordn(s):
    """条例・規則の名前 → 冠詞なしの名前"""
    m=re.fullmatch(r'(.+(?:条例|規則|要綱)等?)の?(一部)?(?:を|の)?(?:改正|改定)する(等の)?(条例|規則|要綱)(等?)',s)
    if m: return q(ords(m.group(1)),lambda x:f'{KN[m.group(4)]} {"partially " if m.group(2) else ""}amending{", etc." if m.group(3) else ""} {x}')
    m=re.fullmatch(r'(.+(?:条例|規則|要綱)等?)を廃止する(等の)?(条例|規則|要綱)',s)
    if m: return q(ords(m.group(1)),lambda x:f'{KN[m.group(3)]} repealing{", etc." if m.group(2) else ""} {x}')
    m=re.fullmatch(r'(.+条例)(?:の)?(臨時)?特例(?:に関する|を定める)条例',s)
    if m: return q(ords(m.group(1)),lambda x:f'Ordinance on {"Temporary " if m.group(2) else ""}Special Provisions of {x}')
    m=re.fullmatch(r'(.+?)に伴う関係条例(?:の規定)?の(整備|整理)(?:に関する|を行う)条例',s)
    if m: return q(part('np',m.group(1)),lambda x:f'Ordinance on the arrangement of related ordinances following {x}')
    o,r=org(s)
    m=re.fullmatch(r'(.+?)(?:に関する|を定める)(条例|規則|要綱|規程)',r)
    if m and '条例' not in m.group(1):
        x=oname(m.group(1).lstrip('の'));return x and f'{o}{KN[m.group(2)]} on {x}'
    m=re.fullmatch(r'(.+?)(条例|規則|要綱|規程)',r)
    if m and '条例' not in m.group(1):
        x=oname(m.group(1).lstrip('の'));return x and (f'{o}{KN[m.group(2)]} on {x}' if re.match(r'the [A-Z]',x) or re.search(r' (of|for|on|to|in|from|by|through|with|under|concerning|based on) ',x) else f'{o}{x} {KN[m.group(2)]}')
    return None
def ords(s):
    """「A条例及びB条例」「A条例等」→ the A Ordinance and the B Ordinance"""
    etc=''
    if s.endswith('条例等'): s=s[:-1];etc=' and others'
    if s in('関係条例','関連条例'): return 'related ordinances'+etc
    if s in('条例',): return 'the ordinance'+etc
    if re.search(r'(?:改正|改定|廃止)する(?:等の)?(?:条例|規則)$|特例(?:に関する|を定める)条例$|関係条例(?:の規定)?の整[備理]',s):
        snap=collections.Counter(MISS); x=ordn(s)
        if x: return 'the '+x+etc
        if MISS!=snap and not re.search('及び',s): return None
        MISS.clear(); MISS.update(snap)
    P=re.split(r'(?:(?<=条例)|(?<=規則)|(?<=要綱))(?:、|及び|並びに|ならびに|および|と)',s)
    out=[]
    for p in P:
        x=ordn(p)
        if not x: return None
        out.append('the '+x)
    return (out[0] if len(out)==1 else ', '.join(out[:-1])+' and '+out[-1])+etc
# ---- 会計 ----
def acct(s):
    for a,b in(('歳入歳出',''),('会計会計','会計')): s=s.replace(a,b)
    k=('acct',strip(s))
    if k in PARTS: return bind(PARTS[k],s)
    for a,b in (('特別委会計','特別会計'),('特別改正','特別会計'),('特別特別','特別')): s=s.replace(a,b)
    m=re.fullmatch(r'(.+?会計)(予算|決算|利益(?:の)?処分|決算(?:の)?認定|利益剰余金|積立金)(?:及び|並びに)?',s)
    if m:
        x=acct(m.group(1)); t={'予算':'budget','決算':'final accounts','利益剰余金':'retained earnings','積立金':'reserve fund'}.get(m.group(2)) or ('profit disposal' if '利益' in m.group(2) else 'approval of final accounts')
        return x and f'{x} {t}'
    P=re.split(r'及び|並びに',s)
    if len(P)>1 and all(len(p)>2 for p in P):
        out=[]
        for p in P:
            o,r=org(p); x=acct(r)
            if x is None: return None
            out.append(o+x)
        return ', '.join(out[:-1])+' and '+out[-1]
    o,r=org(s.lstrip('・'))
    if o: x=acct(r); return x and o+x
    m=re.fullmatch(r'(立|市営|町営|村営)(.+)',s)
    if m: x=acct(m.group(2)); return x and 'municipal '+x
    for a,b in ACS:
        if s.endswith(a) and len(s)>len(a):
            x=part('ac',s[:-len(a)].rstrip('の')); return x and (f'{x} {b}' if b else x)
    return part('acct',s)
ACS=sorted([('特別会計','special account'),('事業特別会計','special account'),('事業費特別会計','special account'),('事業等特別会計','special account'),('事業会計','enterprise account'),('事業等会計','enterprise account'),('事業','enterprise'),('事業等','enterprise, etc.'),('会計','account'),('一般会計','general account'),('会計に係る歳計','account annual accounts')],key=lambda x:-len(x[0]))
W=r'(?:の件|のこと|の議決|する件)?'
POST=[('監査委員','audit commissioner'),('公平委員会(?:の)?委員','member of the Equity Commission'),('教育委員会(?:の)?委員','member of the Board of Education'),('教育委員会教育長|教育長','superintendent of education'),('農業委員会(?:の)?委員','member of the Agricultural Committee'),('固定資産評価審査委員会(?:の)?委員','member of the Fixed Asset Valuation Review Committee'),('固定資産評価員','fixed asset assessor'),('副市長','deputy mayor'),('副町長','deputy mayor'),('副村長','deputy mayor'),('人権擁護委員(?:の)?候補者','candidate for Human Rights Volunteer'),('人権擁護委員','candidate for Human Rights Volunteer'),('財産区管理会(?:の)?委員','member of the property ward management board'),('財産区管理委員','property ward management member'),('選挙管理委員(?:会委員)?','member of the Election Administration Commission'),('収用委員会(?:の)?委員','member of the Expropriation Commission'),('公安委員会(?:の)?委員','member of the Public Safety Commission'),('人事委員会(?:の)?委員','member of the Personnel Commission'),('土地利用審査会(?:の)?委員','member of the Land Use Review Board'),('副知事','vice governor'),('監査委員\\(議会選出\\)','audit commissioner (chosen from the assembly)'),('教育委員','member of the Board of Education'),('[^\\[、及]{2,6}財産区管理(?:会の?)?委員','PW'),('農業委員','agricultural committee member'),('政治倫理審査会(?:の)?委員','member of the Political Ethics Review Board')]
ACT={'選任':'selection','任命':'appointment','推薦':'recommendation','選挙':'election','委嘱':'commissioning'}
def post(s):
    o,r=org(s)
    for a,b in POST:
        if re.fullmatch(a,r):
            if b=='PW':
                x=part('fac',re.match(r'(.+?財産区)',r).group(1));return x and f'a management member of the {o}{x}'
            art='an' if b[0]=='a' and not o else 'a'
            return f'{art} {o}{b}' if not b.startswith(('member','candidate')) else (f'a {b}' if not o else f'a {b.replace("the ","the "+o,1)}' if 'the ' in b else f'a {b} in {o.strip()}')
    return None
DISP=r'専決処分(?:を)?(?:した)?(?:事件|事項|の件|もの)?(?:の|を|に関し)?'
R=[]
def rule(p):
    def d(f): R.append((re.compile(p),f));return f
    return d
def q(x,f): return None if x is None else f(x)
PERSON=re.compile(r'(?:[一-龥々ヶケぁ-んァ-ヶー髙﨑]{2,8})(?:氏|さん|君|議員)?')
def paren(y,x=''):
    """かっこの中"""
    if (x and re.search(r'selection|appointment|recommendation|lection of|commissioning|opinion on the rec',x) and PERSON.fullmatch(y)) or re.fullmatch(r'[一-龥々髙﨑]{2,6}(?:氏|さん)',y): return re.sub(r'(氏|さん|君)$','',y)
    m=re.fullmatch(r'補?正?第(\[#\d+\])号(?:補正)?',y)
    if m: return f'No. {m.group(1)}'
    m=re.fullmatch(r'第(\[#\d+\])回',y)
    if m: return f'No. {m.group(1)}'
    if y=='案': return 'draft'
    if y in('追加','追加提案'): return 'additional'
    if y=='仮称': return 'provisional name'
    x=part('np',y) if ('np',strip(y)) in PARTS else tr(y,top=False)
    return q(x,lc) if x else part('np',y)
@rule(r'(?:報告|諮問|承認|同意|認定|選任)?(議案|議第|第|請願第|陳情第|発議第|報告第|諮問第|意見書案第|認定第|同意第|承認第|議員提出議案第|委員会提出議案第|請願書?第|受理番号第?)?第?(\[#\d+\])号(?:議案|請願|陳情)?[:・、]?(.+)')
def _(m):
    if m.group(3).startswith(('線','棟','館','機','井','工','池','橋','国','踏','幹','公','炉','墳','墓','車','地','の','及','、',')','分','に','被','補')) and not m.group(3).startswith(('地方','公平','公の','公共','国民','工事','車両')): return None
    k='Petition' if '請願' in m.group(0)[:12] else 'Request' if '陳情' in m.group(0)[:12] else 'Report' if m.group(0).startswith('報告') else 'Bill'
    x=tr(m.group(3));return q(x,lambda x:f'{k} No. {m.group(2)}: {lc(x)}')
@rule(r'第?(\[#\d+\])号議案')
def _(m): return f'Bill No. {m.group(1)}'
@rule(r'\((議員提出議案|継続審査|委員会提出議案|追加|撤回)\)(.+)')
def _(m):
    a=part('mark',m.group(1));b=tr(m.group(2));return a and b and f'[{a}] {b}'
@rule(r'(.+)\((.+)\)')
def _(m):
    # 外側のかっこ
    s=m.group(0);d=0
    for i in range(len(s)-1,-1,-1):
        if s[i]==')': d+=1
        elif s[i]=='(':
            d-=1
            if d==0: break
    a,b=s[:i],s[i+1:-1]
    if d or not a: return None
    a=TT.canon(a)
    x=tr(a);y=paren(b,x or '')
    return x and y and f'{x} ({y})'
@rule(r'(.+\))(?:の(?:件|議決|提出))')
def _(m): return tr(m.group(1))
@rule(r'(\[#\d+\])件(?:\(([^()]*)\))?:(.+)')
def _(m):
    P=[p for p in re.split(r'/',m.group(3)) if p]; out=[tr(p) for p in P]
    n=paren(m.group(2)) if m.group(2) else ''
    if None in out or n is None: return None
    return f'{m.group(1)} items{" ("+n+")" if n else ""}: '+'; '.join(out)
@rule(r'([^/]+(?:/[^/]+)+)')
def _(m):
    out=[tr(p) for p in m.group(1).split('/') if p.strip()]
    return None if None in out else '; '.join(out)
@rule(r'(?:専決処分した事件の承認|専決処分について承認を求める件|専決処分の承認を求めること)(?:について)?(\[(?:FY|M)\d+\].+)')
def _(m): return q(tr(m.group(1)),lambda x:'Approval of discretionary action: '+lc(x))
@rule(r'専決した(.+)')
def _(m): return q(tr(m.group(1)),lambda x:'Discretionary action: '+lc(x))
@rule(r'(?:\((専決第\[#\d+\]号)\)|専決?第(\[#\d+\])号)[:・]?(.+)')
def _(m):
    n=m.group(2) or re.search(r'\[#\d+\]',m.group(1)).group()
    return q(tr(m.group(3)),lambda x:f'Discretionary Action No. {n}: {lc(x)}')
@rule(r'\(継続審査とすること\)(.+)')
def _(m): return q(tr(m.group(1)),lambda x:'(continued deliberation) '+x)
# 専決処分
@rule(DISP+r'(?:の)?(報告及び承認|報告並びに(?:その)?承認|報告及び承認を求める|承認を求める|承認|報告|専決処分)?(?:を求める|の承認|を報告する|を求めることに|する)?(?:こと)?(?:について)?(?:の件)?[:、]?(.*)')
def _(m):
    k=m.group(1) or ''; h='Report on and approval of discretionary action' if '報告' in k and '承認' in k else 'Report on discretionary action' if '報告' in k else 'Approval of discretionary action' if '承認' in k else 'Discretionary action'
    r=m.group(2)
    if not r: return h
    if re.match(r'(?:の|に|を|と|及び|し)',r): return None
    x=tr(r.strip('-―')); return q(x,lambda x:f'{h}: {lc(x)}')
@rule(r'(.+?)(?:に関する|の|に係る|を)専決処分(?:の)?(承認|報告)?(?:を求める)?(?:こと)?')
def _(m): return q(tr(m.group(1)),lambda x:('Approval of d' if m.group(2)=='承認' else 'Report on d' if m.group(2) else 'D')+'iscretionary action: '+lc(x))
@rule(r'(.+(?:条例|規則|要綱|規程)等?)の一部を(?:改正|変更)する(?:条例|規則|要綱|規程)(?:の一部を改正する条例)?(の?制定|を制定する|の?制定の件)?'+W)
def _(m): return q(ords(m.group(1)),lambda x:('Enactment of an ordinance' if m.group(2) else 'Rules' if 'する規則' in m.group(0) else 'Guidelines' if 'する要綱' in m.group(0) else 'Ordinance')+' partially amending '+x)
@rule(r'(.+(?:条例|規則|要綱|規程)等?)の?一部(?:改正|を改正する|の改正|変更)'+W)
def _(m): return q(ords(m.group(1)),lambda x:'Partial amendment of '+x)
@rule(r'(.+(?:条例|規則|要綱|規程)等?)の(?:全部|全て)を改正する条例(の?制定|を制定する)?'+W)
def _(m): return q(ords(m.group(1)),lambda x:('Enactment of an ordinance' if m.group(2) else 'Ordinance')+' fully amending '+x)
@rule(r'(.+(?:条例|規則|要綱|規程)等?)の全部(?:改正|を改正する)'+W)
def _(m): return q(ords(m.group(1)),lambda x:'Full amendment of '+x)
@rule(r'(.+(?:条例|規則|要綱|規程)等?)を(?:改正|廃止)する条例(の?制定|を制定する)?'+W)
def _(m): return q(ords(m.group(1)),lambda x:('Enactment of an ordinance' if m.group(2) else 'Ordinance')+(' repealing ' if '廃止' in m.group(0) else ' amending ')+x)
@rule(r'(.+条例等?)(?:の|を)(改正|廃止)(?:する)?'+W)
def _(m): return q(ords(m.group(1)),lambda x:('Repeal of ' if m.group(2)=='廃止' else 'Amendment of ')+x)
@rule(r'(.+?)に伴う(?:関係|関連)(?:する)?条例の(整備|整理|改正|整備等|整理等|一部改正)(?:に関する|を行う|を図る|する)?(?:条例)?(の?制定|を制定する)?'+W)
def _(m): return q(part('np',m.group(1)),lambda x:('Enactment of an ordinance' if m.group(3) else 'Ordinance')+' on the arrangement of related ordinances following '+x)
@rule(r'(.+条例)(?:の|を)(?:新規)?制定(?:する)?'+W)
def _(m): return q(ords(m.group(1)),lambda x:'Enactment of '+x)
@rule(r'(.+条例(?:等)?(?:の一部を改正する条例|を廃止する条例)?)\(?案\)?')
def _(m): return q(tr(m.group(1)),lambda x:x+' (draft)')
@rule(r'(.+(?:条例|規則|要綱))'+W)
def _(m): return q(ords(m.group(1)),lambda x:uc(x[4:]) if x.startswith('the ') else uc(x))
# 予算・決算
def _sp(m):
    if m.group(5)=='欠損金': return 'deficit'
    if m.group(4)=='資本': return 'capital surplus'
    if m.group(3): return 'unappropriated retained earnings'
    return 'retained earnings' if m.group(4) else 'surplus'
BUD=r'(\[FY\d+\])度?(?:に係る|の)?(.*?)'
@rule(BUD+r'(暫定|補正|当初|骨格)?予算(?:書)?(?:\((?:補正)?第(\[#\d+\])(?:号|回)\)|(?:補正)?第(\[#\d+\])(?:号|回))?(案)?(?:を定める|を?議決|の(?:議決|補正|件))?')
def _(m):
    o,r=org(m.group(2)); 
    if r in('','会計'): a=''
    else:
        a=acct(r)
        if a is None: return None
        a+=' '
    n=m.group(4) or m.group(5)
    k={'補正':'supplementary ','暫定':'provisional ','当初':'initial ','骨格':'skeleton ',None:''}[m.group(3)]
    return f'{m.group(1)} {o}{a}{k}budget'+(f' (No. {n})' if n else '')+(' (draft)' if m.group(6) else '')
@rule(r'([^\[]*?(?:\[M\d+\])?[^\[]*?会計)(補正)?予算(?:\((?:補正)?第(\[#\d+\])(?:号|回)\)|(?:補正)?第(\[#\d+\])(?:号|回))?(案)?')
def _(m):
    o,r=org(m.group(1)); a=acct(r); n=m.group(3) or m.group(4)
    return a and uc(f'{o}{a} {"supplementary " if m.group(2) else ""}budget')+(f' (No. {n})' if n else '')+(' (draft)' if m.group(5) else '')
@rule(BUD+r'(?:の)?(未処分)?(利益|資本)?(?:の)?(剰余金|余剰金|欠損金)?(?:の)?(?:処分|処理)(?:及び|並びに|と)(?:同会計)?(?:歳入歳出)?決算(?:の)?(?:の認定|認定)(?:を求める)?'+W)
def _(m):
    o,r=org(m.group(2)); a=acct(r); return a and f'{"Treatment" if "処理" in m.group(0) else "Disposal"} of the {m.group(1)} {o}{a} {_sp(m)} and approval of the final accounts'
@rule(BUD+r'(?:の)?(未処分)?(利益|資本)?(?:の)?(剰余金|余剰金|欠損金)?(?:の)?(?:処分|処理)'+W)
def _(m):
    o,r=org(m.group(2)); a=acct(r); return a and f'Disposal of the {m.group(1)} {o}{a} {_sp(m)}'
@rule(BUD+r'(?:歳入歳出)?決算(?:の)?認定(?:を求める|に付する)?'+W)
def _(m):
    o,r=org(m.group(2).removesuffix('歳入歳出')); 
    a='' if r in('','各会計') else acct(r)
    if a is None: return None
    if r=='各会計': a='accounts'
    return f'Approval of the {m.group(1)} {o}{a+" " if a else ""}final accounts'
@rule(BUD+r'(?:歳入歳出)?決算(?:書)?(の報告|の提出)?')
def _(m):
    o,r=org(m.group(2).removesuffix('歳入歳出')); a='' if r=='' else acct(r)
    if a is None: return None
    return ('Report on the ' if m.group(3) else '')+f'{m.group(1)} {o}{a+" " if a else ""}final accounts'
@rule(BUD+r'(?:予算)?(?:の)?(繰越明許費?|継続費|事故繰越し?|建設改良費)?(?:の)?(?:予算)?(?:の)?(繰越し?|逓次繰越し?|精算)(?:額)?(?:の)?(?:使用)?(計算書|報告書)?(?:の)?(報告|提出)?'+W)
def _(m):
    if not(m.group(3) or '予算' in m.group(0)): return None
    o,r=org(m.group(2)); a='' if r=='' else acct(r)
    if a is None: return None
    k={'繰越明許費':'approved carry-over expenditure','繰越明許':'approved carry-over expenditure','継続費':'continuing expenditure','事故繰越':'accident-related carry-over','事故繰越し':'accident-related carry-over','建設改良費':'construction and improvement expenditure carry-over',None:'budget carry-over'}[m.group(3)]
    if '精算' in m.group(4): k+=' settlement'
    x=f'{m.group(1)} {o}{a+" " if a else ""}'
    if m.group(5): return (f'Report on the {x}' if m.group(6) else x)+('statement of ' if m.group(5)=='計算書' else 'report on ')+k
    return f'Report on the {x}{k}' if m.group(6) else x+k
@rule(r'(?:(\[FY\d+\])度?(?:の)?(?:決算に基づく|における|に係る)?)?(.*?)(?:の)?(?:財政)?健全化判断比率(等)?(?:及び|並びに|と|・)?(?:.*?会計)?(資金不足比率)?(等)?(?:の)?(報告)?'+W)
def _(m):
    o,r=org(m.group(2)); 
    if r not in('','決算','の','財政','決算に基づく','決算に係る'): return None
    return ('Report on the ' if m.group(6) else '')+f'{m.group(1)+" " if m.group(1) else ""}{o}ratios for measuring financial soundness'+(' and funding shortfall ratios' if m.group(4) else '')+(', etc.' if m.group(3) or m.group(5) else '')
@rule(r'(\[#\d+\])年度(\[M.+)')
def _(m): return q(tr(m.group(2),top=False),lambda x:f'(FY {m.group(1)}) {x}')
@rule(r'(\[M\d+\]|愛知県|三重県)([^\[\]]*?会計)(?:歳入歳出)?決算(認定|の認定)?')
def _(m):
    o=org(m.group(1))[0]; return q(acct(m.group(2)),lambda x:uc(('Approval of the ' if m.group(3) else '')+f'{o}{x} final accounts'))
@rule(r'(\[FY\d+\])(.+?)(事業)?繰越明許費(?:繰越)?計算書?')
def _(m):
    o,r=org(m.group(2))
    if r.endswith('会計'): x=acct(r)
    else: x=part('np',r)
    return x and f'{m.group(1)} {o}{x}{" project" if m.group(3) else ""} statement of approved carry-over expenditure'
@rule(r'(.*?会計)(の)?(継続費|事故繰越し?|繰越明許費|予算)(?:に係る|の)?(繰越し?(?:について)?)')
def _(m):
    g=re.match(r'\[FY\d+\]',m.group(1)); y=g.group()+' ' if g else ''; o,r=org(m.group(1)[g.end() if g else 0:]); k={'継':'continuing expenditure carry-over','事':'accident-related carry-over','繰':'approved carry-over expenditure','予':'budget carry-over'}[m.group(3)[0]]
    return q(acct(r),lambda x:f'{y}{o}{x} {k}')
@rule(r'(.*?会計)(繰越明許費|事故繰越し?)')
def _(m):
    g=re.match(r'\[FY\d+\]',m.group(1)); y=g.group()+' ' if g else ''; o,r=org(m.group(1)[g.end() if g else 0:])
    return q(acct(r),lambda x:f'{y}{o}{x} '+('approved carry-over expenditure' if m.group(2)[0]=='繰' else 'accident-related carry-over'))
@rule(r'(.+?予算(?:\((?:補正)?第\[#\d+\]号\))?)(?:の)?(修正案|再議(?:の件)?|附帯決議|に係る附帯決議|修正部分|修正以外)')
def _(m): return q(tr(m.group(1),top=False),lambda x:{'修正案':'Proposed amendment to the ','再議':'Reconsideration of the ','再議の件':'Reconsideration of the ','修正部分':'Amended part of the ','修正以外':'Unamended part of the '}.get(m.group(2),'Supplementary resolution on the ')+x)
@rule(r'(.+)(?:に対する|について)修正議決(?:した|された)部分を除く(?:その他の部分の原案)?')
def _(m): return q(tr(m.group(1),top=False),lambda x:'Original proposal (excluding the amended part) of '+lc(x))
@rule(r'(.+)※全(\[#\d+\])件')
def _(m): return q(tr(m.group(1),top=False),lambda x:f'{x} ({m.group(2)} items)')
@rule(r'\[M\d+\]と\[M\d+\]との間(?:における|の)(.+)')
def _(m):
    a=re.findall(r'\[M\d+\]',m.group(0))[:2]
    return q(tr(m.group(1),top=False) or part('np',m.group(1)),lambda x:uc(f'{x} (between {a[0]} and {a[1]})'))
# 人事
@rule(r'(.+?)(?:の)?(選任|任命|推薦|委嘱)(?:の)?(?:につき|に関し|について|に対する|に)?(?:議会の)?(?:の)?(同意|意見)?(?:を?(?:求める|得る)(?:こと)?)?(?:件)?'+W)
def _(m):
    x=post(m.group(1))
    if not x: return None
    a=f'the {ACT[m.group(2)]} of {x}'
    if m.group(3)=='同意': return ('Request for consent to ' if '求める' in m.group(0) else 'Consent to ')+a
    if m.group(3)=='意見': return 'Request for an opinion on '+a
    return uc(a[4:])
# 指定管理者
@rule(r'(?:公の施設(?:に係る|の|における))?指定管理者の指定(?:の期間の変更)?'+W)
def _(m): return 'Designation of a designated manager'+(' (change of designation period)' if '期間' in m.group(0) else '')
@rule(r'(.+?)(?:に係る|の|における|を管理する)指定管理者(?:の|を)指定(?:する)?(の変更|の期間の変更)?(?:こと)?'+W)
def _(m): return q(fac(m.group(1)),lambda x:('Change to the designation' if m.group(2) else 'Designation')+f' of the designated manager of {x}')
# 契約
CON=[('工事請負(?:変更)?契約','a construction contract'),('(?:動産|物品)(?:の)?(?:売買|購入|買入れ?|取得)?契約','a goods purchase contract'),('業務委託(?:変更)?契約|委託契約','a service contract'),('建物売買契約','a building purchase contract'),('土地売買契約','a land purchase contract'),('請負契約','a contract for works'),('契約','a contract'),('財産(?:の)?売買契約','a property purchase contract'),('売買契約','a purchase contract')]
@rule(r'(変更)?(.*?契約)(?:の)?(締結|変更|変更締結|一部変更|変更契約の締結|締結の変更|内容の変更)?(?:をする|を締結する|する)?(?:の議決|の報告)?(?:こと)?'+W)
def _(m):
    c=m.group(2); amend='変更' in m.group(0)
    for a,b in CON:
        if re.fullmatch(a,c): 
            return ('Amendment of ' if amend else 'Conclusion of ' if m.group(3) else '')+b if m.group(3) or amend else uc(b.split(' ',1)[1])
        k=re.fullmatch(r'(.+?)(?:の|に係る|に関する)?('+a+')',c)
        if k:
            x=part('np',k.group(1))
            if x is None: return None
            h='Amendment of ' if amend else 'Conclusion of ' if m.group(3) else ''
            b2=b if h else b.split(' ',1)[1]
            return uc(f'{h}{b2} for {x}')
    return None
@rule(r'(.*?)(財産|土地|物品|動産|建物|不動産)(?:の)?(取得|処分|購入|買入れ?|売払い?|無償譲渡|無償貸付け?|減額貸付け?|譲渡|譲与|貸付け?|交換|売却)(?:する)?(の変更)?'+W)
def _(m):
    o,r=org(m.group(1))
    if r not in('','の'): return None
    n={'財産':'property','土地':'land','物品':'goods','動産':'movable property','建物':'a building','不動産':'real estate'}[m.group(2)]
    v=m.group(3); a={'取得':'Acquisition of ','購入':'Purchase of ','処分':'Disposal of ','交換':'Exchange of '}.get(v) or ('Purchase of ' if v.startswith('買入') else 'Sale of ' if v[:2] in('売払','売却') else 'Free transfer of ' if v=='無償譲渡' else 'Free lease of ' if v.startswith('無償貸') else 'Reduced-rate lease of ' if v.startswith('減額') else 'Lease of ' if v.startswith('貸') else 'Transfer of ')
    return ('Change to the '+lc(a) if m.group(4) else a)+(o if o else '')+n
# 市道・損害賠償・和解・区域
@rule(r'(.*?)(市|町|村|県)?道(?:の)?路線(?:の)?(認定|廃止|変更|認定及び廃止|廃止及び認定|認定、廃止及び変更|認定及び変更|認定・廃止|廃止及び変更|認定、変更及び廃止|変更及び認定|認定・変更・廃止|廃止、認定及び変更)'+W)
def _(m):
    o,r=org(m.group(1))
    if r not in('',): return None
    k={'市':'city road routes','町':'town road routes','村':'village road routes','県':'prefectural road routes',None:'road routes'}[m.group(2)]
    v={'認定':'designation','廃止':'abolition','変更':'change'}; w=[v[x] for x in re.findall('認定|廃止|変更',m.group(3))]
    return uc(', '.join(w[:-1])+(' and ' if len(w)>1 else '')+w[-1])+f' of {o}{k}'
@rule(r'(和解)?(?:及び|並びに|と)?(?:これに伴う)?損害賠償(?:の)?(?:額)?(?:の|を)?(決定|定める|確定)(?:する)?(?:こと)?(?:及び|並びに)?(和解)?(?:する)?(?:こと)?'+W)
def _(m): return ('Settlement and determination' if m.group(1) or m.group(3) else 'Determination')+' of the amount of compensation for damage'
@rule(r'損害賠償の額(?:の決定|を定めること)(?:及び|並びに)和解(?:の成立)?'+W)
def _(m): return 'Settlement and determination of the amount of compensation for damage'
# 請願・意見書・陳情・決議
DOC={'意見書':'written opinion','請願書':'petition','請願':'petition','陳情書':'request','陳情':'request','要望書':'request','要望':'request','決議':'resolution'}
@rule(r'「(.+)」(?:の|に関する|を求める)?(意見書|請願書?|陳情書?|決議|要望書?)(案)?(?:の|を)?(提出|採択)?(?:を求める)?(?:する)?'+W)
def _(m):
    x=tr(m.group(1),top=False) or tr(m.group(1)+m.group(2),top=False) or part('np',m.group(1))
    return q(x,lambda x:('Submission of a ' if m.group(4)=='提出' else 'Adoption of a ' if m.group(4) else '')+(DOC[m.group(2)] if m.group(4) else uc(DOC[m.group(2)]))+(' (draft)' if m.group(3) else '')+f' on "{lc(x)}"')
@rule(r'(.+?)(?:を|に)?(?:(?:強く|早急に|国に|政府に|直ちに)?(求める|要望する|要請する|要求する|反対する|関する|対する|係る|求める国への|求める国に対する|求める国・県への|求める国等への))、?(意見書|請願書?|陳情書?|決議|要望書?)(案)?(?:の|を)?(提出|採択)?(?:の?を求める)?(?:する|を求める請願書?|を求める陳情書?)?(請願書?|陳情書?)?'+W)
def _(m):
    d=DOC[m.group(3)]; v=m.group(2)
    x=part('np',m.group(1))
    if x is None: return None
    c=' opposing ' if v.startswith('反対') else ' on ' if v in('関する','対する','係る') else ' calling for '
    h='Submission of a ' if m.group(5)=='提出' else 'Adoption of a ' if m.group(5) else ''
    t=(h+d if h else uc(d))+(' (draft)' if m.group(4) else '')+c+x
    if re.search(r'を求める(請願|陳情)書?$',m.group(0)) and m.group(5): t=('Petition' if '請願' in m.group(0)[-8:] else 'Request')+' for '+lc(t)
    return t
@rule(r'(.+?)の(意見書|請願書?|陳情書?|決議|要望書?)(案)?(?:の|を)?(提出|採択)?(?:する)?'+W)
def _(m):
    x=part('np',m.group(1)); d=DOC[m.group(2)]
    return x and (('Submission of a '+d) if m.group(4)=='提出' else uc(d))+(' (draft)' if m.group(3) else '')+' on '+x
@rule(r'(.+組合|.+広域連合|.+協議会|.+機構)(?:の)?規約の?(一部)?(?:を|の)?(変更|改正)(?:する)?(?:規約)?(?:に関する|に係る|の)?(?:関係(?:地方公共団体|市町村?)の)?(協議|規約)?(?:の議決)?(?:こと)?'+W)
def _(m): return q(fac(m.group(1)),lambda x:('Consultation on ' if m.group(4)=='協議' else '')+(('partially amending' if m.group(2) else 'amending') if m.group(4)=='協議' else ('Partial amendment of' if m.group(2) else 'Amendment of'))+f' the articles of {x}')
@rule(r'(.+組合|.+広域連合)(?:の)?(?:議会)(?:の)?議員(?:の)?(補欠)?選挙(?:の執行)?'+W)
def _(m): return q(fac(m.group(1)),lambda x:('By-election' if m.group(2) else 'Election')+f' of assembly members of {x}')
@rule(r'(.+?)に対する(修正動議|修正案|修正|附帯決議|付帯決議|質疑|討論)(?:の提出)?(案)?')
def _(m): return q(tr(m.group(1)),lambda x:{'修正動議':'Motion to amend','修正案':'Proposed amendment to','修正':'Amendment to','附帯決議':'Supplementary resolution on','付帯決議':'Supplementary resolution on','質疑':'Questions on','討論':'Debate on'}[m.group(2)]+' '+lc(x))
@rule(r'(?:(\[FY\d+\])度?(?:の)?(?:決算に(?:基づく|係る))?)?(.*?)(?:の)?資金不足比率(等)?(?:の)?(報告)?'+W)
def _(m):
    o,r=org(m.group(2).removeprefix('決算に基づく').removeprefix('決算に係る')); a='' if r=='' else acct(r)
    if a is None: return None
    return ('Report on the ' if m.group(4) else '')+(lambda z:z if m.group(4) else uc(z))(f'{m.group(1)+" " if m.group(1) else ""}{o}{a+" " if a else ""}funding shortfall ratio')+(', etc.' if m.group(3) else '')
@rule(r'(.*?)(市|町|村|県)道(?:の)?(認定|廃止|変更|認定及び廃止|廃止及び認定|認定及び変更)'+W)
def _(m):
    o,r=org(m.group(1))
    if r: return None
    v={'認定':'designation','廃止':'abolition','変更':'change'}; w=[v[x] for x in re.findall('認定|廃止|変更',m.group(3))]
    return uc(' and '.join(w))+f' of {o}{dict(市="city",町="town",村="village",県="prefectural")[m.group(2)]} roads'
@rule(r'(.+?)(?:の)?(?:(\[FY\d+\])度?)?(?:の)?経営(?:の)?状況(?:の|を|に関する)?(?:説明)?(?:する)?(書類|説明書|報告書)?(?:の)?(報告|提出)?(?:する)?'+W)
def _(m):
    rep=m.group(4) or m.group(3)
    return q(fac(m.group(1)),lambda x:('Report on the b' if rep else 'B')+f'usiness status of {x}'+(f' for {m.group(2)}' if m.group(2) else ''))
@rule(r'(.+(?:計画|構想|プラン|ビジョン|大綱|方針|指針|戦略)(?:書)?)(\(案\)|案)?(?:の|を)?(?:一部(?:の|を)?)?(策定|変更|改定|改訂|決定|廃止|作成)?(?:する)?(?:こと)?'+W)
def _(m):
    if re.search('[をはが]',m.group(1)): return None
    h=re.fullmatch(r'(.*?)辺地(?:に係る|の)?(?:公共的施設の)?総合整備計画(?:書)?',m.group(1))
    if h:
        o,n=org(h.group(1));n=part('name',n) if n else ''
        x=None if n is None else f'{o}{n+" " if n else ""}remote area comprehensive development plan'
    else: x=plan(m.group(1))
    if x is None: return None
    v={'策定':'Formulation of ','作成':'Preparation of ','変更':'Change to ','改定':'Revision of ','改訂':'Revision of ','決定':'Adoption of ','廃止':'Abolition of '}.get(m.group(3),'')
    if '一部' in m.group(0) and v: v='Partial '+lc(v)
    return (v+'the ' if v else '')+x+(' (draft)' if m.group(2) else '')
PLS=sorted([('総合計画','Comprehensive Plan'),('総合計画基本構想','Comprehensive Plan Basic Concept'),('総合計画の基本構想','Comprehensive Plan Basic Concept'),('総合計画基本構想及び基本計画','Comprehensive Plan Basic Concept and Basic Plan'),('総合計画の基本構想及び基本計画','Comprehensive Plan Basic Concept and Basic Plan'),('総合計画に係る基本構想及び基本計画','Comprehensive Plan Basic Concept and Basic Plan'),('総合計画基本構想及び前期基本計画','Comprehensive Plan Basic Concept and First-Half Basic Plan'),('総合計画後期基本計画','Comprehensive Plan Second-Half Basic Plan'),('総合計画の後期基本計画','Comprehensive Plan Second-Half Basic Plan'),('総合計画前期基本計画','Comprehensive Plan First-Half Basic Plan'),('後期基本計画','Second-Half Basic Plan'),('前期基本計画','First-Half Basic Plan'),('基本構想','Basic Concept'),('基本構想及び基本計画','Basic Concept and Basic Plan'),('基本構想に基づく基本計画','Basic Plan based on the Basic Concept'),('環境基本計画','Basic Environmental Plan'),('地域福祉計画','Community Welfare Plan'),('地域福祉計画・地域福祉活動計画','Community Welfare Plan and Community Welfare Activity Plan'),('地域福祉推進計画','Community Welfare Promotion Plan'),('高齢者福祉計画','Welfare Plan for the Elderly'),('高齢者保健福祉計画','Health and Welfare Plan for the Elderly'),('子ども・子育て支援事業計画','Child and Child-Rearing Support Project Plan'),('子ども・子育て支援事業計画・母子保健計画','Child and Child-Rearing Support Project Plan and Maternal and Child Health Plan'),('人権施策総合計画','Comprehensive Plan for Human Rights Measures'),('同和施策推進計画','Plan for the Promotion of Dowa Measures'),('総合保健福祉計画','Comprehensive Health and Welfare Plan'),('観光基本計画','Basic Tourism Plan'),('観光振興基本計画','Basic Plan for Tourism Promotion'),('観光振興ビジョン','Tourism Promotion Vision'),('過疎地域持続的発展計画','Plan for the Sustainable Development of Depopulated Areas'),('過疎地域自立促進計画','Plan for the Promotion of Self-Reliance of Depopulated Areas'),('都市計画マスタープラン','City Planning Master Plan'),('都市マスタープラン','Urban Master Plan'),('立地適正化計画','Location Optimisation Plan'),('景観計画','Landscape Plan'),('教育行政計画','Education Administration Plan'),('文化振興ビジョン','Culture Promotion Vision'),('山村振興計画','Mountain Village Promotion Plan'),('子ども総合計画','Comprehensive Plan for Children'),('こども計画','Plan for Children'),('国民保護計画','Civil Protection Plan'),('公共施設等総合管理計画','Comprehensive Management Plan for Public Facilities, etc.'),('公共施設最適化計画','Public Facility Optimisation Plan'),('健康増進計画','Health Promotion Plan'),('住生活基本計画','Basic Plan for Housing and Living'),('まちづくり基本計画','Basic Community Development Plan'),('生涯学習推進大綱後期基本計画','Lifelong Learning Promotion Outline Second-Half Basic Plan'),('地域活性化計画後期推進計画','Regional Revitalisation Plan Second-Half Promotion Plan'),('子ども読書活動推進計画',"Plan for the Promotion of Children's Reading"),('人権施策基本方針','Basic Policy on Human Rights Measures'),('国土利用計画','Land Use Plan'),('新エネルギービジョン','New Energy Vision'),('水産業及び漁村の振興に関する基本計画','Basic Plan for the Promotion of Fisheries and Fishing Villages'),('男女共同参画基本計画','Basic Plan for Gender Equality'),('ユニバーサルデザインのまちづくり推進計画','Plan for the Promotion of Universal Design Community Development'),('みえ歯と口腔の健康づくり基本計画','Mie Basic Plan for Dental and Oral Health'),('三重の健康づくり基本計画','Mie Basic Plan for Health Promotion'),('三重の森林づくり基本計画','Mie Basic Plan for Forest Creation'),('花とみどりの三重づくり基本計画','Basic Plan for Creating a Mie of Flowers and Greenery'),('新市まちづくり計画','New City Community Development Plan'),('新市基本計画','New City Basic Plan'),('新町建設計画','New Town Construction Plan'),('「美し国おこし・三重」三重県基本計画','"Umashi-Kuni Okoshi Mie" Mie Prefecture Basic Plan'),('みえ県民力ビジョン・行動計画','Mie Citizens\' Power Vision Action Plan'),('町営土地改良事業計画','Town-Run Land Improvement Project Plan'),('土地改良事業の計画','Land Improvement Project Plan'),('都市計画に関する基本的な方針','Basic Policy on City Planning'),('ありのままでみえっこプラン','"Ari no Mama de Miekko" Plan'),('名古屋高速道路公社の道路の整備に関する基本計画','Basic Plan for Road Development by the Nagoya Expressway Public Corporation'),('総合計画後期計画基本構想','Comprehensive Plan Second-Half Plan Basic Concept'),('辺地に係る公共施設の総合整備計画','Comprehensive Development Plan for Public Facilities in Remote Areas')],key=lambda x:-len(x[0]))
KJ={'一':1,'二':2,'三':3,'四':4,'五':5,'六':6,'七':7,'八':8,'九':9}
def plan(s):
    if ('plan',strip(s)) in PARTS: return bind(PARTS[('plan',strip(s))],s)
    m=re.fullmatch(r'第(\[#\d+\]|[一二三四五六七八九])(次|期)(.+)',s)
    if m:
        n=m.group(1); n=KJ.get(n,n); x=plan(m.group(3))
        return x and f'{"Phase " if m.group(2)=="期" else "No. "}{n} {x}'
    o,r=org(s)
    if o:
        x=plan(r); return x and o+x
    for a,b in PLS:
        if s==a: return b
    return part('plan',s)
@rule(r'(.+協定)(?:の|を)?(?:一部(?:の|を)?)?(締結|変更|廃止|解除)(?:する)?(?:こと)?'+W)
def _(m): return q(part('np',m.group(1)),lambda x:{'締結':'Conclusion of ','変更':'Change to ','廃止':'Termination of ','解除':'Termination of '}[m.group(2)]+x)
@rule(r'(.+?)を(?:強く)?求めること')
def _(m): return q(part('np',m.group(1)),lambda x:'Calling for '+x)
@rule(r'(.+?)(?:の|を)(設置|提起|派遣|開催|申し?出|実施状況|締結|取得|購入|設立|解散|廃止|処分|貸付け?|売却|売払い?|譲渡|無償譲渡|無償貸付け?|委員の?選任|委員の委嘱|支給|交付|変更|確認|策定|新築|整備|報告|認定|指定|承認|議決|制定)(?:する)?(?:こと)?'+W)
def _(m):
    if re.search('[をは]',m.group(1)): return None
    k={'設置':'Establishment','提起':'Filing','派遣':'Dispatch','開催':'Holding','申出':'Request for','申し出':'Request for','実施状況':'Implementation status','締結':'Conclusion','取得':'Acquisition','購入':'Purchase','設立':'Establishment','解散':'Dissolution','廃止':'Abolition','処分':'Disposal','貸付':'Lease','貸付け':'Lease','売却':'Sale','売払':'Sale','売払い':'Sale','譲渡':'Transfer','無償譲渡':'Free transfer','無償貸付':'Free lease','無償貸付け':'Free lease','委員選任':'Selection of members','委員の選任':'Selection of members','委員の委嘱':'Commissioning of members','支給':'Payment','交付':'Issuance','変更':'Change','確認':'Confirmation','策定':'Formulation','新築':'New construction','整備':'Development','報告':'Report','認定':'Designation','指定':'Designation','承認':'Approval','議決':'Resolution','制定':'Enactment'}[m.group(2)]
    j={'Request for':'','Change':' to','Report':' on','Resolution':' on'}.get(k,' of')
    return q(part('np',m.group(1)),lambda x:f'{k}{j} {x}')
@rule(r'(.+)及び(.+)')
def _(m):
    if not re.search(r'(認定|変更|廃止|指定|締結|改正|制定|処分|取得|決算|予算|報告)$',m.group(1)): return None
    a,b=tr(m.group(1),top=False),tr(m.group(2),top=False); return a and b and f'{a} and {lc(b)}'
@rule(r'(.+?)の?報告'+W)
def _(m):
    x=tr(m.group(1),top=False);return q(x,lambda x:'Report on '+('the ' if not x.startswith(('[FY','[M','Approval','Report')) and False else '')+lc(x))
@rule(r'(.+?)(?:の議決|を求める|の議決を求める|に関する件|に関すること|の議会の議決|の可決)?(?:こと)?(?:に)?(?:の件|の承認|こと)')
def _(m): return tr(m.group(1),top=False) if m.group(1)!=m.group(0) else None
def whole(s):
    e=WHOLE.get(strip(s)); return bind(e,s) if e else None
_depth=0
def tr(s,top=True):
    s=TT.canon(s)
    if not s: return None
    e=whole(s)
    if e: return e
    k=strip(s)
    e=PARTS.get(('all',k))
    if e: return bind(e,s)
    for rx,f in R:
        m=rx.fullmatch(s)
        if m:
            snap=collections.Counter(MISS); x=f(m)
            if x: return x
            if MISS!=snap: return None  # 骨組みは合ったが部品の訳が無い
    if top: return q(part('np',s),uc)
    return None
def translate(tp):
    """型（番号なし）→ 英訳の型（番号つき）。訳せなければ None"""
    x=tr(index(tp))
    return uc(x) if x else None

MONTHS=['January','February','March','April','May','June','July','August','September','October','November','December']
def polish(ja,en):
    """組み立てた英訳の仕上げ（骨組みと部品のつなぎ目で出る、語の重なり・冠詞の重なり・月の書き方など）。意味は変えない"""
    mon=lambda n:MONTHS[int(n)-1]
    S=re.sub
    en=S(r'\b(School|for|River|Swimming|Community|Ground|site|account|the) \1\b',r'\1',en)
    en=S(r'\bon for\b','on',en)
    en=S(r'\bbudget budget\b','budget (budget document)',en)
    en=S(r'\bbuilding building\b','building construction',en)
    en=S(r'\bconstruction works \((.*?) construction works',r'construction works (\1 construction works',en)
    en=S(r'(?:the )?Management of (appropriate|proper) \(management\) of',r'\1 Management of',en).replace('appropriate Management','Appropriate Management').replace('proper Management','Proper Management')
    en=S(r'\bof the Management of (.+?) (Fund|Special Account)\b(?=$| \()',r'of the \2 for the Management of \1',en)
    en=S(r'Establishment of (?:the )?Proper Management of vacant houses, etc\. Council','Establishment of the Council on the Proper Management of Vacant Houses, etc.',en)
    if re.search('県(立|営)',ja):
        en=S(r'\b(Mie|Aichi|Gifu) Prefecture [Mm]unicipal\b',r'\1 Prefectural',en)
    en=S(r'(^|\()1 items\b',r'\g<1>1 item',en)
    en=S(r'\bby 1 years\b','by 1 year',en)
    en=S(r'Management of (.+?) and (appropriate|proper) \(management\) of',lambda m:f'{m.group(2).capitalize()} Management of {m.group(1)} and',en)
    en=en.replace('Fixed Asset Valuation','Fixed Asset Evaluation')
    # 月日
    en=S(r'\b(\d{1,2})/(\d{1,2}) \(month/day\)(?:,? (\d{4}))?',lambda m:f'{int(m.group(2))} {mon(m.group(1))}'+(f' {m.group(3)}' if m.group(3) else '') if 1<=int(m.group(1))<=12 else m.group(0),en)
    en=S(r'\b(\d{4}) \(month (\d{1,2})\)',lambda m:f'{mon(m.group(2))} {m.group(1)}',en)
    en=S(r'\bmonth (\d{1,2})(?: of|,) (\d{4})\b',lambda m:f'{mon(m.group(1))} {m.group(2)}',en)
    en=S(r'\bmonth (\d{1,2})\b',lambda m:mon(m.group(1)) if 1<=int(m.group(1))<=12 else m.group(0),en)
    # 会社の決算の「第15期」
    if re.search('決算報告|経営状況|事業報告',ja): en=S(r'\(phase (\d+)\)',r'(business term \1)',en)
    en=S(r'\b([Cc])ontract for works for (.+? works\b)',r'\1ontract for \2',en)
    en=S(r'\bcalling for Stronger Crackdown on and Legislation against Group Stalking, Technology Crime and Theft Rings development','calling for a stronger crackdown on, and legislation against, group stalking, technology crime and theft rings',en)
    en=S(r'\bcalling for Investigation of, Preventive Measures against and Legislation on Group Stalking and Technology Crime development','calling for investigation of, preventive measures against, and legislation on, group stalking and technology crime',en)
    en=en.replace('An increase in for the Takahama','An increase for the Takahama').replace('(mifune','(Mifune')
    return en
