"""本巣市「議会だより」の議案の表：件名に概要の文と付託委員会の記号がつながっていたのを分ける（2026-11-28）。
表は1つの議案が「件名の行」「概要の行（〜するもの）」の2行で、右に付託委員会の1字（総・文・予）がある。
以前の取り込みはこれらを1つの件名につないでいた（順序が入れ替わったものもある）。
規則：①末尾の付託委員会の1字（総・文・予）を除く ②概要の文（「もの」「もの。」「ご覧ください）」で終わる部分）を件名から除き note に移す
  ③残りが件名の終わり方（について・予算 等）で終わる場合だけ差し替える。終わらないものは差し替えず報告。
使い方: python3 -I motosu_titles.py [--write]"""
import json,os,re,sys
P=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','data','giketsu','21','212181.json')
END=re.compile(r'(について|予算|[)）]|決議|意見書|請願|請願書|動議|選挙|条例)$')
SUM=re.compile(r'([^。]*?(?:もの|もの。|ご覧ください）|記載（[^）]*）))')
def split(t):
    t0=t
    t=re.sub(r'(?<=[について算）)])[総文予](可決|否決|認定|同意|承認)?$','',t)            # ① 付託委員会の1字（と結果の語）
    summ=None
    # ② 件名＋概要
    m=re.match(r'^(.+?について)(.+(?:もの|もの。|ご覧ください）))$',t)
    if m and END.search(m.group(1)): return m.group(1),m.group(2)
    # ② 概要＋件名（順序が入れ替わったもの）
    m=re.match(r'^(.+?(?:もの|もの。))(.+(?:について|予算|条例))$',t)
    if m and len(m.group(1))>=15 and re.search(r'、|ため|より|伴い',m.group(1)):
        pre=re.match(r'^(議案第[0-9０-９]+号)',m.group(1))   # 附帯決議の対象の議案番号は件名の頭
        return ((pre.group(1) if pre else '')+m.group(2)),m.group(1)[len(pre.group(1)) if pre else 0:]
    # ③ 2行の件名の行の順が入れ替わったもの（2行目＋1行目）：先頭の断片を末尾へ回すと件名の終わり方になる
    pre=re.match(r'^(議案第[0-9０-９]+号)',t);head=pre.group(1) if pre else '';body=t[len(head):]
    if (not END.search(body) or re.match(r'^(の|を|に|て)',body)) and not re.match(r'^(市長|提出|市)',body):
        for want in (r'(について|附帯決議)$',r'予算$'):
            for k in range(1,min(25,len(body)-4)):
                r=body[k:]+body[:k]
                if re.search(want,r): return head+r,None
    if t!=t0 and END.search(t): return t,None
    return None,None
d=json.load(open(P,encoding='utf-8'));n=0;left=[]
for s in d['sessions']:
    for it in s['items']:
        t=it.get('title') or ''
        if END.search(t) and not re.match(r'^(の|を|に|て)',t) and not re.search(r'((?<!こど)もの|ください）)',t) and len(t)<200: continue
        new,summ=split(t)
        if new and new!=t:
            print(s['label'],it['no'],'\n  旧',t,'\n  新',new,'\n  概要',summ);it['title']=new;n+=1
            if summ: it['note']=((it.get('note')+'／') if it.get('note') else '')+'概要（原文）：'+summ
        elif not END.search(t): left.append((s['label'],it['no'],t))
print('直した',n,'残り',len(left))
for x in left: print('  ',x)
if '--write' in sys.argv: json.dump(d,open(P,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
