// scripts/check-glossary-terms.mjs — 英訳が、すでに決めた訳語（i18n/glossary.json）と食い違っていないかをビルドの前に確かめる。
//
// 理由（2026-12-17 運営者指摘）：決定済みの語に別の訳を後から足し、同じ画面に2通りの訳が混ざっていた（32件）。
// 調べるもの：用語辞書・データの文の英訳（i18n/data-text-en.json）・議案の件名の英訳（data/giketsu/title_en/titles_en.json）。
// 1. 使わないと決めた訳（RULES）が出てきたら止める。
// 2. 同じ日本語に2通りの訳があれば止める（使う場所で訳を分けると決めたものだけ ALLOW に理由つきで載せる）。
// 新しい言葉を足すときは、先に辞書で同じ意味の語を探し、あればその訳を使う。
// 使い方（リポジトリのルートで）：node scripts/check-glossary-terms.mjs
import { readFileSync } from "node:fs";

const read = (p) => JSON.parse(readFileSync(p, "utf-8"));

// ja：この日本語を含むときだけ調べる（null＝いつでも）。ng：使わない訳。ok：決めた訳。titles：議案の件名にも当てはめる
const RULES = [
  { ja: /(?<![審協])議会|議員/, skip: /審議会|協議会|諮問会議|参議院/, ng: /\bcouncil(?!ion| of Local Authorities for International Relations)/i, ok: "Assembly / Assembly member（英国式の council は使わない）", titles: true },
  { ja: /第[1-3１-３]次産業/, ng: /(primary|secondary|tertiary) industr/i, ok: "Primary / Secondary / Tertiary sector", titles: false },
  { ja: /単独世帯|単身世帯/, ng: /single-person/i, ok: "one-person household", titles: false },
  { ja: /広域連合/, ng: /wide-area union/i, ok: "wide-area local public body", titles: true },
  { ja: /決算/, skip: /精算/, ng: /\bsettle(d|ment)\b/i, ok: "final accounts", titles: true },
  { ja: /介護/, ng: /\bterms? (\d|\{)|base amount|older people/i, ok: "9th period / standard monthly / long-term care", titles: false },
  { ja: /首長/, ng: /mayor or governor/i, ok: "Head of local government", titles: false },
  { ja: /健全/, ng: /fiscal soundness/i, ok: "financial soundness", titles: false },
  { ja: /資金不足比率/, ng: /shortage/i, ok: "financial shortfall ratio", titles: false },
  { ja: /地方財政状況調査/, ng: /local public finance survey/i, ok: "Survey on Local Public Finance", titles: false },
  { ja: /森林環境譲与税/, ng: /Forest Environment Transfer Tax/, ok: "forest environment transfer tax（文の途中は小文字）", titles: false },
  { ja: /高齢化率/, ng: /ageing rate/i, ok: "share of population aged 65 and over", titles: false },
  { ja: /住民基本台帳/, ng: /Resident Register\b/i, ok: "Basic Resident Registration", titles: false },
  { ja: null, ng: /\b(MIC|MHLW)\b/, ok: "省の名前は略さない", titles: false },
];

// 同じ日本語でも使う場所で訳を分けるもの（日本語 → 理由）
const ALLOW = {
  "世帯数": "表の列では Households、カードの名前では Number of households",
  "議員": "選ぶ欄の見出しは Member、用語は Assembly member",
  "あり": "制度があるかは Available、条件の有無は Yes",
  "{n}件": "数だけの欄と、件数を文で示す欄",
  "人": "単位の書き方（英語では付けない欄がある）",
  "円": "単位の書き方", "世帯": "単位の書き方", "万円": "単位の書き方",
  "議会費": "歳出の表の行の名前は Assembly、カードの名前は Assembly expenditure",
  "一人あたり課税対象所得": "カードの名前は per taxpayer まで書き、中の項目名は補足の行で書く",
  "当選{n}回": "数だけの欄と、項目名も書く欄", "(単純平均)": "印だけの欄がある",
  "保育所等の数": "カードの中は Number of facilities、グラフの題は正式な名前",
};

const entries = [];
(function walk(o) {
  if (Array.isArray(o)) o.forEach(walk);
  else if (o && typeof o === "object") {
    if (typeof o.id === "string" && typeof o.ja === "string" && typeof o.en === "string") entries.push(o);
    Object.values(o).forEach(walk);
  }
})(read("i18n/glossary.json"));
if (entries.length < 500) throw new Error(`[check-terms] 用語辞書の行が少なすぎる（${entries.length}）`);

const bad = [];
const test = (where, ja, en, onlyTitles) => {
  for (const r of RULES) {
    if (onlyTitles && !r.titles) continue;
    if (r.ja && !r.ja.test(ja)) continue;
    if (r.skip && r.skip.test(ja)) continue;
    const m = en.match(r.ng);
    if (m) bad.push(`${where}「${ja.slice(0, 50)}」の訳に ${m[0]} → 決めた訳：${r.ok}`);
  }
};
for (const e of entries) test(`辞書 ${e.id}`, e.ja, e.en, false);
let dataCount = 0;
(function walk(o) {
  if (Array.isArray(o)) o.forEach(walk);
  else if (o && typeof o === "object") for (const [k, v] of Object.entries(o)) {
    if (typeof v === "string") { test("データの文", k, v, false); dataCount++; } else walk(v);
  }
})(read("i18n/data-text-en.json"));
const titles = Object.entries(read("data/giketsu/title_en/titles_en.json"));
for (const [ja, en] of titles) if (typeof en === "string") test("件名", ja, en, true);

const norm = (s) => s.normalize("NFKC").replace(/\s+/g, "").replace(/[。:]$/, "");
const byJa = new Map();
for (const e of entries) {
  const j = norm(e.ja);
  if (/[\p{L}\p{N}]/u.test(j)) byJa.set(j, [...(byJa.get(j) ?? []), e]);
}
for (const [j, es] of byJa) {
  if (ALLOW[j]) continue;
  const ens = new Set(es.map((e) => e.en.trim().toLowerCase().replace(/ies$/, "y").replace(/s$/, ""))); // 単数・複数の違いは問わない
  if (ens.size > 1) bad.push(`同じ日本語「${j.slice(0, 40)}」に違う訳：${es.map((e) => `${e.id}=${e.en}`).join(" ／ ")}`);
}

const waiting = entries.filter((e) => e.decided_by === "確認待ち");
if (waiting.length) console.log(`[check-terms] 注意：運営者の確認待ちの文言 ${waiting.length} 件：${waiting.map((e) => e.id).join("・")}`);
if (bad.length) {
  console.error(`[check-terms] 失敗：決めた訳と食い違う英訳が ${bad.length} 件`);
  for (const b of bad.slice(0, 60)) console.error("  -", b);
  process.exit(1);
}
console.log(`[check-terms] 問題なし（辞書 ${entries.length}・データの文 ${dataCount}・件名 ${titles.length}）`);
