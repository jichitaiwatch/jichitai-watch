// scripts/compare/gen-compare.mjs — 他の市町村との比較（2026-12-14 運営者裁定④）に使う値を、県ごとに1つの JSON に書き出す。
//
// 出力：public/compare/{県コード2桁}.json と、県と県の比較用の public/compare/pref.json（生成物。.gitignore で除外し、ビルドのたびに作り直す）。
// ページは比較の相手の県を選んだときだけ、その県のファイルを読む（全国の値を1ページに入れない・D-26 のファイル数は県の数まで）。
// 対象の県：岐阜（21）＋ lib/trial.ts の PUBLISHED_TRIAL_PREF_CODES ＋ 環境変数 JICHITAI_TRIAL_PREFS（ビルドに含める県だけ。D-24）。
// 中身（v3・2026-12-15 に介護保険料・子ども医療費・高齢化率・単身世帯割合を追加）：1団体1行＝
//   [団体コード, 名前, 英語名, 分野別支出の住民一人あたり4費目（data/m3_expenditure*.json）…,
//    介護保険料 第9期の月額基準額（data/m2_kaigo_premium*.json。保険者単位＝広域連合は所属の団体に同じ値。対応は自治体マスタの kaigo_insurer_name）,
//    子ども医療費助成 [対象年齢 通院・入院, 所得制限 通院・入院, 一部自己負担 通院・入院]（data/m1_kodomo_iryohi*.json）]
//    高齢化率（data/m1_1c_aging_rate*.json）, 単身世帯割合（data/m1_1b_single_household*.json）
//   値の無い項目は null（D-25：推定で埋めない）。県の地域区分（data/pref_areas.json）と、各データの時点も入れる。
// next.config.ts から dev・build の開始時に呼ぶ（Node だけで動く。公開用リポジトリのビルドでも同じ）。
import { existsSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from "node:fs";
import { removePath } from "../remove-path.mjs"; // rmSync はこの PC で日本語の場所を消さない（remove-path.mjs）
import { join } from "node:path";

const ROOT = process.cwd();
const OUT = join(ROOT, "public", "compare");
const read = (p) => JSON.parse(readFileSync(join(ROOT, p), "utf8").replace(/^\uFEFF/, ""));

function prefCodes() {
  const trialTs = readFileSync(join(ROOT, "lib", "trial.ts"), "utf8");
  const m = trialTs.match(/PUBLISHED_TRIAL_PREF_CODES:\s*string\[\]\s*=\s*\[([^\]]*)\]/);
  const published = m ? [...m[1].matchAll(/"(\d{2})"/g)].map((x) => x[1]) : [];
  const env = (process.env.JICHITAI_TRIAL_PREFS ?? "").split(",").map((s) => s.trim()).filter((s) => /^\d{2}$/.test(s));
  return [...new Set(["21", ...published, ...env])].sort();
}

const KEYS = ["民生費_円/人", "教育費_円/人", "土木費_円/人", "普通建設事業費_円/人"];

