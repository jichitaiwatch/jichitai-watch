"""件名の崩れの疑いを機械的に洗い出す（取り込みの点検用）。
崩れの型：①先頭欠け（ひらがな・「和N年度」等で始まる）②末尾切れ（「につい」「に対」「及び」等で終わる）
③二つの件名の連結（途中に「について」があり後ろに別の件名が続く）④番号の混入 ⑤空。
使い方: python3 -I title_suspect.py [area_code ...]  → 自治体ごとの件数と例"""
import json,glob,re,sys,os,collections
H=os.path.dirname(os.path.abspath(__file__))
HEAD=re.compile(r'^(いて|める|を|る|て|に|の|が|し(?!ろ)|つい|及び|関する|和[0-9０-９元]+年|穂市|[0-9０-９]+年度)')
TAIL=re.compile(r'(につい|に対|及び|並びに|[にのをとへ]|予|文|、)$')
MID=re.compile(r'^(?!.*専決処分).+について(?![（(]|の|、|[」』])(.{6,}(について|選挙|条例|予算[（(]第.+[)）]))$')
NUM=re.compile(r'(議案?|承認|認定|同意|発議|諮問|報告)第?[0-9０-９]+号')
def suspect(t):
    t=(t or '').replace(' ','').replace('　','')
    if not t: return None   # 件名がそもそも資料に無い（D-25の欠損として表示）。崩れではない
    if HEAD.match(t): return '先頭欠け'
    if TAIL.search(t): return '末尾切れ'
    if NUM.search(t) and not re.search(r'修正|附帯|付帯|に対する',t): return '番号混入'
    if MID.search(t): return '連結'
    return None
def main(codes):
    c=collections.defaultdict(list)
    for p in sorted(glob.glob(os.path.join(H,'..','..','data','giketsu','21','*.json'))):
        code=os.path.basename(p)[:-5]
        if codes and code not in codes: continue
        d=json.load(open(p,encoding='utf-8'))
        for s in d['sessions']:
            for it in s['items']:
                k=suspect(it.get('title'))
                if k: c[(code,d['council'])].append((k,s['label'],it.get('no'),it.get('title')))
    for k,v in sorted(c.items(),key=lambda x:-len(x[1])):
        print(k,len(v),dict(collections.Counter(x[0] for x in v)))
        for x in v[:(99 if codes else 3)]: print('   ',x)
if __name__=='__main__': main(sys.argv[1:])
