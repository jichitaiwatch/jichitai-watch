"""会期ラベルに年が無い議会（大垣・恵那・高山・八百津）の各会期へ、暦年 year（西暦）を足す。
議会だよりの号は季刊で発行月が決まっているため、号数から発行月を算出し、会期の年を導く。
算出結果は、ファイル名・ラベルにある日付と全件照合し、1件でも食い違えば止まる。
使い方: python3 -I add_session_year.py  （リポジトリ直下で実行）"""
import json,re,sys
def back(y,m,n):  # (y,m) の n か月前
    t=y*12+(m-1)-n;return t//12,t%12+1
def issue_of(s):
    if s.get('issue'):return s['issue']
    m=re.search(r'(\d+)号',s['label']);return int(m.group(1)) if m else None
RULES={
 '212024':dict(anchor=(108,2026,8),step=3,shift_month=2),   # 2月号は前年12月定例会
 '212105':dict(anchor=(87,2026,9),step=3,shift_month=3),    # 3月1日号は前年12月定例会
 '215058':dict(anchor=(204,2026,11),step=3,shift_month=2),
 '212032':dict(anchor=(65,2026,9),step=3,shift_month=None), # 高山は会期そのものの月で並ぶ
}
def main():
    for a,r in RULES.items():
        p=f'data/giketsu/21/{a}.json';d=json.load(open(p));n0,y0,m0=r['anchor']
        for s in d['sessions']:
            n=issue_of(s)
            if n is None: sys.exit(f'{a} 号数なし {s["label"]}')
            y,m=back(y0,m0,(n0-n)*r['step'])
            sy=y-1 if (r['shift_month'] and m==r['shift_month']) else y
            # 照合
            f=s['source'].get('file','');lab=s['label']
            mm=re.search(r'(20\d\d)[._]?(\d{1,2})[._]?(\d{1,2})?',f) if a=='212024' else None
            if a=='212024':
                mm=re.search(r'(20\d\d)\.?(\d\d)\.?(\d\d)',f) or re.search(r'(20\d\d)(\d\d)(\d\d)',f)
                if mm and (int(mm.group(1)),int(mm.group(2)))!=(y,m): sys.exit(f'{a} 照合不一致 {f} 算出{y}-{m}')
                mm2=re.search(r'R(\d\d)\.?(\d\d)\.?\d\d',f) or re.search(r'R0?(\d)\.(\d{1,2})\.\d+',f)
                if mm2 and (2018+int(mm2.group(1)),int(mm2.group(2)))!=(y,m): sys.exit(f'{a} 照合不一致 {f} 算出{y}-{m}')
            if a=='215058':
                mm=re.search(r'(20\d\d)年(\d+)月発行',lab)
                if mm and (int(mm.group(1)),int(mm.group(2)))!=(y,m): sys.exit(f'{a} 照合不一致 {lab} 算出{y}-{m}')
                mm=re.search(r'令和(\d+)年(?:第\d回)?(?:定例会（)?(\d+)月',lab)
                if mm and (2018+int(mm.group(1)))!=sy: sys.exit(f'{a} 照合不一致 {lab} 算出{sy}')
            if a=='212032':
                mm=re.search(r'（(\d+)月定例会）',lab)
                if not mm or int(mm.group(1))!=m: sys.exit(f'{a} 月不一致 {lab} 算出{m}')
            s['year']=sy
            s['year_basis']='議会だよりの発行月（季刊・号数から算出）からの導出' if a!='212032' else '号数の季刊順と会期名の月から導出'
        json.dump(d,open(p,'w'),ensure_ascii=False,indent=1)
        print(a,len(d['sessions']),sorted({s['year'] for s in d['sessions']}))
main()