export function generateCompare() {
  removePath(OUT);
  mkdirSync(OUT, { recursive: true });
  const names = read("i18n/place-names-en.json").municipalities;
  const areas = read("data/pref_areas.json").prefectures;
  const written = [];
  for (const code of prefCodes()) {
    const file = code === "21" ? "data/m3_expenditure.json" : `data/m3_expenditure_${code}.json`;
    if (!existsSync(join(ROOT, file))) continue; // 値の無い県は書き出さない（D-25：推定で埋めない）
    const ds = read(file);
    const rows = ds.data.filter((r) => String(r.area_code).startsWith(code));
    const munis = rows.map((r) => [
      r.area_code,
      r.市区町村名,
      names[r.area_code]?.en ?? r.市区町村名,
      ...KEYS.map((k) => (typeof r[k] === "number" ? r[k] : null)),
    ]);
    const sfx = code === "21" ? "" : `_${code}`;
    const opt = (f) => (existsSync(join(ROOT, f)) ? read(f) : null);
    const master = opt(`data/municipality_master${sfx}.json`);
    const kaigo = opt(`data/m2_kaigo_premium${sfx}.json`);
    const kodomo = opt(`data/m1_kodomo_iryohi${sfx}.json`);
    const insurerOf = new Map((master?.data ?? []).map((r) => [r.area_code, r]));
    const kaigoOf = (ac) => {
      const mr = insurerOf.get(ac);
      if (!mr || !mr.kaigo_insurer_name || !kaigo) return null;
      const kr = kaigo.data.find((r) => r.都道府県 === mr.pref_name && r.市区町村名 === mr.kaigo_insurer_name);
      return kr && typeof kr["第9期月額基準保険料_円"] === "number" ? kr["第9期月額基準保険料_円"] : null;
    };
    const kodomoOf = (ac) => {
      const r = kodomo?.data.find((x) => x.area_code === ac);
      return r ? ["対象年齢_通院", "対象年齢_入院", "所得制限_通院", "所得制限_入院", "一部自己負担_通院", "一部自己負担_入院"].map((k) => r[k] ?? null) : null;
    };
    // 高齢化率・単身世帯割合（2026-12-15：「年齢と世帯構成」のカードでも比べる）
    const aging = opt(`data/m1_1c_aging_rate${sfx}.json`);
    const single = opt(`data/m1_1b_single_household${sfx}.json`);
    const numOf = (set, k, ac) => {
      const v = set?.data.find((x) => x.area_code === ac)?.[k];
      return typeof v === "number" ? v : null;
    };
    for (const m of munis) m.push(kaigoOf(m[0]), kodomoOf(m[0]), numOf(aging, "高齢化率", m[0]), numOf(single, "単身世帯割合", m[0]));
    const pa = areas[code]?.areas ?? null;
    writeFileSync(
      join(OUT, `${code}.json`),
      JSON.stringify({
        v: 3,
        year: ds.year ?? null,
        kaigoPeriod: kaigo?.period ?? null,
        kodomoPeriod: kodomo?.period ?? null,
        keys: KEYS,
        munis,
        areas: pa ? pa.map((a) => ({ ja: a.name.ja, en: a.name.en, codes: a.area_codes })) : null,
      }),
    );
    written.push(code);
  }
  // 県と県の比較（2026-12-15 UI改修(3)）：都道府県の住民一人あたり4費目（総務省 都道府県決算状況調。data/pref_expenditure_percapita.json）。
  // 47都道府県すべてを1つのファイル（public/compare/pref.json）に。行の形は市町村と同じ（介護保険料・子ども医療費の列は null）
  const pe = existsSync(join(ROOT, "data/pref_expenditure_percapita.json")) ? read("data/pref_expenditure_percapita.json") : null;
  if (pe) {
    const pn = read("i18n/place-names-en.json").prefectures;
    const pAging = read("data/pref_1c_aging_rate.json");
    const pSingle = read("data/pref_1b_single_household.json");
    const pNum = (set, k, name) => {
      const v = set.data.find((x) => x.都道府県 === name || x.都道府県名 === name || x.pref_name === name)?.[k];
      return typeof v === "number" ? v : null;
    };
    writeFileSync(
      join(OUT, "pref.json"),
      JSON.stringify({
        v: 3,
        year: pe.year ?? null,
        kaigoPeriod: null,
        kodomoPeriod: null,
        keys: KEYS,
        munis: pe.data.map((r) => [r.pref_code, r.pref_name, pn[r.pref_code]?.en ?? r.pref_name, ...KEYS.map((k) => (typeof r[k] === "number" ? r[k] : null)), null, null, pNum(pAging, "高齢化率", r.pref_name), pNum(pSingle, "単身世帯割合", r.pref_name)]),
        areas: null,
      }),
    );
    written.push("pref");
  }
  return written;
}

// 単独で実行したとき（node scripts/compare/gen-compare.mjs）
if (process.argv[1] && process.argv[1].replace(/\\/g, "/").endsWith("scripts/compare/gen-compare.mjs")) {
  console.log(`[gen-compare] ${generateCompare().join(",")} → public/compare/`);
  console.log(readdirSync(OUT).length, "files");
}
