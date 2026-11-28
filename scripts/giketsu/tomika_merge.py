"""tomika_old.py の BUILD 出力から、指定会期を data/giketsu/21/215023.json に統合する。
使い方: python3 -I tomika_merge.py <build.json> <215023.json> <取り込む会期ラベル,...>"""
import json,re,sys,collections
R=json.load(open(sys.argv[1]));p=sys.argv[2];want=sys.argv[3].split(',')
d=json.load(open(p));have={s['label'] for s in d['sessions']}
g=collections.OrderedDict()
for r in R:
    for i in r['items']:
        if i['_label'] in want: g.setdefault(i['_label'],{'r':r,'items':[]})['items'].append(i)
def key(l):
    m=re.match(r'令和(\d+)年第(\d+)回',l);return (int(m.group(1)),int(m.group(2))) if m else (8,0)
new=[]
for l,e in g.items():
    if l in have: continue
    r=e['r'];vac={str(m['seat']-1) for m in r['members'] if m['name']=='欠員'}
    mem=[m for m in r['members'] if m['name']!='欠員'];items=[]
    for i in e['items']:
        i=dict(i);i.pop('_label');i['votes']={k:v for k,v in i['votes'].items() if k not in vac};items.append(i)
    new.append({'label':l,'source':{'file':r['file'],'format':'text-pdf-table','sha256':r['sha256'],'kind':'議会だより「議案の審議結果・議員別賛否」','fetched_at':'2026-11-26','page':r['page']},'roster_verified':False,'members':mem,'items':items})
d['sessions']=sorted(d['sessions']+new,key=lambda s:key(s['label']))
json.dump(d,open(p,'w'),ensure_ascii=False,indent=1);print(len(new),'added',len(d['sessions']))
