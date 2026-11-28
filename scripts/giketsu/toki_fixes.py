"""土岐市：表のセルで読めない会期の件名を、PDFの文字の並び（extract_text_lines で確認）どおりに直す（2026-11-28）。
専決処分の議案は「議第N号 専決処分の報告及び承認について」の下の行に「専第M号 件名」があり、
以前の取り込みは下の行の件名を1つ下の議案に付けていた（専第の件名が1つずつずれる）。
注記（※）の文が件名に残っているものは、注記を toki_footnotes.py で note に移したうえで、件名から除く。
使い方: python3 -I toki_fixes.py [--write]"""
import json,os,sys
P=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','data','giketsu','21','212121.json')
S='専決処分の報告及び承認について'
FIX={
 ('令和8年第2回臨時会','議第27号'):S+'専第2号土岐市税条例の一部を改正する条例について',
 ('令和8年第2回臨時会','議第28号'):S+'専第3号土岐市都市計画税条例の一部を改正する条例について',
 ('令和8年第2回臨時会','議第29号'):S+'専第4号土岐市地方活力向上地域における固定資産税の課税免除及び不均一課税に関する条例の一部を改正する条例について',
 ('令和8年第2回臨時会','議第30号'):S+'専第5号令和７年度土岐市一般会計補正予算（第９号）',
 ('令和8年第2回臨時会','議第31号'):S+'専第6号令和７年度土岐市駐車場事業特別会計補正予算（第１号）',
 ('令和8年第2回臨時会','議第32号'):S+'専第7号令和７年度土岐市介護保険特別会計補正予算（第２号）',
 ('平成28年第2回臨時会','議第48号'):S+'専第4号土岐市介護保険法に基づく指定地域密着型介護老人福祉施設の指定に関する入所定員に係る基準、指定地域密着型サービス事業者の指定の要件並びに指定地域密着型サービスの事業の人員、設備及び運営に係る基準に関する条例の一部を改正する条例について',
 ('平成28年第2回臨時会','議第49号'):S+'専第5号土岐市介護保険法に基づく指定地域密着型介護予防サービス事業者の指定の要件並びに指定地域密着型介護予防サービスの事業の人員、設備及び運営並びに指定地域密着型介護予防サービスに係る介護予防のための効果的な支援の方法に係る基準に関する条例の一部を改正する条例について',
 ('平成28年第2回臨時会','議第50号'):'土岐市監査委員の選任同意について（加藤淳一さんの選任同意）',
 ('平成27年第3回定例会','議題39号'):'東濃西部広域行政事務組合の共同処理する事務の変更、同組合事務所の位置の変更及びこれらに伴う東濃西部広域行政事務組合規約の変更について',
}
# 請願の行の隣で、議決結果の語の1行目（原案可決・原案同意）が請願の結果に取られ、2行目（全会一致）だけが残っていた議案（PDFの行で確認）
RES={('令和2年第3回定例会','議第55号'):'原案可決（全会一致）',
     ('平成29年第3回定例会','議第43号'):'原案同意（全会一致）'}
TITLE_ADD={('平成29年第3回定例会','議第43号'):'（長江宮夫さんの任命同意）'}   # 件名の2行目（top 453）
# 平成31年第1回定例会の請願：同じページの注記「※山田議員は採決が行われた本会議4日目を欠席したため、採決に加わっていない」（他の議案と同じ扱い＝欠席）
ABSENT={('平成31年第1回定例会','31請願第１号'):('8','原文の注記：※山田議員は採決が行われた本会議4日目を欠席したため、採決に加わっていない。')}
d=json.load(open(P,encoding='utf-8'));n=0
for s in d['sessions']:
    for it in s['items']:
        k=(s['label'],it.get('no'))
        if k in RES and it.get('result_orig')!=RES[k]:
            it['result_orig']=RES[k];n+=1;print(k,'結果',RES[k])
            if it.get('check')=='result-vs-votes': it['check']=None
        if k in TITLE_ADD and not it['title'].endswith(TITLE_ADD[k]): it['title']+=TITLE_ADD[k];n+=1;print(k,'件名',it['title'])
        if k in ABSENT:
            seat,note=ABSENT[k];v=it['votes'].get(seat)
            if v and v['std'] is None:
                v['std']='欠席';it['counts']['欠席']=it['counts'].get('欠席',0)+1;it['check']=None
                if note not in (it.get('note') or ''): it['note']=((it['note']+'／') if it.get('note') else '')+note
                n+=1;print(k,'欠席',seat)
for s in d['sessions']:
    for it in s['items']:
        f=FIX.get((s['label'],it.get('no')))
        if f and it['title']!=f: print(s['label'],it['no'],'\n  旧',it['title'],'\n  新',f);it['title']=f;n+=1
        t=it.get('title') or ''
        if '※' in t and '原文の注記：' in (it.get('note') or ''):
            it['title']=t[:t.index('※')];n+=1;print(s['label'],it['no'],'注記を件名から除く')
print('fixed',n)
if '--write' in sys.argv: json.dump(d,open(P,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
