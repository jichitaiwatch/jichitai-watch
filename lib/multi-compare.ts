// lib/multi-compare.ts — 「まちを並べて見る」（app/compare・components/MultiCompare.tsx）の項目と値（サーバー側・ビルド時）。
// 2026-12-19 運営者了承（L-20 の4 の直し）：各ページの4つの区分（まちのすがた・行政のすがた・議会のすがた・くらし）に分け、
// カードと同じ順に並べる。値は各カードと同じ関数（CARD_REGISTRY の resolve）から取り、書き方もカードにそろえる＝ページとこのページで数字が食い違わない。
// 県ごとに1つのファイル（app/compare/data/[file]/route.ts が /compare/data/{県コード}.json に書き出す）。ページは選んだまちの県のファイルだけを読む。
// 中立性（D-4/D-6）：評価の言葉・順位の数字・良し悪しの色を出さない。色は項目ごとの色（各カードの色）で、まちを色分けしない。
// 欠損（D-25）：値の無いまちは null（画面は「データ未整備」）。推定で埋めない。
import { CARD_REGISTRY, ENTRANCE_TABS, fiscalIndicators, type CardData, type IaTab } from "@/lib/card-registry";
import type { MunicipalityConfig } from "@/lib/municipalities";
import { multiMunis } from "@/lib/compare";
import { pickSourceUrl, type FinanceOverviewRow, type FiscalHealthRow } from "@/lib/metrics";
import { formatManOku } from "@/lib/format-yen";
import { manYenAmount, yenAmount, yenAmountMan } from "@/lib/format-units";
import { formatManUnit } from "@/lib/format-count";
import { toFixedHalfUp } from "@/lib/format-decimal";
import { EXP_COLORS } from "@/components/ui/Parts";
import { ageListLabel, bothLabel } from "@/components/ChildMedicalSubsidyTable";
import type { FactItem } from "@/components/FactGridCard";
import { t, tf } from "@/lib/i18n";

/** 棒の1マス：[長さと並べ替えに使う数（無ければ null＝最後に並ぶ）, 画面の文字, 小さく添える文字] */
export type MultiBarCell = [number | null, string, string?];
/** 表の1行（列ごとの文字。値の無い列は ""） */
export type MultiTableCells = string[];

export interface MultiItemMeta {
  id: string;
  section: IaTab;
  /** 続く項目をまとめる見出し（分野別支出・財政の健全性） */
  group?: string;
  label: string;
  sub?: string;
  kind: "bar" | "table";
  /** 棒の色（各カードの色。決まっていない項目はこの団体の色＝緑） */
  ink?: string;
  /** 表の列の見出し（kind="table"）。tables は1つの項目を複数の表に分けるとき（子ども医療費助成） */
  tables?: { caption?: string; cols: string[] }[];
}

export interface MultiSection {
  id: IaTab;
  label: string;
}

/** 県ごとのファイルの中身 */
export interface MultiFile {
  v: 1;
  /** [団体コード, 画面の名前, ページの住所の名前（スラッグ）] */
  munis: [string, string, string][];
  /** 県の地域区分（data/pref_areas.json） */
  areas: { name: string; codes: string[] }[] | null;
  /** 項目 id → 時点（その県で出てくる時点。違うものが混ざれば並べる）・出典の一覧・まちごとの値と出典の番号（munis と同じ順。まちごとに出典が違う項目＝議会の公式サイトなど） */
  items: Record<string, { period: string; src: { label: string; url?: string }[]; vals: (MultiBarCell | MultiTableCells[] | null)[]; srcOf: number[][] }>;
}

type AnyData = CardData<unknown>;
interface Spec extends MultiItemMeta {
  card: string;
  /** 値（無ければ null） */
  value: (data: AnyData, m: MunicipalityConfig) => MultiBarCell | MultiTableCells[] | null;
  /** 時点（無ければカードの periodLabel） */
  period?: (data: AnyData) => string | undefined;
  /** 出典（無ければカードの出典。1枚のカードに2つの統計があるとき、その項目の統計だけにする） */
  links?: (data: AnyData) => { label: string; url?: string }[];
}

const people = (n: number) => tf("p-people", { n: formatManUnit(n) });
const pct1 = (v: number) => `${toFixedHalfUp(v, 1)}%`;
const money = (thousandYen: number) => formatManOku(thousandYen);
const yen = (v: number) => tf("p-yen", { amount: yenAmount(v) });
const num = (v: unknown): number | null => (typeof v === "number" && Number.isFinite(v) ? v : null);

