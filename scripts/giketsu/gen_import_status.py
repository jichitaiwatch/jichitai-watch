"""取込状況の文書を data/giketsu から生成する（手で数字を書かない）。
使い方: python3 -I gen_import_status.py <日付 YYYY-MM-DD> > docs/giketsu-import-status-YYYYMMDD.md"""
import json,sys,os
day=sys.argv[1];S=json.load(open('data/giketsu/sources.json'));L=S if isinstance(S,list) else S.get('councils',S)
L=L if isinstance(L,list) else list(L.values())
rows=[];nc=ns=ni=nv=nr=0
for c in L:
    f=f"data/giketsu/21/{c['area_code']}.json";s=i=0;vot=''
    if os.path.exists(f):
        d=json.load(open(f));s=len(d['sessions']);i=sum(len(x['items']) for x in d['sessions'])
        v=sum(1 for x in d['sessions'] if x.get('members'));vot='あり' if v==s else ('一部' if v else 'なし')
        nc+=1;ns+=s;ni+=i;nv+=(v>0);nr+=(v==0)
    rows.append(f"| {c['council']} | {s or ''} | {i or ''} | {vot} | {c['status']} | {(c.get('coverage') or '').replace('|','／')} |")
print(f"""# 議案と議決結果・議員別賛否 取込状況（{day}時点）

位置づけ: **事実の記録（取込の到達点）。** `scripts/giketsu/gen_import_status.py` がデータから生成する。データは `data/giketsu/21/<area_code>.json`（schema giketsu-v0-draft）、各議会の範囲・未取込の理由は `data/giketsu/sources.json` の `coverage` が正本。調査の背景は `docs/giketsu-sanpi-survey-20261118.md`。

## 1. 到達点

- 取込済みは **{nc}議会・{ns}会期・{ni:,}議案**（議員別の賛否あり／一部の議会 {nv}、議案×議決結果のみの議会 {nr}）。
- 議案ごとの議決結果の一覧が公開資料に無い議会（神戸町・安八町・揖斐川町・七宗町・東白川村）は未取込。**会議録の本文から議案ごとの結果を抜き出す作業は行わない**（2026-11-28 運営者裁定・恒久）。公開は、その旨を明記したうえで取込済み議会から行う。
- 議員名は、機械チェック（同じ議会内の整合）と運営者確認（`docs/giketsu-name-check-20261128.md`）を終えた。外部の公表名簿との照合は行っていない。
- 欠損は推定で埋めない（D-25）。読めなかった理由を coverage に記録している。

## 2. 議会別

| 議会 | 会期 | 議案 | 議員別賛否 | 状態 | 範囲・未取込の理由（coverage） |
|---|---|---|---|---|---|""")
print('\n'.join(rows))
print(f"\n合計: {nc}議会・{ns}会期・{ni}議案。\n\n## 3. 打ち切り・未取込の判断\n\n運営者方針「取得の工数（時間・トークン）が増えたら辞める」に従い、coverage に理由を記録した（富加町 No.180以前、垂井町 No.203〜210、岐南町 37〜49号、八百津町 177号以前、坂祝町 184号以前、東白川村＝サイト停止中ほか）。\n\n## 4. 残作業\n\n- UI（次版カード 3-5「議案と議決結果」）の実装（設計は `docs/giketsu-ui-design-draft-20261127.md`）。\n- 件名の英訳（定型は規則、残りは個別）。\n")
