"""大野町「会議の結果（令和N年）」ページ（h2=年・h3=会期・li=議案：番号／件名／議決日／議決の結果）→ 会期JSON。
使い方: python3 -I ohno_build.py <出力json> <html:url>...  （htmlと公開URLを:で連結。URLにも:を含むので最初の:で分割）"""
import sys,re,json,html,hashlib
Z=str.maketrans('０１２３４５６７８９','0123456789')
def tx(s): return re.sub(r'[\s　]+',' ',html.unescape(re.sub(r'<[^>]+>',' ',s))).strip()
ss=[]
for a in sys.argv[2:]:
    f,url=a.split('::',1);b=open(f,'rb').read();t=b.decode('utf-8')
    era,yr=None,None;cur=None
    for m in re.finditer(r'<h2[^>]*>(.*?)</h2>|<h3[^>]*>(.*?)</h3>|<li>(.*?)</li>',t,re.S):
        if m.group(1) is not None or m.group(2) is not None:
            h=tx(m.group(1) or m.group(2)).translate(Z)
            my=re.match(r'(令和|平成)(元|\d+)年',h)
            if my: era,yr=my.group(1),(1 if my.group(2)=='元' else int(my.group(2)))
            ms=re.search(r'第(\d+)回(定例会|臨時会)',h)
            if ms:
                cur={'label':f'{era}{yr if yr!=1 or era=="平成" else "元"}年第{ms.group(1)}回{ms.group(2)}','year':(2018 if era=='令和' else 1988)+yr,'source':{'file':f.split('/')[-1],'format':'html-list','sha256':hashlib.sha256(b).hexdigest(),'kind':'町公表「会議の結果」','fetched_at':'2026-11-28','url':url},'members':[],'items':[]};ss.append(cur)
        elif m.group(3) and cur is not None:
            p=[tx(x) for x in re.split(r'<br\s*/?>',m.group(3))]
            if len(p)<4 or not p[1].startswith('件名'): continue
            cur['items'].append({'no':p[0].translate(Z).replace(' ',''),'title':p[1][2:].strip(),'date':f'{era}{yr}年'+re.sub(r'^議決日\s*','',p[2]).translate(Z).replace(' ',''),'result_orig':re.sub(r'^議決の結果\s*','',p[3]),'check':None})
ss=[s for s in ss if s['items']]
json.dump(ss,open(sys.argv[1],'w'),ensure_ascii=False,indent=1)
for s in ss: print(s['label'],len(s['items']))