/** 表の項目（医療・保育所等・学校・園）：カードの値（FactItem）を列ごとの文字に。時点が列の中で違えば値の後ろに添える */
function factCols(ids: string[]) {
  return (data: AnyData): MultiTableCells[] => {
    const items = (data.row as { items: FactItem[] }).items;
    return [ids.map((id) => {
      const x = items.find((i) => i.labelId === id);
      return x ? `${formatManUnit(x.value)}${t(x.unitId)}` : "";
    })];
  };
}
/** 表の項目の時点：列ごとの時点を集め、1つならその時点、違えば「列：時点」を並べる */
function factPeriod(ids: string[]) {
  return (data: AnyData): string | undefined => {
    const items = (data.row as { items: FactItem[] }).items;
    const whens = new Set(ids.flatMap((id) => items.filter((i) => i.labelId === id).map((i) => i.when)));
    if (whens.size === 1) return tf("fc-asof", { when: [...whens][0] });
    return ids.flatMap((id) => {
      const x = items.find((i) => i.labelId === id);
      return x ? [`${t(id)}${t("ui-label-sep")}${tf("fc-asof", { when: x.when })}`] : [];
    }).join(t("ui-list-sep"));
  };
}

const FH_INK = "var(--green)";
function fiscalSpec(i: number): Spec {
  const sample = fiscalIndicators({ ratio_source_tokens: {} } as unknown as FiscalHealthRow)[i];
  return {
    id: `fh${i}`,
    card: "m2-fiscal-health",
    section: "gyosei",
    group: t("card-fiscal-soundness"),
    label: sample.formalLabel,
    sub: sample.plainLabel,
    kind: "bar",
    ink: FH_INK,
    value: (data) => {
      const x = fiscalIndicators(data.row as FiscalHealthRow)[i];
      // カードと同じ：原表記 "-" は「赤字なし／負担なし」（事実）、値の無いものは「確認できず」（D-25）
      if (x.token === "-") return [null, t(x.kind === "deficit" ? "fh-none-deficit" : "fh-none-burden"), `${t("col-early-standard")} ${x.earlyThreshold.toLocaleString("ja-JP")}%`];
      if (x.value === null) return [null, t("val-not-confirmed")];
      const v = x.value;
      const status = x.regenThreshold !== null && v >= x.regenThreshold ? t("fh-status-regen") : v >= x.earlyThreshold ? t("fh-status-early") : "";
      return [v, `${v.toLocaleString("ja-JP")}%`, [`${t("col-early-standard")} ${x.earlyThreshold.toLocaleString("ja-JP")}%`, status].filter(Boolean).join(t("ui-list-sep"))];
    },
  };
}

const EXP_KEYS: [string, string, string][] = [
  ["民生費", "exp-public-welfare", "民生費_円/人"],
  ["教育費", "exp-education", "教育費_円/人"],
  ["土木費", "exp-civil-eng", "土木費_円/人"],
  ["普通建設事業費", "exp-ordinary-construction", "普通建設事業費_円/人"],
];

const KODOMO_AGE = (v: unknown) => (typeof v === "string" ? ageListLabel(v) : "");
const KODOMO_YN = (a: unknown, b: unknown) => (a === "有" || a === "無") && (b === "有" || b === "無") ? bothLabel(a, b) : "";

