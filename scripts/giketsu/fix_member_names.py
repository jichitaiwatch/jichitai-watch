"""議員名の機械補正（外部の名簿は使わない。同じ議会の他の会期に載る正しい形との照合のみ）。
規則（いずれも「同じ議会に正しい形が別に存在する」場合だけ適用。推定で新しい名前は作らない）:
 1) 制御文字・全角半角の空白・末尾の「-」「–」を除く。
 2) 前後に1〜2字の余計な文字（ク・ブ・一・例・賛・議・査・続・継 など）が付いた名前が、その除去形（同じ議会内の別の名前）と一致するなら除去形に直す。
 3) 他の名前の前方部分だけの名前（例「岡田まさあ」→「岡田まさあき」）で、候補が1つだけなら長い方に直す。
会期の members[].name と、votes のキーが名前の場合のキーを同時に置換する。
使い方: python3 -I fix_member_names.py [--write]  （既定は件数の表示のみ）"""
import json,glob,re,sys,collections
W='--write' in sys.argv
N=lambda s:re.sub(r'[\s　]','',s or '')
def base(n): return re.sub(r'[\x00-\x1f]','',n).rstrip('-–−')
tot=collections.Counter();log=[]
for f in sorted(glob.glob('data/giketsu/21/*.json')):
    d=json.load(open(f));c=d['area_code']
    names=collections.Counter(N(m.get('name')) for s in d['sessions'] for m in s.get('members') or [] if N(m.get('name')))
    clean={n for n in names if n==base(n) and '(cid' not in n}
    mp={}
    for n in names:
        b=base(n)
        if not b: continue
        if b!=n and b in clean: mp[n]=b;continue
        if b!=n and b not in clean: mp[n]=b;continue
        for k in (1,2):
            for cand in (n[k:],n[:-k]):
                if len(cand)>=2 and cand in clean and cand!=n and names[n]<names[cand]: mp[n]=cand
        if n not in mp:
            longer=[x for x in clean if x!=n and x.startswith(n) and len(x)-len(n)<=2 and len(n)>=3]
            if len(longer)==1 and names[n]<names[longer[0]]: mp[n]=longer[0]
    if not mp: continue
    for k,v in mp.items(): log.append((c,k,v));tot[c]+=1
    if W:
        for s in d['sessions']:
            for m in s.get('members') or []:
                n=N(m.get('name'))
                if n in mp: m['name']=mp[n]
            for it in s['items']:
                v=it.get('votes')
                if v and any(k in mp for k in v):
                    it['votes']={mp.get(k,k):x for k,x in v.items()}
        json.dump(d,open(f,'w'),ensure_ascii=False,indent=1)
for l in log: print(*l)
print('置換した名前の種類',len(log),'議会',len(tot))
