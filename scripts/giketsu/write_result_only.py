"""結果のみの会期JSON（result_table.py 等の出力）を data/giketsu/21/<area_code>.json にまとめ、sources.json の status・coverage を更新する。
使い方: python3 -I write_result_only.py <area_code> <会議体名> <会期json> <legend_note> <coverage追記文>
（リポジトリ直下で実行。sources.json は該当議会の status と coverage の1行だけを文字列置換で書き換える）"""
import sys,json,re
a,council,src,legend,cov=sys.argv[1:6]
ss=json.load(open(src))
def key(s):
    m=re.search(r'第(\d+)回',s['label']);return (s['year'],int(m.group(1)) if m else 0)
ss.sort(key=key,reverse=True)
d={'area_code':a,'council':council,'schema':'giketsu-v0-draft','granularity':'議案×議決結果のみ（議員別の賛否なし）','roster_verified':None,'legend_note':legend,'sessions':ss}
json.dump(d,open(f'data/giketsu/21/{a}.json','w'),ensure_ascii=False,indent=1)
ni=sum(len(s['items']) for s in ss)
p='data/giketsu/sources.json';t=open(p).read()
i=t.index(f'"area_code": "{a}"')
j=t.index('"status":',i);k=t.index('\n',j)
t=t[:j]+'"status": "extracted-partial",'+t[k:]
j=t.index('"coverage":',i);k=t.index('\n',j)
t=t[:j]+'"coverage": '+json.dumps(cov.replace('{n}',str(len(ss))).replace('{i}',str(ni)),ensure_ascii=False)+t[k:]
open(p,'w').write(t);json.loads(t)
print(a,len(ss),ni,ss[0]['label'],'〜',ss[-1]['label'])