/** 並べる項目（区分ごとに、各ページのカードと同じ順。lib/tab-sections.ts） */
function specs(): Spec[] {
  return [
    // ── まちのすがた ──
    { id: "pop", card: "m1-population", section: "machi", label: t("card-population"), kind: "bar", ink: "var(--green)",
      value: (d) => { const v = num((d.row as { r8_2026?: { 人口_計?: number } }).r8_2026?.人口_計); return v === null ? null : [v, people(v)]; } },
    { id: "hh", card: "m1-household", section: "machi", label: t("card-households"), kind: "bar", ink: "var(--blue)",
      value: (d) => { const v = num((d.row as { r8_2026?: { 世帯数?: number } }).r8_2026?.世帯数); return v === null ? null : [v, tf("p-households", { n: formatManUnit(v) })]; } },
    { id: "aging", card: "m1-single-household-aging", section: "machi", label: t("sha-ageing-label"), kind: "bar", ink: "var(--ring-aging)",
      period: (d) => (d.row as { agingPeriod: string }).agingPeriod,
      links: (d) => (d.meta.links ?? []).filter((l) => l.label === t("src-juki")),
      value: (d) => { const v = num((d.row as { aging: { 高齢化率?: number } }).aging.高齢化率); return v === null ? null : [v, pct1(v)]; } },
    { id: "single", card: "m1-single-household-aging", section: "machi", label: t("pop-one-person-share"), kind: "bar", ink: "var(--ring-single)",
      period: (d) => (d.row as { singlePeriod: string }).singlePeriod,
      links: (d) => (d.meta.links ?? []).filter((l) => l.label === t("src-census")),
      value: (d) => { const v = num((d.row as { single: { 単身世帯割合?: number } }).single.単身世帯割合); return v === null ? null : [v, pct1(v)]; } },
    { id: "daynight", card: "m1-daynight-ratio", section: "machi", label: t("card-day-night-ratio"), kind: "bar", ink: "var(--green)",
      value: (d) => { const v = num((d.row as { 昼夜間人口比率?: number }).昼夜間人口比率); return v === null ? null : [v, toFixedHalfUp(v, 1)]; } },
    { id: "income", card: "m1-taxable-income", section: "machi", label: t("card-taxable-income"), kind: "bar", ink: "var(--green)",
      value: (d) => { const v = num((d.row as { 一人あたり課税対象所得_万円?: number }).一人あたり課税対象所得_万円); return v === null ? null : [v, tf("p-man-yen", { amount: manYenAmount(toFixedHalfUp(v, 1)) })]; } },
    // ── 行政のすがた ──
    { id: "revenue", card: "m2-finance-overview", section: "gyosei", label: t("revenue"), kind: "bar", ink: "var(--green)",
      value: (d) => { const v = num((d.row as FinanceOverviewRow).revenue?.total); return v === null ? null : [v, money(v)]; } },
    { id: "expenditure", card: "m2-finance-expenditure", section: "gyosei", label: t("expenditure"), kind: "bar", ink: "var(--green)",
      value: (d) => { const v = num((d.row as FinanceOverviewRow).expenditure?.total); return v === null ? null : [v, money(v)]; } },
    ...EXP_KEYS.map(([name, labelId, key]): Spec => ({
      id: `exp-${name}`, card: "m3-expenditure", section: "gyosei", group: t("card-expenditure-per-resident"), label: t(labelId), kind: "bar", ink: EXP_COLORS[name],
      value: (d) => { const v = num((d.row as Record<string, unknown>)[key]); return v === null ? null : [v, yen(v)]; },
    })),
    ...[0, 1, 2, 3].map(fiscalSpec),
    // ── 議会のすがた ──
    { id: "seats", card: "gikai-teisu", section: "gikai", label: t("card-assembly-seats"), kind: "bar", ink: "var(--green)",
      value: (d) => { const v = num((d.row as { 議員定数?: number }).議員定数); return v === null ? null : [v, tf("p-people", { n: v.toLocaleString("ja-JP") })]; } },
    { id: "gikaihi", card: "gikai-hi", section: "gikai", label: t("card-assembly-expenditure"), kind: "bar", ink: EXP_COLORS["議会費"],
      value: (d) => { const v = num((d.row as { 議会費_千円?: number }).議会費_千円); return v === null ? null : [v, money(v)]; } },
    // ── くらし ──
    { id: "kodomo", card: "m1-kodomo-iryohi", section: "kurashi", label: t("card-child-medical"), kind: "table",
      tables: [
        { caption: t("cm-age"), cols: [t("cm-outpatient"), t("cm-inpatient")] },
        { cols: [t("cm-income-limit"), t("cm-copay")] },
      ],
      value: (d) => {
        const r = d.row as Record<string, unknown>;
        return [[KODOMO_AGE(r.対象年齢_通院), KODOMO_AGE(r.対象年齢_入院)], [KODOMO_YN(r.所得制限_通院, r.所得制限_入院), KODOMO_YN(r.一部自己負担_通院, r.一部自己負担_入院)]];
      } },
    { id: "kaigo", card: "m2-kaigo-premium", section: "kurashi", label: t("card-care-premium"), kind: "bar", ink: "var(--green)",
      value: (d) => { const v = num((d.row as { 第9期月額基準保険料_円?: number }).第9期月額基準保険料_円); return v === null ? null : [v, yen(v)]; } },
    ...([
      ["school", "l18-school", "card-school", ["tl-kinder", "tl-kinder-children", "tl-elem", "tl-elem-pupils", "tl-junior", "tl-junior-pupils"]],
      ["medical", "l18-medical", "card-medical", ["tl-hospitals", "tl-clinics", "tl-dental", "tt-doctors"]],
      ["nursery", "l18-nursery", "card-nursery", ["fc-nursery-count", "fc-nursery-cap"]],
    ] as [string, string, string, string[]][]).map(([id, card, labelId, ids]): Spec => ({
      id, card, section: "kurashi", label: t(labelId), kind: "table", tables: [{ cols: ids.map((x) => t(x)) }], value: factCols(ids), period: factPeriod(ids),
    })),
    { id: "furusato-in", card: "m4-5-furusato", section: "kurashi", group: t("card-furusato"), label: t("fu-intake"), kind: "bar", ink: "var(--green)",
      value: (d) => {
        const r = d.row as { 受入_金額_円?: number; 一人あたり受入額_円?: number };
        const v = num(r.受入_金額_円);
        const per = num(r.一人あたり受入額_円);
        return v === null ? null : [v, v === 0 ? yen(0) : money(Math.floor(v / 1000)), per === null ? undefined : `${t("fu-per-resident")}${tf("p-yen", { amount: yenAmountMan(per) })}`];
      } },
    { id: "furusato-ded", card: "m4-5-furusato", section: "kurashi", group: t("card-furusato"), label: t("fu-deduction"), kind: "bar", ink: "var(--green)",
      value: (d) => {
        const r = d.row as { 控除_市町村民税_控除額_円?: number; 一人あたり控除額_円?: number };
        const v = num(r.控除_市町村民税_控除額_円);
        const per = num(r.一人あたり控除額_円);
        return v === null ? null : [v, v === 0 ? yen(0) : money(Math.floor(v / 1000)), per === null ? undefined : `${t("fu-per-resident")}${tf("p-yen", { amount: yenAmountMan(per) })}`];
      } },
    { id: "forest", card: "l8-forest-tax", section: "kurashi", label: t("card-forest-tax"), sub: t("ft-received"), kind: "bar", ink: "var(--green)",
      value: (d) => { const v = num((d.row as { jouyo_yen?: number }).jouyo_yen); return v === null ? null : [v, v === 0 ? yen(0) : money(Math.floor(v / 1000))]; } },
  ];
}

