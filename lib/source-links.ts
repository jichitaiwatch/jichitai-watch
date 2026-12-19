// lib/source-links.ts
//
// カードの下端に出す「出典」のリンク（2026-12-16 運営者指示「出典のリンクはちゃんとつけて欲しい。特に都道府県や市区町村のリンク」）。
// - 出典が2つあるカードは、2つとも名前とリンクを出す。
// - リンク先は、ファイル（PDF・Excel）そのものより、それを載せているページを優先する。ページが分からないときはファイルにする。
import { tf, t } from "@/lib/i18n";
import { ymd } from "@/lib/ymd";
import type { AsOf, DataMeta, GikaiAssemblyRow, GikaiCouncilRow, GikaiTeiinRow } from "@/lib/metrics";

export interface SourceLink {
  label: string;
  url?: string;
}

const isUrl = (u: unknown): u is string => typeof u === "string" && /^https?:\/\//i.test(u);
const isFile = (u: string) => /\.(pdf|xlsx?|docx?|csv|zip)($|[?#])/i.test(u);
/** 候補のうち、はじめのページ（ファイルでないもの）。無ければ、はじめのファイル */
export function pickPage(...urls: unknown[]): string | undefined {
  const ok = urls.filter(isUrl);
  return ok.find((u) => !isFile(u)) ?? ok[0];
}

/** meta に出典のリンクを付ける（データが無ければ null のまま） */
export function withLinks<R>(hit: { row: R; meta: DataMeta } | null, links: (row: R, meta: DataMeta) => SourceLink[]): { row: R; meta: DataMeta } | null {
  return hit && { row: hit.row, meta: { ...hit.meta, links: links(hit.row, hit.meta) } };
}

type CouncilPart = Pick<GikaiCouncilRow, "正副議長" | "会派" | "議事録公開">;
const council = (name: string, ...urls: unknown[]): SourceLink => ({ label: tf("p-src-council", { name }), url: pickPage(...urls) });

/** 議長・副議長：その議会の公式ページ */
export const chairLinks = (name: string) => (r: CouncilPart): SourceLink[] => [council(name, r.正副議長.出典, r.正副議長.議長就任日_出典, r.正副議長.副議長就任日_出典, r.会派.時点?.出典)];
/** 会派：その議会の公式ページ */
export const kaihaLinks = (name: string) => (r: CouncilPart): SourceLink[] => [council(name, r.会派.時点?.出典, r.会派.出典, r.正副議長.出典)];
/** 会議録：その議会の会議録のページ */
export const minutesLinks = (name: string) => (r: CouncilPart): SourceLink[] => {
  const u = r.議事録公開?.url;
  const own = pickPage(...(Array.isArray(u) ? u : [u]), r.議事録公開?.出典);
  return own ? [{ label: tf("p-src-minutes", { name }), url: own }] : chairLinks(name)(r);
};
/** 議員定数：総務省の資料。現員を議会の名簿から取った団体は、その議会の公式ページも */
export const seatsLinks = (name: string, soumu: string) => (r: GikaiTeiinRow | GikaiAssemblyRow, meta: DataMeta): SourceLink[] => [
  { label: soumu, url: meta.sourceUrl },
  ...(r.現員_時点 ? [council(name, r.現員_時点.出典)] : []),
];

/** 「2026年9月24日現在」。資料に日付の記載が無いものは「2026年12月16日に確認」 */
export function asOfText(a: AsOf | null | undefined): string | undefined {
  if (!a) return undefined;
  return a.種別 === "時点" ? tf("fc-asof", { when: ymd(a.日付) }) : tf("p-checked-on", { d: ymd(a.日付) });
}
/** 現員がいつの人数か。名簿の日付が無い団体は、総務省の資料の時点（令和7年4月1日現在） */
export const seatsAsOf = (a: AsOf | null | undefined): string => asOfText(a) ?? tf("fc-asof", { when: ymd("2025-04-01") });

/** 森林環境譲与税：その団体の公式ページと、総務省の譲与額 */
export const forestLinks = (name: string) => (_r: unknown, meta: DataMeta): SourceLink[] => [
  { label: tf("p-src-gov", { name }), url: meta.sourceUrl },
  { label: t("src-mic-forest"), url: "https://www.soumu.go.jp/main_sosiki/jichi_zeisei/czaisei/04000067.html" },
];
/** 財政の健全性：決算状況調と、健全化判断比率の概要 */
export const soundnessLinks = (accounts: string) => (_r: unknown, meta: DataMeta): SourceLink[] => [
  { label: accounts, url: meta.sourceUrl },
  { label: t("src-mic-soundness-short"), url: "https://www.soumu.go.jp/iken/zaisei/kenzenka/kenzen_shikin.html" },
];
/** 保育所等：施設数（総務省統計局）と、定員（こども家庭庁） */
export const nurseryLinks = (_r: unknown, meta: DataMeta): SourceLink[] => [
  { label: t("src-ssds-estat"), url: meta.sourceUrl },
  { label: t("src-cfa-nursery"), url: "https://www.cfa.go.jp/policies/hoiku/torimatome" },
];
