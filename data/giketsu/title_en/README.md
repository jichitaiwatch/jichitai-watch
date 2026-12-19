# 議案の件名の英訳（data/giketsu/title_en）

議案ページ（英語版）に出す件名の英訳。議会の公式訳ではない（画面に明記）。

## ファイル
- `manual.tsv` — 件名テンプレート（日本語）<TAB>英訳。**正本**。全テンプレートに訳がある。
- `templates_en.tsv`・`vocab.tsv` — 初期の規則訳（`scripts/giketsu/title_en.py`）。manual.tsv に無いときだけ使う予備。
- `parts_en.tsv` — 部品の訳（種類<TAB>日本語<TAB>英訳）。条例の名前・要望の中身・施設や工事の名前など。2026-12-16 の東海版（愛知・三重）で追加。
- `manual_tokai.tsv` — 部品に分けられない件名の訳（件名テンプレート<TAB>英訳）。
- `titles_en.json` — 件名原文 → 英訳の対応表。`scripts/giketsu/gen_title_en_map.py` が生成する（手で直さない）。画面はこれを引く。

## 作り直し（新しい会期を取り込んだとき）
`python -X utf8 scripts/giketsu/gen_title_en_map.py` を実行し、最後の行の「未訳」が 0 になることを確かめる。引く順番は、手訳・規則訳の表 → 型のそろえ（`title_template.canon`）で同じになる手訳 → 骨組みの規則（`scripts/giketsu/title_en_rules.py`）と部品の訳。未訳の部品は `parts_en.tsv` に足す。件名に混ざるファイルの大きさ・制御文字は、先に `scripts/giketsu/clean_titles.py` で取り除く。

## テンプレートと差し込み記号（scripts/giketsu/title_template.py）
件名中の値を記号に置き換えて訳を共有する。表示時に値へ戻す。
- `[FY]` 年度（令和N年度・資料で字が欠けた「和N年度」「令和N度」も）→ `FY2024`
- `[Y]` 年 → `2024`／`[M]` 市町村名 → `Gifu City`／`[#]` 数字／`[AMT]` 金額（◯億◯万◯千◯円）→ `¥1.23 billion`（`lib/format-en.ts` と同じ書き方）
- 語順を入れ替えるときは番号付き（`[#2]`）。`[#2:mon]` は月の英語名。記号の数・番号が日本語と合わない訳は `title_en_merge.py` が取り込まない。
- 元号が資料で完全に欠けた「6年度」は年度を推定せず `for fiscal year 6 (Japanese era)` と書く（D-25）。
- `!UNREADABLE` は、資料の件名が崩れて（質疑応答の文などが混ざって）読めないもの。英語版は「英訳できません」と出し、日本語の原文を併記する。

## 訳の決まり（i18n/glossary.json の spine に従う）
- 背骨は OECD の英語・英国式の綴り。日本の法令上の名前は政府・自治体国際化協会の英語。英国政府の英語は通じるかの確認にだけ使う。
- 文頭だけ大文字。条例の名前は固有名として各語を大文字（`[M] National Health Insurance Tax Ordinance`）。
- 主な語：議会＝assembly、議員＝assembly member、議長＝chairperson、決算＝final accounts、専決処分＝discretionary action、条例＝ordinance、規則＝rules、意見書＝written opinion、請願＝petition、陳情＝request、決議＝resolution、指定管理者＝designated manager、副市町村長＝deputy mayor、監査委員＝audit commissioner、人権擁護委員＝Human Rights Volunteer、一部事務組合＝partial administrative association、広域連合＝wide-area union。
- 件名中の人名は推測でローマ字にせず漢字のまま（画面では日本語の印を付ける）。
- 2026-11-28 運営者指示により、規則で訳せない件名も含め全件を訳した（英訳の欠損を残さない）。
- 広域連合＝wide-area local public body、収支決算＝income and expenditure final accounts（2026-12-17 用語辞書に合わせた）。決めた訳と食い違えば `scripts/check-glossary-terms.mjs` がビルドの前に止める。