/** 画面に渡す項目の一覧（値を作る関数を除いたもの）と区分 */
export function multiItems(): { sections: MultiSection[]; items: MultiItemMeta[] } {
  const items = specs().map((s) => {
    const meta: MultiItemMeta = { id: s.id, section: s.section, label: s.label, kind: s.kind };
    if (s.group) meta.group = s.group;
    if (s.sub) meta.sub = s.sub;
    if (s.ink) meta.ink = s.ink;
    if (s.tables) meta.tables = s.tables;
    return meta;
  });
  const sections = ENTRANCE_TABS.filter((x) => items.some((i) => i.section === x.tab)).map((x) => ({ id: x.tab, label: x.label }));
  return { sections, items };
}

/** 県ごとのファイル（/compare/data/{県コード}.json）の中身 */
export function buildMultiFile(prefCode: string, areas: { name: string; codes: string[] }[] | null): MultiFile {
  const munis = multiMunis(prefCode);
  const items: MultiFile["items"] = {};
  const defs = new Map(CARD_REGISTRY.map((d) => [d.id, d]));
  for (const s of specs()) {
    const def = defs.get(s.card);
    const periods: string[] = [];
    const src = new Map<string, number>();
    const srcList: { label: string; url?: string }[] = [];
    const srcOf: number[][] = [];
    const vals = munis.map((m) => {
      const data = def ? (def.resolve(m) as AnyData | null) : null;
      if (!data) {
        srcOf.push([]);
        return null;
      }
      const p = s.period ? s.period(data) : (def?.periodOf ? def.periodOf(data) : data.meta.periodLabel);
      if (p && !periods.includes(p)) periods.push(p);
      const links = s.links
        ? s.links(data)
        : data.meta.links?.length
          ? data.meta.links
          : [{ label: def?.sourceLabel ?? "", url: data.meta.sourceUrl ?? pickSourceUrl(data.meta.sources?.[data.meta.sources.length - 1]) }];
      srcOf.push(
        links.map((l) => {
          const k = `${l.label}|${l.url ?? ""}`;
          if (!src.has(k)) {
            src.set(k, srcList.length);
            srcList.push(l.url ? { label: l.label, url: l.url } : { label: l.label });
          }
          return src.get(k)!;
        }),
      );
      return s.value(data, m);
    });
    items[s.id] = { period: periods.join(t("ui-list-sep")), src: srcList, vals, srcOf };
  }
  return {
    v: 1,
    munis: munis.map((m) => [m.areaCode, m.label, m.slug]),
    areas,
    items,
  };
}
