// lib/card-registry.tsx
//
// カードレジストリ（新IA4入口のデータ駆動化・frontend-architecture.md §3.1 / ui-vi-handoff.md §0.8・§4.2）
// 位置づけ: 「どのカードを・どの入口に・どの順で・どのメタで出すか」の単一定義。
//   - pref 非依存のカード型カタログ。gifu-pref 等の固定リテラルを持たない（20260808_decisions.md D-17）。
//   - 静的解決のみ。実行時 fetch なし（同 D-10 / output:'export'）。
//   - order は入口内の並び順であり優劣ではない。色・強調・複合スコアは型に持たせない（同 D-4/D-6/D-12）。
//   - getter の戻り row を各可視化コンポーネントの props 形へ変換する責務は、本レジストリの
//     renderVisualization が担う（従来 MunicipalityDashboard.tsx が直書きしていた変換をここへ集約）。

import { prefLabel } from "@/lib/place-names";
import { nameLabelNode, personName } from "@/components/PersonName";
import { kaihaLabel } from "@/lib/party-labels";
import { dataTextString } from "@/lib/data-text";
import { similarGroupLabel } from "@/lib/similar-group";
import { manYenAmount, yenAmountMan } from "@/lib/format-units";
import { msgsFor, t, tf } from "@/lib/i18n";
import { EXPENDITURE_CHART_MSG_IDS, FINANCE_SCALE_CHART_MSG_IDS, KENZENKA_CHART_MSG_IDS } from "@/lib/i18n-ids";
import type { ReactNode } from "react";
import { GiketsuCard, type GiketsuCardRow } from "@/components/GiketsuCard";
import { giketsuLatest, giketsuNotice } from "@/lib/giketsu";
import type { MunicipalityConfig } from "@/lib/municipalities";
import type {
  DataMeta,
  ChiefRow,
  FiscalHealthRow,
  FinanceOverviewRow,
  KodomoIryohiRow,
  KaigoPremiumRow,
  ExpenditureRow,
  PopulationTimeseriesRow,
  SingleHouseholdRow,
  AgingRateRow,
  IndustryRow,
  DaynightRow,
  TaxableIncomeRow,
  FurusatoRow,
  GikaiCouncilRow,
  GikaiTeiinRow,
  GikaihiRow,
  KaihaEntry,
  KenzenkaFyValue,
  KenzenkaRatioValue,
} from "@/lib/metrics";
import {
  getKodomoIryohi,
  getKodomoIryohiDistribution,
  getKaigoPremium,
  getKaigoAverages,
  getKaigoPremiumSourceLabel,
  getExpenditure,
  getExpenditureAverages,
  getChief,
  getFinanceOverview,
  getKenzenkaSingleYear,
  getKenzenkaStatutoryCommon,
  getPopulationTimeseries,
  getSingleHousehold,
  getAgingRate,
  getIndustry,
  getDaynight,
  getTaxableIncome,
  getFurusato,
  getGikaiAssembly,
  getGikaihi,
  pickSourceUrl,
  getExpenditureTimeseries,
  getFinanceScaleTimeseries,
  getKenzenkaTimeseries,
  EXPENDITURE_FY_KEYS,
} from "@/lib/metrics";
import { ChildMedicalDetails, ChildMedicalSubsidyTable } from "@/components/ChildMedicalSubsidyTable";
import { formatManUnit } from "@/lib/format-count";
import { KaigoDetails, KaigoPremiumSummary, type KaigoAverages } from "@/components/KaigoPremiumSummary";
import { ExpenditureBarChart, type ExpenditureBarChartDatum } from "@/components/ExpenditureBarChart";
import { ExpenditureTrendsChart, type ExpenditureTrendPoint } from "@/components/ExpenditureTrendsChart";
import { FinanceScaleTrendsChart, type FinanceScalePoint } from "@/components/FinanceScaleTrendsChart";
import { KenzenkaTrendsChart, type KenzenkaTrendSeries } from "@/components/KenzenkaTrendsChart";
import { CountCard, CountSeriesTable } from "@/components/PopulationCard";
import type { ComparisonNoteProps } from "@/components/ComparisonNote";
import { AgeHouseholdCard } from "@/components/AgeHouseholdCard";
import { LifeCompareCard } from "@/components/LifeCompareCard";
import { IndustryCompositionSummary } from "@/components/IndustryCompositionSummary";
import { TopIndustriesList } from "@/components/TopIndustriesList";
import { DaynightRatioStat } from "@/components/DaynightRatioStat";
import { TaxableIncomeCard } from "@/components/TaxableIncomeCard";
import { FurusatoCard, FurusatoDetails, type FurusatoBlock } from "@/components/FurusatoCard";
import { ForestTaxCard, ForestTaxDetails } from "@/components/ForestTaxCard";
import { getForestTax, type ForestTaxRow } from "@/lib/forest-tax";
import {
  getDaynightTrial,
  getChiefTrial,
  getExpenditureTrial,
  getFinanceOverviewTrial,
  getGikaihiTrial,
  getKenzenkaSingleYearTrial,
  getExpenditureTimeseriesTrial,
  getFinanceScaleTimeseriesTrial,
  getKenzenkaTimeseriesTrial,
  getFurusatoTrial,
  getKaigoPremiumTrial,
  getKaigoAveragesTrial,
  getGikaiTeiinTrial,
  getGikaiCouncilTrial,
  getKodomoIryohiTrial,
  getAgingRateTrial,
  getIndustryTrial,
  getPopulationTimeseriesTrial,
  getSingleHouseholdTrial,
  getTaxableIncomeTrial,
} from "@/lib/trial-datasets";
import type { MarkId } from "@/components/ui/Parts";
import { ChiefCard } from "@/components/ChiefCard";
import { FiscalHealthCard, FiscalHealthDetails, type FiscalHealthIndicator } from "@/components/FiscalHealthCard";
import { FinanceCard, FinanceDetails } from "@/components/FinanceOverviewCard";
import { ChairAsOf, GikaiChoFukuchoCard } from "@/components/GikaiChoFukuchoCard";
import { ymd } from "@/lib/ymd";
import { asOfText, chairLinks, forestLinks, kaihaLinks, minutesLinks, nurseryLinks, seatsAsOf, seatsLinks, soundnessLinks, withLinks } from "@/lib/source-links";
import { CouncilSeatsCard } from "@/components/CouncilSeatsCard";
import { KaihaCard } from "@/components/KaihaCard";
import { GikaihiCard, GikaihiDetails } from "@/components/GikaihiCard";
import { FactGridCard, SchoolTable, commonWhen, type FactItem } from "@/components/FactGridCard";
import { getMedicalCard, getNurseryCard, getSchoolCard } from "@/lib/fact-cards";
import { getCouncilBreakdown } from "@/lib/council-breakdown";
import { GijirokuCard } from "@/components/GijirokuCard";
import { toFixedHalfUp } from "@/lib/format-decimal";

/** 新IA4入口（ui-vi-handoff.md §0.8 で確定。旧 fiscal/budget/mayor は gyosei へ集約・消滅） */
export type IaTab = "machi" | "gyosei" | "gikai" | "kurashi";

/**
 * 経年URL（/{pref}/{gov}/trends/{cardKey}）の cardKey 予約名前空間（append-only 凍結）。
 * frontend-architecture.md §5.6.3（§5.1 のスラッグ凍結を経年URLへ拡張）＝推移URL不変性の前提。
 * append-only＝新カテゴリは末尾に足すだけ。既存の綴りは変更も削除もしない。
 * CardDefinition.trendsCategory の値＝この cardKey。型に用い、未登録・誤綴りをビルド時（型）で弾く。
 * 現行 active＝spending / finance / fiscal-health（trendsCategory 設定済みカード）。
 * child-medical / care-premium は §5.6.3 が挙げる予約名（将来の経年カードで使用）。
 */
export const FROZEN_TREND_CARD_KEYS = [
  "spending",
  "finance",
  "fiscal-health",
  "child-medical",
  "care-premium",
] as const;

export type FrozenTrendCardKey = (typeof FROZEN_TREND_CARD_KEYS)[number];

/**
 * 入口画面（4カード）のラベル定義。ui-vi-handoff.md §0.2「入口カード4枚：
 * まちのすがた／行政のすがた／議会のすがた／くらし」をそのまま用いる。
 * 入口ラベルは各情報カードのtitleとは別概念（入口＝区分そのものの名称）。
 * app/[pref]/[gov]/page.tsx（入口画面）と
 * app/[pref]/[gov]/[tab]/page.tsx（情報画面・generateStaticParams）が
 * この配列を共通で参照する単一定義。
 */
export const ENTRANCE_TABS: { tab: IaTab; label: string }[] = [
  { tab: "machi", label: t("tab-machi") },
  { tab: "gyosei", label: t("tab-gyosei") },
  { tab: "gikai", label: t("tab-gikai") },
  { tab: "kurashi", label: t("tab-kurashi") },
];

/** 入口サマリー1項目（#19・content-spec §7.15 0-1〜0-4）。value は事実の文字列のみ（D-4/D-6/D-12） */
export interface EntranceSummaryItem {
  label: string;
  /** 日本語版は文字列。英語版は、訳さない名前（会派名・氏名の漢字）に lang="ja" を付けた要素になることがある */
  value: ReactNode;
}

/** 符号付き人数表記（5年増減用）。0は±0人（増減なしを明示。欠損の"—"とは区別する） */
function formatSignedCount(diff: number): string {
  if (diff === 0) return tf("p-people", { n: "±0" });
  const sign = diff > 0 ? "+" : "−";
  return tf("p-people", { n: `${sign}${Math.abs(diff).toLocaleString()}` });
}

/**
 * 入口画面（4カード）のサマリー解決層（#19・案A）。既存 getter の派生に閉じ、
 * 新規データ取得・JSON変更を伴わない。getter が null を返した項目は value="—"
 * （欠損規律・中立表示。項目自体は残す）。
 */

/** 入口サマリーの「最大会派」表示（有＝最大人数の会派名／無＝会派なし／確認できず） */
function maxKaihaLabel(kaiha: GikaiCouncilRow["会派"]): ReactNode {
  if (kaiha.status === "有") {
    const max = (kaiha.会派一覧 ?? []).reduce<KaihaEntry | null>((acc, e) => (!acc || e.人数 > acc.人数 ? e : acc), null);
    return max ? nameLabelNode(kaihaLabel(max.会派名)) : "—";
  }
  return kaiha.status === "無" ? t("val-no-groups") : t("val-not-confirmed");
}

export function getEntranceSummary(tab: IaTab, m: MunicipalityConfig): EntranceSummaryItem[] {
  if (tab === "machi") {
    const population = getPopulationTimeseries(m.areaCode) ?? getPopulationTimeseriesTrial(m.areaCode);
    // 試作（D-24）：公開分に無い area_code は試作データ（公開用ビルドでは常に null）
    const aging = getAgingRate(m.areaCode) ?? getAgingRateTrial(m.areaCode);
    const populationValue = population
      ? tf("p-people", { n: population.row.r8_2026.人口_計.toLocaleString() })
      : "—";
    const diffValue = population
      ? formatSignedCount(population.row.r8_2026.人口_計 - population.row.r3_2021.人口_計)
      : "—";
    const agingValue = aging ? `${toFixedHalfUp(aging.row.高齢化率, 1)}%` : "—";
    return [
      { label: t("pop-population"), value: populationValue },
      { label: t("sum-5yr-change"), value: diffValue },
      { label: t("pop-ageing-rate"), value: agingValue },
    ];
  }

  if (tab === "gyosei") {
    const chief = getChief(m.areaCode) ?? getChiefTrial(m.areaCode);
    return [
      { label: t("gov-local-head"), value: chief ? personName(chief.row.area_code, chief.row.氏名) : "—" },
      { label: t("sum-times-elected"), value: chief ? tf("p-times-elected", { n: `${chief.row.回}` }) : "—" },
    ];
  }

  if (tab === "gikai") {
    const assembly = getGikaiAssembly(m.areaCode);
    if (!assembly) {
      // 試作県（D-24）：条例定数・現員（gikai_teiin）と、会派（gikai_council）は別系統。無い項目は「—」
      const teiin = getGikaiTeiinTrial(m.areaCode);
      const council = getGikaiCouncilTrial(m.areaCode);
      return [
        { label: t("card-assembly-seats"), value: teiin ? `${teiin.row.議員定数}` : "—" },
        { label: t("sum-largest-group"), value: council ? maxKaihaLabel(council.row.会派) : "—" },
        { label: t("gov-vacancy"), value: teiin && teiin.row.現員数 !== null ? tf("p-people", { n: `${teiin.row.議員定数 - teiin.row.現員数}` }) : "—" },
      ];
    }
    const row = assembly.row;
    const maxKaihaValue = maxKaihaLabel(row.会派);
    return [
      { label: t("card-assembly-seats"), value: `${row.議員定数}` },
      { label: t("sum-largest-group"), value: maxKaihaValue },
      { label: t("gov-vacancy"), value: tf("p-people", { n: `${row.議員定数 - row.現員数}` }) },
    ];
  }

  // kurashi
  const kodomoIryohi = getKodomoIryohi(m.areaCode) ?? getKodomoIryohiTrial(m.areaCode);
  const kaigoPremium = getKaigoPremium(m.areaCode) ?? getKaigoPremiumTrial(m);
  const kodomoValue = kodomoIryohi && kodomoIryohi.row.対象年齢_通院 ? t("val-available") : "—";
  const kaigoValue = kaigoPremium
    ? tf("p-yen-per-month", { n: kaigoPremium.row.第9期月額基準保険料_円.toLocaleString() })
    : "—";
  return [
    { label: t("card-child-medical"), value: kodomoValue },
    { label: t("sum-care-premium"), value: kaigoValue },
  ];
}

/** getter が返す {row, meta} の共通形。Row はカードごとに異なる */
export interface CardData<Row> {
  row: Row;
  meta: DataMeta;
}

/**
 * カード1枚の静的定義（pref 非依存）。
 * Row 型はエントリ内で resolve / renderVisualization を貫通させ、
 * defineCard() 経由でカタログ配列へ格納する際に unknown へ型消去する。
 */
export interface CardDefinition<Row, E = MunicipalityConfig> {
  /** 安定ID（順位ではなく識別子）。React key・将来のURL断片に使う */
  id: string;
  /** wide＝横幅いっぱい。無ければ横2枚の1枚分（2026-12-15 UIプロトタイプ）。並びは lib/tab-sections.ts */
  gridSize?: "wide";
  /** 見出しを団体ごとに作るとき（「岐阜市長」など）。無ければ title */
  titleOf?: (x: E) => string;
  /** 見出しの左の線画（学校・医療）。識別であって評価ではない（D-4/D-6/D-12） */
  mark?: MarkId;
  /** 見出しの右に比べる相手の選択欄を置くカード */
  pick?: boolean;
  /** データの無い団体ではカードごと出さない（もとのカードが「データ未整備」を出している比較のカード） */
  hideWhenEmpty?: boolean;
  /** 見出しの右に出す時点。無ければ meta.periodLabel */
  periodOf?: (data: CardData<Row>) => string | undefined;
  /** 「＋」の中の詳しい説明（定義・内訳・件数。2026-12-15 運営者指示で本文から移した） */
  renderDetails?: (data: CardData<Row>, x: E, suppressComparison?: boolean) => ReactNode;
  /** 所属入口 */
  tab: IaTab;
  /** 同一 tab 内の表示順。昇順の並びであって評価順ではない（D-4/D-6/D-12）。挿入余地のため10刻み */
  order: number;
  /** 入口配下の情報画面での見出し（従来 Dashboard 直書き → ここへ外出し） */
  title: string;
  /** 更新頻度の表記（例 "年1回"） */
  updateFrequency: string;
  /**
   * 出典表記の静的フォールバック。実出典URL・更新日は resolve() の meta を優先。
   * 保険者名などで動的生成が要る場合は resolveSourceLabel を使う。
   */
  sourceLabel: string;
  /** 補足注記（任意。M1〜M3 は「自治体Watchが加工して作成」等の加工明示に使う） */
  note?: string;
  /**
   * 経年画面が存在するカードのみ設定する経年カテゴリ（ui-vi-handoff §5.3 のURL断片：
   * spending / finance / fiscal-health / child-medical / care-premium）。
   * 情報画面の「推移を見る」導線（§0.8.4）と /trends/{category} の generateStaticParams は
   * この値だけから生成する。未設定＝経年導線なし（gikai 等）。値の有無は「経年時系列データが
   * 実在するか」に一致させる（D-10・単年のみの指標には設定しない）。
   */
  trendsCategory?: FrozenTrendCardKey;
  /** 経年画面での見出し（カードの見出しと違うとき。「歳入」のカードの経年は「財政概況」） */
  trendsTitle?: string;
  /** ほかのカードの経年画面へのリンクだけを出すとき（歳出のカード。経年画面は歳入のカードが持つ） */
  trendsLink?: FrozenTrendCardKey;
  /**
   * 経年画面（/trends/{cardKey}）の描画メタ＋描画関数。trendsCategory を持つカードのみ設定。
   * 単年の resolve/renderVisualization とは独立に、自分の経年時系列 getter を呼んで描画する
   * （§5.6.3・#11.1 直書き負債の解消＝経年ページ側の category 分岐を廃す）。
   * lead/sourceLabel/note は経年画面固有の静的メタ（単年カードの sourceLabel/note とは別物）。
   * render は per-自治体で時系列を取得し、無ければ null（→ notFound）。sourceUrl/updated は時系列 meta 由来。
   */
  trends?: {
    lead: string;
    sourceLabel: string;
    note: string;
    render: (m: E) => { chart: ReactNode; sourceUrl?: string; updated: string } | null;
  };
  /**
   * 自治体設定からデータを解決する。照合キーは MunicipalityConfig.areaCode。
   * pref 固定リテラルに依存しない（D-17）。
   * データ未整備は null（現行 lib/metrics.ts の2値挙動に一致。fetch_error/parse_error の
   * 5値化は pre-launch-blockers 側のパイプライン課題で、ここでは先取りしない）。
   */
  resolve: (m: E) => CardData<Row> | null;
  /** 出典ラベルを動的生成する場合のみ（M2＝広域連合名を含める）。あれば sourceLabel より優先 */
  resolveSourceLabel?: (m: E) => string;
  /**
   * 可視化層。データ有時のみ呼ばれる。row を各コンポーネントの props 形へ変換して描画する。
   * suppressComparison: true の場合、比較値（全国／県内／類似平均）の表示を停止する
   * （spec A-5・lib/staleness.ts の shouldSuppressComparison()）。実測値そのものは停止しない。
   * 比較値を持つカードのみ第3引数を使う（持たないカードは既存の2引数シグネチャのままでよい）。
   * 経年集計（trends）側の停止は本引数の対象外（trends.render は別経路・未対応）。
   */
  renderVisualization: (data: CardData<Row>, m: E, suppressComparison?: boolean) => ReactNode;
}

/**
 * カタログ格納用の型消去ヘルパー。
 * エントリ定義時は Row 型で resolve / renderVisualization の整合を静的に強制し、
 * 戻り値で unknown へ消去して異種配列へ入れる。
 */
export function defineCard<Row, E = MunicipalityConfig>(def: CardDefinition<Row, E>): CardDefinition<unknown, E> {
  return def as CardDefinition<unknown, E>;
}

/**
 * カードカタログ。
 *
 * まち（machi）：§0.7確定7枚を全て登録（人口・世帯・単身世帯高齢化・産業構成・
 * 上位3業種・昼夜間人口比率・一人あたり課税対象所得）。
 * 人口・世帯は同一データソース（m1_1a_population_timeseries.json）
 * の異なる切り出しで、いずれも最新年（r8_2026）のみを使用する。
 *
 * まち以外（行政・議会・くらし）は getter が実在する M1/M2/M3 のみ登録。
 * 行政の 首長・財政概況・財政の健全性（§0.9）／議会（§0.10・指標別5枚）は
 * getter 未実装のため、データ搭載セッションでそれぞれ resolve/renderVisualization
 * を伴うエントリとして追加する（粒度は確定済み・案A）。
 */
// 人口カードの小さな折れ線の年（住基の系列。令和2〜8年）
const POP_YEARS = [
  ["r2_2020", "2020"], ["r3_2021", "2021"], ["r4_2022", "2022"], ["r5_2023", "2023"],
  ["r6_2024", "2024"], ["r7_2025", "2025"], ["r8_2026", "2026"],
] as const;

type MuniStat = { rank: number; rank_out_of: number; group_code: string; group_average: number };
/** 全国順位と類似団体平均の1行。比較を止めているとき・値の無いときは出さない */
function muniNote(c: MuniStat | undefined | null, suppress: boolean | undefined, amount: (v: number) => string): ComparisonNoteProps | undefined {
  if (!c || suppress) return undefined;
  return {
    rankText: tf("p-rank-national", { rank: `${c.rank}`, total: `${c.rank_out_of}` }),
    averageText: tf("p-similar-avg", { group: similarGroupLabel(c.group_code), amount: amount(c.group_average) }),
  };
}

const countSeries = (row: PopulationTimeseriesRow, key: "人口_計" | "世帯数") =>
  POP_YEARS.flatMap(([k, year]) => {
    const value = row[k]?.[key];
    return typeof value === "number" ? [{ year, value }] : [];
  });

const NO_KAIGO_AVERAGES: KaigoAverages = { national: null, prefecture: null };
/** 公開分（岐阜）なら従来の平均。それ以外（試作の県）は、その県のデータセットの平均 */
function kaigoAveragesOf(m: MunicipalityConfig): KaigoAverages {
  const { national, prefecture } = getKaigoPremium(m.areaCode) ? getKaigoAverages() : getKaigoAveragesTrial(m.prefectureName);
  return { national, prefecture };
}

/** ふるさと納税の2つの値（受入額・控除額）を、カードの形に */
function furusatoBlocks(r: FurusatoRow, suppress: boolean | undefined): { intake: FurusatoBlock; deduction: FurusatoBlock } {
  const cmp = (c: MuniStat) => {
    const n = muniNote(c, suppress, (v) => tf("p-yen", { amount: yenAmountMan(v) }));
    return n && { rankSuffix: n.rankText, averageText: n.averageText };
  };
  return {
    intake: {
      amountYen: r.受入_金額_円,
      perCapitaYen: r.一人あたり受入額_円,
      detailLabel: t("fu-count"),
      detailValue: tf("p-fu-count", { n: formatManUnit(r.受入_件数) }),
      comparison: cmp(r.comparison.一人あたり受入額_円),
    },
    deduction: {
      amountYen: r.控除_市町村民税_控除額_円,
      perCapitaYen: r.一人あたり控除額_円,
      detailLabel: t("fu-people"),
      detailValue: tf("p-people", { n: formatManUnit(r.控除_市町村民税_人数) }),
      comparison: cmp(r.comparison.一人あたり控除額_円),
    },
  };
}

/** 財政の健全性の4指標。順序は法定の列挙順（実質赤字→連結実質赤字→実質公債費→将来負担。ui-vi §3.8）で、評価順ではない（D-4）。
 *  早期健全化基準は 赤字系＝団体別／比率系＝共通。将来負担比率の財政再生基準は無い（§3.1） */
export function fiscalIndicators(row: FiscalHealthRow): FiscalHealthIndicator[] {
  const c = getKenzenkaStatutoryCommon();
  const tokens = row.ratio_source_tokens;
  return [
    {
      plainLabel: t("fh-plain-real-deficit"),
      formalLabel: t("ind-real-deficit"),
      id: "実質赤字比率",
      kind: "deficit",
      value: row.実質赤字比率,
      token: tokens.実質赤字比率,
      earlyThreshold: row.実質赤字比率_早期健全化基準,
      regenThreshold: c.実質赤字比率_財政再生基準_市区町村,
    },
    {
      plainLabel: t("fh-plain-consolidated-deficit"),
      formalLabel: t("ind-consolidated-real-deficit"),
      id: "連結実質赤字比率",
      kind: "deficit",
      value: row.連結実質赤字比率,
      token: tokens.連結実質赤字比率,
      earlyThreshold: row.連結実質赤字比率_早期健全化基準,
      regenThreshold: c.連結実質赤字比率_財政再生基準_市区町村,
    },
    {
      plainLabel: t("fh-plain-debt-service"),
      formalLabel: t("ind-real-debt-service"),
      id: "実質公債費比率",
      kind: "ratio",
      value: row.実質公債費比率,
      token: tokens.実質公債費比率,
      earlyThreshold: c.実質公債費比率_早期健全化基準,
      regenThreshold: c.実質公債費比率_財政再生基準,
    },
    {
      plainLabel: t("fh-plain-future-burden"),
      formalLabel: t("ind-future-burden"),
      id: "将来負担比率",
      kind: "ratio",
      value: row.将来負担比率,
      token: tokens.将来負担比率,
      earlyThreshold: c.将来負担比率_早期健全化基準_市区町村,
      regenThreshold: c.将来負担比率_財政再生基準,
    },
  ];
}

export const CARD_REGISTRY: CardDefinition<unknown>[] = [
  // ── まち（machi）§0.7 案A・7/7枚 ──
  defineCard<PopulationTimeseriesRow>({
    id: "m1-population",
    tab: "machi",
    order: 10,
    title: t("pop-total"),
    updateFrequency: t("freq-once-a-year"),
    sourceLabel: t("src-juki"),
    note: t("note-latest-year"),
    // 試作（D-24）：公開分に無い area_code は試作データ（公開用ビルドでは常に null）
    resolve: (m) => getPopulationTimeseries(m.areaCode) ?? getPopulationTimeseriesTrial(m.areaCode),
    renderVisualization: (data, _m, suppressComparison) => (
      <CountCard
        kind="population"
        total={data.row.r8_2026.人口_計}
        prior={data.row.r7_2025?.人口_計 ?? null}
        male={data.row.r8_2026.人口_男}
        female={data.row.r8_2026.人口_女}
        series={countSeries(data.row, "人口_計")}
        comparison={muniNote(data.row.r8_2026.comparison?.人口_計, suppressComparison, (v) => tf("p-people", { n: formatManUnit(Math.round(v)) }))}
      />
    ),
    renderDetails: (data) => <CountSeriesTable series={countSeries(data.row, "人口_計")} unitId="p-people" caption={t("pop-total")} />,
  }),
  defineCard<PopulationTimeseriesRow>({
    id: "m1-household",
    tab: "machi",
    order: 20,
    title: t("card-households"),
    updateFrequency: t("freq-once-a-year"),
    sourceLabel: t("src-juki"),
    note: t("note-latest-year-same"),
    // 試作（D-24）：公開分に無い area_code は試作データ（公開用ビルドでは常に null）
    resolve: (m) => getPopulationTimeseries(m.areaCode) ?? getPopulationTimeseriesTrial(m.areaCode),
    renderVisualization: (data, _m, suppressComparison) => (
      <CountCard
        kind="household"
        total={data.row.r8_2026.世帯数}
        prior={data.row.r7_2025?.世帯数 ?? null}
        series={countSeries(data.row, "世帯数")}
        comparison={muniNote(data.row.r8_2026.comparison?.世帯数, suppressComparison, (v) => tf("p-households", { n: formatManUnit(Math.round(v)) }))}
      />
    ),
    renderDetails: (data) => <CountSeriesTable series={countSeries(data.row, "世帯数")} unitId="p-households" caption={t("card-households")} />,
  }),
  defineCard<{ single: SingleHouseholdRow; aging: AgingRateRow; singlePeriod: string; agingPeriod: string }>({
    id: "m1-single-household-aging",
    gridSize: "wide",
    pick: true,
    periodOf: () => undefined, // 2つの統計の時点が違うため、円の組ごとに時点を書く
    tab: "machi",
    order: 30,
    title: t("card-age-household"),
    // 2026-09-21修正：旧「年1回〜（国勢調査は5年ごと）」は lib/staleness.ts の classifyCycle()
    // が"3年"→"5年"→"年1回/年次"の順で部分一致判定するため、"5年"にマッチして無条件に
    // 5年周期扱いになっていた（単身世帯割合側の年次相当の陳腐化を検知できないバグ）。
    // 実際の更新周期は内訳が異なる（content-spec-v1.md §7.2 1-1b・2026-08-28裁定）：
    //   単身世帯割合＝国勢調査（5年周期・令和7年国勢調査の結果〔令8.9.29公表〕へ2026-10-12に更新済み。次回は令和12年国勢調査）
    //   高齢化率　　＝住民基本台帳 年齢階級別人口（年次更新・国勢調査より鮮度良のため意図的に住基採用）
    // 複合カード1枚に対しclassifyCycle()は単一の周期しか判定できないため、
    // 2指標のうち厳しい方（年次）をカード全体のupdateFrequencyとして採用する
    // （緩い方に倒すと年次側の陳腐化を見逃す。厳しい方に倒す誤りは無駄な確認を促すだけで実害がない）。
    updateFrequency: t("freq-annual"),
    sourceLabel: t("src-census-juki"),
    note: t("note-two-stats-detail"),
    resolve: (m) => {
      // 試作（D-24）：公開分に無い area_code は試作データ（公開用ビルドでは常に null）
      const single = getSingleHousehold(m.areaCode) ?? getSingleHouseholdTrial(m.areaCode);
      const aging = getAgingRate(m.areaCode) ?? getAgingRateTrial(m.areaCode);
      if (!single || !aging) return null;
      // 2指標で出典の時点が異なる（単身世帯＝国勢調査、高齢化率＝住民基本台帳）ため、対象年度は両方を並べて表示する
      // （2026-10-12 修正：旧実装は新しい方の meta だけを使い、片方の時点を両方の時点のように表示していた）。
      // 更新日は新しい方、取得日は古い方（陳腐化判定を厳しい側に倒す）、系譜は両方を連結する。
      const periodLabel =
        single.meta.periodLabel && aging.meta.periodLabel
          ? tf("p-sha-period", { a: `${single.meta.periodLabel}`, b: `${aging.meta.periodLabel}` })
          : undefined;
      const fetchedCandidates = [single.meta.fetchedAt, aging.meta.fetchedAt].filter(
        (d): d is string => Boolean(d),
      );
      return {
        row: { single: single.row, aging: aging.row, singlePeriod: single.meta.periodLabel ?? "", agingPeriod: aging.meta.periodLabel ?? "" },
        meta: {
          updated: single.meta.updated >= aging.meta.updated ? single.meta.updated : aging.meta.updated,
          periodLabel,
          fetchedAt: fetchedCandidates.length ? fetchedCandidates.sort()[0] : undefined,
          sources: [...(single.meta.sources ?? []), ...(aging.meta.sources ?? [])],
          links: [
            { label: t("src-census"), url: single.meta.sourceUrl ?? pickSourceUrl(single.meta.sources?.at(-1)) },
            { label: t("src-juki"), url: aging.meta.sourceUrl ?? pickSourceUrl(aging.meta.sources?.at(-1)) },
          ],
        },
      };
    },
    renderVisualization: (data, m, suppressComparison) => {
      const { single, aging, singlePeriod, agingPeriod } = data.row;
      const of = (c: MuniStat | undefined | null, value: number, period: string) => ({ value, period, average: !c || suppressComparison ? null : c.group_average, comparison: muniNote(c, suppressComparison, (v) => `${v}%`) });
      return (
        <AgeHouseholdCard
          aging={of(aging.comparison, aging.高齢化率, agingPeriod)}
          single={of(single.comparison, single.単身世帯割合, singlePeriod)}
          avgLabel={t("cs-similar-avg")}
          selfLabel={m.label}
          selfCode={suppressComparison || m.kind === "ward" ? undefined : m.areaCode}
        />
      );
    },
  }),
  defineCard<IndustryRow>({
    id: "m1-industry-composition",
    tab: "machi",
    order: 40,
    title: t("card-employment-by-industry"),
    updateFrequency: t("freq-5yr-census"),
    sourceLabel: t("src-census"),
    note: t("note-sectors"),
    // 試作（D-24）：公開分に無い area_code は試作データ（公開用ビルドでは常に null）
    resolve: (m) => getIndustry(m.areaCode) ?? getIndustryTrial(m.areaCode),
    renderVisualization: (data, _m, suppressComparison) => {
      const r = data.row;
      const note = (c: MuniStat | undefined) => muniNote(c, suppressComparison, (v) => `${v}%`);
      return (
        <IndustryCompositionSummary
          rows={[
            { pct: r.第1次構成比, count: r.第1次就業者数, comparison: note(r.comparison?.第1次構成比) },
            { pct: r.第2次構成比, count: r.第2次就業者数, comparison: note(r.comparison?.第2次構成比) },
            { pct: r.第3次構成比, count: r.第3次就業者数, comparison: note(r.comparison?.第3次構成比) },
          ]}
        />
      );
    },
  }),
  defineCard<IndustryRow>({
    id: "m1-top-industries",
    tab: "machi",
    order: 50,
    title: t("card-top3-industries"),
    updateFrequency: t("freq-5yr-census"),
    sourceLabel: t("src-census"),
    note: t("note-top3"),
    // 試作（D-24）：公開分に無い area_code は試作データ（公開用ビルドでは常に null）
    resolve: (m) => getIndustry(m.areaCode) ?? getIndustryTrial(m.areaCode),
    renderVisualization: (data) => <TopIndustriesList industries={data.row.上位3業種} />,
  }),
  defineCard<DaynightRow>({
    id: "m1-daynight-ratio",
    tab: "machi",
    order: 60,
    title: t("card-day-night-ratio"),
    updateFrequency: t("freq-5yr-census"),
    sourceLabel: t("src-census"),
    // 試作（D-24）：公開分に無い area_code は試作データ（公開用ビルドでは常に null）
    resolve: (m) => getDaynight(m.areaCode) ?? getDaynightTrial(m.areaCode),
    renderVisualization: (data, _m, suppressComparison) => (
      <DaynightRatioStat
        ratio={data.row.昼夜間人口比率}
        average={suppressComparison ? undefined : data.row.comparison?.group_average}
        averageLabel={t("cs-similar-avg")}
        comparison={muniNote(data.row.comparison, suppressComparison, (v) => toFixedHalfUp(v, 1))}
      />
    ),
  }),
  defineCard<TaxableIncomeRow>({
    id: "m1-taxable-income",
    tab: "machi",
    order: 70,
    title: t("card-taxable-income"),
    updateFrequency: t("freq-once-a-year"),
    sourceLabel: t("src-estat-municipal"),
    // 試作（D-24）：公開分に無い area_code は試作データ（公開用ビルドでは常に null）
    resolve: (m) => getTaxableIncome(m.areaCode) ?? getTaxableIncomeTrial(m.areaCode),
    renderVisualization: (data, m, suppressComparison) => (
      <TaxableIncomeCard
        value={data.row.一人あたり課税対象所得_万円}
        selfLabel={m.label}
        average={suppressComparison ? undefined : data.row.comparison?.group_average}
        averageLabel={t("cs-similar-avg")}
        comparison={muniNote(data.row.comparison, suppressComparison, (v) => tf("p-man-yen", { amount: manYenAmount(toFixedHalfUp(v, 1)) }))}
      />
    ),
  }),

  // ── 行政（gyosei）§0.9 案A ──
  // 首長=order10 / 財政概況=20（後続Stage）/ 財政の健全性=30（後続Stage）/ M3=40。
  defineCard<ChiefRow>({
    id: "m2-chief",
    gridSize: "wide",
    titleOf: (m) => tf("card-mayor-of", { name: m.label }),
    periodOf: (data) => tf("p-elected", { d: ymd(data.row.当選年月日) }),
    tab: "gyosei",
    order: 10,
    title: t("card-local-head"),
    updateFrequency: t("freq-each-election"),
    // 自治総研 利用条件（using-data-note）: 実施機関名＋「自治体選挙結果調査」の明記が必須（content-spec §7.4）
    sourceLabel: t("src-jichisoken-elections"),
    // 経年導線なし（ui-vi §0.9）。生値・事実提示ゆえ加工主体明示（フッター③）は付与しない（§4.5 I3）
    // 英語版だけの注記（辞書の ja は空＝日本語版には出さない。2026-10-23 運営者裁定）
    note: t("note-family-name-first") || undefined,
    resolve: (m) => getChief(m.areaCode) ?? getChiefTrial(m.areaCode),
    renderVisualization: (data) => <ChiefCard row={data.row} />,
  }),
  defineCard<FinanceOverviewRow>({
    id: "m2-finance-overview",
    tab: "gyosei",
    order: 20,
    title: t("revenue"),
    trendsTitle: t("card-finance-overview"),
    updateFrequency: t("freq-annual"),
    sourceLabel: t("src-mic-municipal-accounts"),
    // V1は普通会計1系統（統計比較のため国が統一集計した会計。一般会計を中核に含む）。特別会計・
    //   企業会計はデータ不在かつ需要の観点から外す（ui-vi §4.6 の3区分展開はV1では採らない・
    //   absence as content・§0.9追補2026-09-09）。
    // 経年（trends/finance＝財政規模の棒グラフ）: m2_3_finance_scale_multiyear.json（FY2015〜FY2024）。
    //   経年画面の描画は ui-vi §5.8。trends ページ汎用化と同時に付与済み。
    trendsCategory: "finance",
    trends: {
      lead: t("lead-finance-scale"),
      sourceLabel: t("src-mic-municipal-accounts"),
      note: t("note-finance-scale"),
      render: (m) => {
        const ts = getFinanceScaleTimeseries(m.areaCode) ?? getFinanceScaleTimeseriesTrial(m.areaCode);
        if (!ts) return null;
        const points: FinanceScalePoint[] = EXPENDITURE_FY_KEYS.map((k) => {
          const v = ts.row[k];
          return { fyLabel: k.replace("fy", ""), 歳入: v ? v["歳入総額_千円"] : null, 歳出: v ? v["歳出総額_千円"] : null };
        });
        return { chart: <FinanceScaleTrendsChart data={points} msgs={msgsFor(FINANCE_SCALE_CHART_MSG_IDS)} />, sourceUrl: ts.meta.sourceUrl, updated: ts.meta.updated };
      },
    },
    // 前年比は同一団体（§7.12 2-2e）。生値ゆえ加工主体明示（フッター③）は付与しない。
    resolve: (m) => getFinanceOverview(m.areaCode) ?? getFinanceOverviewTrial(m.areaCode),
    renderVisualization: (data) => <FinanceCard section={data.row.revenue} />,
    renderDetails: (data) => <FinanceDetails section={data.row.revenue} caption={t("revenue")} />,
  }),
  // 歳出（2026-12-15：歳入と歳出を2枚に分けた。経年画面は歳入のカードと共通）
  defineCard<FinanceOverviewRow>({
    id: "m2-finance-expenditure",
    tab: "gyosei",
    order: 25,
    title: t("expenditure"),
    updateFrequency: t("freq-annual"),
    sourceLabel: t("src-mic-municipal-accounts"),
    trendsLink: "finance",
    resolve: (m) => getFinanceOverview(m.areaCode) ?? getFinanceOverviewTrial(m.areaCode),
    renderVisualization: (data) => <FinanceCard section={data.row.expenditure} />,
    renderDetails: (data) => <FinanceDetails section={data.row.expenditure} caption={t("expenditure")} />,
  }),
  defineCard<FiscalHealthRow>({
    id: "m2-fiscal-health",
    gridSize: "wide",
    tab: "gyosei",
    order: 30,
    title: t("card-fiscal-soundness"),
    updateFrequency: t("freq-annual"),
    sourceLabel: t("src-mic-municipal-accounts-soundness"),
    // 経年（trends/fiscal-health＝比率ごと折れ線＋水平法定基準線）: m2_4_kenzenka_shichoson_multiyear.json
    //   （FY2015〜FY2024）。経年画面の描画は ui-vi §5.9。基準線は単年（m2_2）側の getter から取る
    //   （赤字系の早期＝団体別／その他＝共通）。trends ページ汎用化と同時に付与済み。
    trendsCategory: "fiscal-health",
    trends: {
      lead: t("lead-kenzenka"),
      sourceLabel: t("src-mic-soundness-summary"),
      note: t("note-soundness-standards"),
      render: (m) => {
        const ts = getKenzenkaTimeseries(m.areaCode) ?? getKenzenkaTimeseriesTrial(m.areaCode);
        const single = getKenzenkaSingleYear(m.areaCode) ?? getKenzenkaSingleYearTrial(m.areaCode);
        if (!ts || !single) return null;
        const c = getKenzenkaStatutoryCommon();
        const toVal = (v: KenzenkaRatioValue): number | null =>
          v === null ? null : v === "-" ? 0 : v;
        const pointsOf = (sel: (f: KenzenkaFyValue) => KenzenkaRatioValue) =>
          EXPENDITURE_FY_KEYS.map((k) => {
            const fy = ts.row[k];
            return { fyLabel: k.replace("fy", ""), value: fy ? toVal(sel(fy)) : null };
          });
        const series: KenzenkaTrendSeries[] = [
          {
            plainLabel: t("fh-plain-real-deficit"),
            formalLabel: t("ind-real-deficit"),
            early: single.row.実質赤字比率_早期健全化基準,
            regen: c.実質赤字比率_財政再生基準_市区町村,
            points: pointsOf((f) => f.実質赤字比率),
          },
          {
            plainLabel: t("fh-plain-consolidated-deficit"),
            formalLabel: t("ind-consolidated-real-deficit"),
            early: single.row.連結実質赤字比率_早期健全化基準,
            regen: c.連結実質赤字比率_財政再生基準_市区町村,
            points: pointsOf((f) => f.連結実質赤字比率),
          },
          {
            plainLabel: t("fh-plain-debt-service"),
            formalLabel: t("ind-real-debt-service"),
            early: c.実質公債費比率_早期健全化基準,
            regen: c.実質公債費比率_財政再生基準,
            points: pointsOf((f) => f.実質公債費比率),
          },
          {
            plainLabel: t("fh-plain-future-burden"),
            formalLabel: t("ind-future-burden"),
            early: c.将来負担比率_早期健全化基準_市区町村,
            regen: c.将来負担比率_財政再生基準,
            points: pointsOf((f) => f.将来負担比率),
          },
        ];
        return { chart: <KenzenkaTrendsChart series={series} msgs={msgsFor(KENZENKA_CHART_MSG_IDS)} />, sourceUrl: ts.meta.sourceUrl, updated: ts.meta.updated };
      },
    },
    // 法定事実の提示ゆえ加工主体明示（フッター③）は付与しない（ui-vi §0.9・§4.5 I3）
    resolve: (m) => withLinks(getKenzenkaSingleYear(m.areaCode) ?? getKenzenkaSingleYearTrial(m.areaCode), soundnessLinks(t("src-mic-municipal-accounts"))),
    renderVisualization: (data) => <FiscalHealthCard indicators={fiscalIndicators(data.row)} />,
    renderDetails: (data) => <FiscalHealthDetails indicators={fiscalIndicators(data.row)} />,
  }),
  defineCard<ExpenditureRow>({
    id: "m3-expenditure",
    pick: true,
    gridSize: "wide",
    tab: "gyosei",
    order: 40,
    title: t("card-expenditure-per-resident"),
    updateFrequency: t("freq-once-a-year"),
    sourceLabel: t("src-mic-local-finance-survey"),
    note: t("note-per-resident"),
    // 経年（trends/spending）: m3_expenditure_multiyear.json（FY2015〜FY2024）が実在（§5.3・§5.8 折れ線）
    trendsCategory: "spending",
    trends: {
      lead: t("lead-expenditure"),
      sourceLabel: t("src-mic-local-finance-survey"),
      note: t("note-per-resident-yearly"),
      render: (m) => {
        const ts = getExpenditureTimeseries(m.areaCode) ?? getExpenditureTimeseriesTrial(m.areaCode);
        if (!ts) return null;
        const points: ExpenditureTrendPoint[] = EXPENDITURE_FY_KEYS.map((k) => {
          const v = ts.row[k];
          return {
            fyLabel: k.replace("fy", ""),
            民生費: v ? v["民生費_円/人"] : null,
            教育費: v ? v["教育費_円/人"] : null,
            土木費: v ? v["土木費_円/人"] : null,
            普通建設事業費: v ? v["普通建設事業費_円/人"] : null,
          };
        });
        return { chart: <ExpenditureTrendsChart data={points} msgs={msgsFor(EXPENDITURE_CHART_MSG_IDS)} />, sourceUrl: ts.meta.sourceUrl, updated: ts.meta.updated };
      },
    },
    resolve: (m) => getExpenditure(m.areaCode) ?? getExpenditureTrial(m.areaCode), // area_code 照合（試作県はあとから）
    renderVisualization: (data, m, suppressComparison) => {
      const r = data.row;
      // 試作県（D-24）は、その県のデータセットの県内平均を使う。岐阜は従来どおり。
      const trial = getExpenditureTrial(r.area_code);
      const { national: na, prefecture: pa } = trial
        ? { national: trial.national, prefecture: trial.prefecture }
        : getExpenditureAverages();
      // A-5：停止時は比較値のみnullへ（実測値=valuePerCapitaは常に表示）。
      const nat = (v: number | null) => (suppressComparison ? null : v);
      const chartData: ExpenditureBarChartDatum[] = [
        {
          label: t("exp-public-welfare"), id: "民生費",
          valuePerCapita: r["民生費_円/人"],
          nationalAverage: nat(na ? na["民生費_円/人"] : null),
          prefectureAverage: nat(pa ? pa["民生費_円/人"] : null),
        },
        {
          label: t("exp-education"), id: "教育費",
          valuePerCapita: r["教育費_円/人"],
          nationalAverage: nat(na ? na["教育費_円/人"] : null),
          prefectureAverage: nat(pa ? pa["教育費_円/人"] : null),
        },
        {
          label: t("exp-civil-eng"), id: "土木費",
          valuePerCapita: r["土木費_円/人"],
          nationalAverage: nat(na ? na["土木費_円/人"] : null),
          prefectureAverage: nat(pa ? pa["土木費_円/人"] : null),
        },
        {
          label: t("exp-ordinary-construction"), id: "普通建設事業費",
          valuePerCapita: r["普通建設事業費_円/人"],
          nationalAverage: nat(na ? na["普通建設事業費_円/人"] : null),
          prefectureAverage: nat(pa ? pa["普通建設事業費_円/人"] : null),
        },
      ];
      return <ExpenditureBarChart data={chartData} selfLabel={m.label} compare={suppressComparison || m.kind === "ward" ? undefined : { selfCode: m.areaCode }} />;
    },
    renderDetails: (_data, m) => <p>{tf("p-ex-note", { pref: prefLabel(m.prefectureName) })}</p>,
  }),

  // ── 議会（gikai）§0.10 案A・5枚 ──
  defineCard<GikaiCouncilRow>({
    id: "gikai-cho-fukucho",
    tab: "gikai",
    order: 10,
    title: t("card-chair-vice"),
    updateFrequency: t("freq-each-assembly-election"),
    sourceLabel: t("src-assembly-websites"),
    // 英語版だけの注記（辞書の ja は空＝日本語版には出さない。2026-10-23 運営者裁定）
    note: t("note-family-name-first") || undefined,
    resolve: (m) => withLinks<GikaiCouncilRow>(getGikaiAssembly(m.areaCode) ?? getGikaiCouncilTrial(m.areaCode), chairLinks(m.label)),
    renderVisualization: (data, m) => (
      <GikaiChoFukuchoCard
        areaCode={m.areaCode}
        chairName={data.row.正副議長.議長氏名}
        viceChairName={data.row.正副議長.副議長氏名}
        chairSince={data.row.正副議長.議長就任日}
        viceChairSince={data.row.正副議長.副議長就任日}
        sinceAsOf={data.row.正副議長.就任日_基準日}
        previous={data.row.正副議長.直前}
      />
    ),
    renderDetails: (data) => <ChairAsOf sinceAsOf={data.row.正副議長.就任日_基準日} />,
  }),
  defineCard<GikaiTeiinRow>({
    id: "gikai-teisu",
    // 日付は現員の横に出す（現員を議会の名簿から取った団体は、総務省の資料と日付が違うため）
    periodOf: (data) => (data.row.現員数 === null ? data.meta.periodLabel : undefined),
    tab: "gikai",
    order: 20,
    title: t("card-assembly-seats"),
    updateFrequency: t("freq-annual"),
    sourceLabel: t("src-mic-assembly-seats"),
    resolve: (m) => withLinks<GikaiTeiinRow>(getGikaiAssembly(m.areaCode) ?? getGikaiTeiinTrial(m.areaCode), seatsLinks(m.label, t("src-mic-assembly-seats"))),
    renderVisualization: (data, _m, suppressComparison) => {
      const c = suppressComparison ? null : data.row.comparison;
      return (
        <CouncilSeatsCard
          teisu={data.row.議員定数}
          genin={data.row.現員数}
          asOf={seatsAsOf(data.row.現員_時点)}
          averages={c ? [{ label: t("col-national-avg"), value: c.national_average }, { label: t("cs-similar-avg"), value: c.group_average }] : undefined}
        />
      );
    },
  }),
  defineCard<GikaiCouncilRow>({
    id: "gikai-kaiha",
    tab: "gikai",
    order: 30,
    title: t("card-political-groups"),
    updateFrequency: t("freq-annual"),
    sourceLabel: t("src-assembly-websites"),
    // 英語版だけ、会派名を日本語のまま出す旨を足す（辞書の ja は空＝日本語版の注記は変わらない）
    note: [t("note-three-states"), t("note-kaiha-names-ja")].filter(Boolean).join(" "),
    periodOf: (data) => asOfText(data.row.会派.時点),
    resolve: (m) => withLinks<GikaiCouncilRow>(getGikaiAssembly(m.areaCode) ?? getGikaiCouncilTrial(m.areaCode), kaihaLinks(m.label)),
    renderVisualization: (data) => (
      <KaihaCard
        status={data.row.会派.status}
        list={data.row.会派.会派一覧?.map((e) => ({ name: e.会派名, count: e.人数 })) ?? null}
        note={data.row.会派.参考メモ ? dataTextString("kaiha_memo", data.row.会派.参考メモ) : data.row.会派.参考メモ}
      />
    ),
  }),
  // 議案と議決（2026-11-28 運営者指示）：議会費の位置に置き、議会費・議事録Web公開を後ろへ。最新の年の会期と一覧ページへの導線
  defineCard<GiketsuCardRow>({
    id: "gikai-giketsu",
    tab: "gikai",
    order: 35,
    title: t("card-bills-votes"),
    updateFrequency: t("freq-each-session"),
    sourceLabel: t("src-assembly-websites"),
    resolve: (m) => {
      const latest = giketsuLatest(m.areaCode);
      // 会期の資料に URL の記録が無い議会と、議決結果の一覧が公開されていない議会は、その議会の公式ページへ
      const site = (getGikaiAssembly(m.areaCode) ?? getGikaiCouncilTrial(m.areaCode))?.row;
      const links = [{ label: tf("p-src-council", { name: m.label }), url: latest?.sourceUrl ?? (site && chairLinks(m.label)(site)[0].url) }];
      if (latest) {
        return {
          row: { kind: "data", basePath: `/${m.prefSlug}/${m.slug}/gikai/giketsu`, year: latest.year, sessions: latest.sessions },
          meta: { updated: latest.fetchedAt ?? "-", fetchedAt: latest.fetchedAt ?? undefined, sourceUrl: latest.sourceUrl ?? undefined, links, periodLabel: tf("gk-year-label", { year: String(latest.year) }) },
        };
      }
      const notice = giketsuNotice(m.areaCode);
      if (!notice) return null; // 未整備（試作の県など）
      return { row: { kind: "notice", text: t(notice === "none-published" ? "gk-none-published" : "gk-none-unconfirmed") }, meta: { updated: "-", links } };
    },
    renderVisualization: (data) => <GiketsuCard row={data.row} />,
  }),
  defineCard<GikaihiRow>({
    id: "gikai-hi",
    gridSize: "wide",
    tab: "gikai",
    order: 40,
    title: t("card-assembly-expenditure"),
    updateFrequency: t("freq-annual"),
    sourceLabel: t("src-mic-municipal-accounts"),
    note: t("note-same-as-overview"),
    resolve: (m) => getGikaihi(m.areaCode) ?? getGikaihiTrial(m.areaCode),
    renderVisualization: (data, m) => (
      <GikaihiCard
        current={data.row.議会費_千円}
        prior={data.row.議会費_前年_千円}
        breakdown={getCouncilBreakdown(m.areaCode, data.row.議会費_千円)}
      />
    ),
    renderDetails: (data, m) => <GikaihiDetails current={data.row.議会費_千円} breakdown={getCouncilBreakdown(m.areaCode, data.row.議会費_千円)} />,
  }),
  defineCard<GikaiCouncilRow>({
    id: "gikai-gijiroku",
    tab: "gikai",
    order: 50,
    title: t("card-minutes-online"),
    updateFrequency: t("freq-annual"),
    sourceLabel: t("src-assembly-websites"),
    resolve: (m) => {
      const hit = getGikaiAssembly(m.areaCode) ?? getGikaiCouncilTrial(m.areaCode);
      // 試作県で会議録本文の公開を確認できなかった団体（議事録公開 null）は「データ未整備」
      return hit && hit.row.議事録公開 ? withLinks<GikaiCouncilRow>(hit, minutesLinks(m.label)) : null;
    },
    renderVisualization: (data) => (
      <GijirokuCard
        status={data.row.議事録公開!.status}
        format={data.row.議事録公開!.公開形式}
        url={data.row.議事録公開!.url}
      />
    ),
  }),

  // ── くらし（kurashi）§0.11 案A・2枚＋F-6 ふるさと納税（2026-10-07 運営者裁定で追加・計3枚）──
  defineCard<KodomoIryohiRow>({
    id: "m1-kodomo-iryohi",
    tab: "kurashi",
    order: 10,
    title: t("card-child-medical"),
    updateFrequency: t("freq-once-a-year"),
    sourceLabel: t("src-cfa-child-medical"),
    note: t("note-table"),
    resolve: (m) => getKodomoIryohi(m.areaCode) ?? getKodomoIryohiTrial(m.areaCode),
    renderVisualization: (data) => {
      const r = data.row;
      return (
        <ChildMedicalSubsidyTable
          ageOutpatient={r.対象年齢_通院}
          ageInpatient={r.対象年齢_入院}
          incomeLimitOutpatient={r.所得制限_通院}
          incomeLimitInpatient={r.所得制限_入院}
          copayOutpatient={r.一部自己負担_通院}
          copayInpatient={r.一部自己負担_入院}
          studentMedical={r.学生医療}
        />
      );
    },
    renderDetails: (data) => {
      // 試作県（D-24）は、その県のデータセットから数えた分布を使う。岐阜は従来どおり。
      const trial = getKodomoIryohiTrial(data.row.area_code);
      return <ChildMedicalDetails distribution={trial ? trial.distribution : getKodomoIryohiDistribution()} />;
    },
  }),
  defineCard<KaigoPremiumRow>({
    id: "m2-kaigo-premium",
    tab: "kurashi",
    order: 20,
    title: t("card-care-premium"),
    updateFrequency: t("freq-3yr"),
    sourceLabel: t("src-mhlw"),
    note: t("note-care-premium"),
    // 試作（D-24）：公開分に無い団体は試作データ（公開用ビルドでは常に null）
    resolve: (m) => getKaigoPremium(m.areaCode) ?? getKaigoPremiumTrial(m),
    resolveSourceLabel: (m) => getKaigoPremiumSourceLabel(m.kaigoInsurerName),
    renderVisualization: (data, m, suppressComparison) => {
      const r = data.row;
      return (
        <KaigoPremiumSummary
          insurerName={r.市区町村名}
          current={r.第9期月額基準保険料_円}
          previous={r.第8期月額基準保険料_円}
          growthRate={r.伸び率}
          averages={suppressComparison ? NO_KAIGO_AVERAGES : kaigoAveragesOf(m)}
        />
      );
    },
    renderDetails: (data, m, suppressComparison) => <KaigoDetails certificationRate={data.row.要介護認定率} averages={suppressComparison ? NO_KAIGO_AVERAGES : kaigoAveragesOf(m)} />,
  }),
  // 子ども医療費助成と介護保険料を、選んだ市町村と並べる（2026-12-15 UIプロトタイプ）。選択欄はこのカードに1つだけ
  defineCard<{ kodomo: KodomoIryohiRow | null; kaigo: KaigoPremiumRow | null; kodomoPeriod: string; kaigoPeriod: string }>({
    id: "kurashi-compare",
    gridSize: "wide",
    pick: true,
    hideWhenEmpty: true,
    tab: "kurashi",
    order: 25,
    title: t("card-life-compare"),
    updateFrequency: t("freq-once-a-year"),
    sourceLabel: `${t("src-cfa-child-medical")}${t("ui-list-sep")}${t("src-mhlw")}`,
    periodOf: () => undefined,
    resolve: (m) => {
      if (m.kind === "ward") return null;
      const a = getKodomoIryohi(m.areaCode) ?? getKodomoIryohiTrial(m.areaCode);
      const b = getKaigoPremium(m.areaCode) ?? getKaigoPremiumTrial(m);
      if (!a && !b) return null;
      const metas = [a?.meta, b?.meta].flatMap((x) => (x ? [x] : []));
      const fetched = metas.flatMap((x) => (x.fetchedAt ? [x.fetchedAt] : [])).sort();
      return {
        row: { kodomo: a?.row ?? null, kaigo: b?.row ?? null, kodomoPeriod: a?.meta.periodLabel ?? "", kaigoPeriod: b?.meta.periodLabel ?? "" },
        meta: {
          updated: metas.map((x) => x.updated).sort().at(-1) ?? "-",
          fetchedAt: fetched[0],
          links: [
            ...(a ? [{ label: t("src-cfa-child-medical"), url: a.meta.sourceUrl ?? pickSourceUrl(a.meta.sources?.at(-1)) }] : []),
            ...(b ? [{ label: t("src-mhlw"), url: b.meta.sourceUrl ?? pickSourceUrl(b.meta.sources?.at(-1)) }] : []),
          ],
        },
      };
    },
    renderVisualization: (data, m, suppressComparison) => (
      <LifeCompareCard
        selfLabel={m.label}
        selfCode={m.areaCode}
        kodomo={data.row.kodomo}
        kaigo={data.row.kaigo?.第9期月額基準保険料_円 ?? null}
        averages={suppressComparison ? NO_KAIGO_AVERAGES : kaigoAveragesOf(m)}
        kodomoPeriod={data.row.kodomoPeriod}
        kaigoPeriod={data.row.kaigoPeriod}
      />
    ),
    renderDetails: () => <p>{t("lc-note")}</p>,
  }),
  defineCard<FurusatoRow>({
    id: "m4-5-furusato",
    tab: "kurashi",
    order: 30,
    title: t("card-furusato"),
    updateFrequency: t("freq-once-a-year"),
    sourceLabel: t("src-mic-furusato"),
    note: t("note-furusato"),
    // 試作（D-24）：公開分に無い area_code は試作データ（公開用ビルドでは常に null）
    resolve: (m) => getFurusato(m.areaCode) ?? getFurusatoTrial(m.areaCode),
    renderVisualization: (data, _m, suppressComparison) => <FurusatoCard {...furusatoBlocks(data.row, suppressComparison)} />,
    renderDetails: (data, _m, suppressComparison) => <FurusatoDetails {...furusatoBlocks(data.row, suppressComparison)} />,
  }),
  // 森林環境譲与税（L-8）。読む県は forest-tax.ts がこのビルドに含まれる県だけに絞る。
  defineCard<ForestTaxRow>({
    id: "l8-forest-tax",
    tab: "kurashi",
    order: 40,
    title: t("card-forest-tax"),
    updateFrequency: t("freq-once-a-year"),
    sourceLabel: t("src-forest-municipal"),
    note: t("note-forest-municipal"),
    resolve: (m) => withLinks(getForestTax(m.areaCode), forestLinks(m.label)),
    renderVisualization: (data) => {
      const r = data.row;
      return (
        <ForestTaxCard
          jouyoYen={r.jouyo_yen}
          katsuyoYen={r.katsuyo_yen}
          katsuyoNote={r.katsuyo_basis !== null && r.katsuyo_basis !== "譲与税充当額" ? dataTextString("forest_basis", r.katsuyo_basis) : undefined}
          tsumitateYen={r.kikin_tsumitate_yen}
          uses={r.main_uses}
        />
      );
    },
    renderDetails: (data) => <ForestTaxDetails jouyoYen={data.row.jouyo_yen} katsuyoYen={data.row.katsuyo_yen} tsumitateYen={data.row.kikin_tsumitate_yen} />,
  }),
  // 次版の拡充（L-18・2026-11-08）：医療・保育所等・学校・園。最新値のみ（推移は trends/kurashi）。
  defineCard<{ items: FactItem[] }>({
    id: "l18-medical",
    mark: "cross",
    tab: "kurashi",
    order: 50,
    title: t("card-medical"),
    updateFrequency: t("freq-once-a-year"),
    sourceLabel: t("src-ssds-estat"),
    note: t("tn-iryo"),
    resolve: (m) => getMedicalCard(m.areaCode),
    renderVisualization: (data) => <FactGridCard items={data.row.items} caption={t("card-medical")} />,
  }),
  defineCard<{ items: FactItem[] }>({
    id: "l18-nursery",
    mark: "baby",
    tab: "kurashi",
    order: 60,
    title: t("card-nursery"),
    updateFrequency: t("freq-once-a-year"),
    sourceLabel: t("src-ssds-cfa"),
    note: `${t("tn-nursery")} ${t("tn-nursery-cap")}`,
    resolve: (m) => withLinks(getNurseryCard(m.areaCode), nurseryLinks),
    renderVisualization: (data) => <FactGridCard items={data.row.items} caption={t("card-nursery")} />,
  }),
  defineCard<{ items: FactItem[] }>({
    id: "l18-school",
    mark: "school",
    periodOf: (data) => commonWhen(data.row.items),
    tab: "kurashi",
    order: 70,
    title: t("card-school"),
    updateFrequency: t("freq-once-a-year"),
    sourceLabel: t("src-ssds-estat"),
    note: t("tn-school"),
    resolve: (m) => getSchoolCard(m.areaCode),
    renderVisualization: (data) => <SchoolTable items={data.row.items} caption={t("card-school")} />,
  }),
];

/** 指定入口のカードを order 昇順で返す（並びは非評価的・D-4/D-6/D-12） */
/** 入口のタブ。政令市の区は、「まちのすがた」と、区の値があるカードを持つタブだけ（無いタブは出さない）。区以外は ENTRANCE_TABS のまま */
export function entranceTabsFor(m: MunicipalityConfig): { tab: IaTab; label: string }[] {
  if (m.kind !== "ward") return ENTRANCE_TABS;
  return ENTRANCE_TABS.filter((et) => et.tab === "machi" || cardsForTab(et.tab).some((d) => d.resolve(m) !== null));
}

export function cardsForTab(tab: IaTab): CardDefinition<unknown>[] {
  return CARD_REGISTRY.filter((c) => c.tab === tab).sort((a, b) => a.order - b.order);
}

/** レンダラが出典ラベルを決めるときの共通ヘルパー（動的があれば優先） */
export function resolveSourceLabel(
  def: CardDefinition<unknown>,
  m: MunicipalityConfig,
): string {
  return def.resolveSourceLabel ? def.resolveSourceLabel(m) : def.sourceLabel;
}

/**
 * 経年カテゴリの帰属メタ（ui-vi-handoff §0.8.3 の帰属・§0.8.4 の戻り先/パンくず生成に使う）。
 * trendsCategory を持つカードから機械的に導出する（カテゴリ→入口/カード見出しの単一の出どころ）。
 */
export interface TrendsCategoryMeta {
  category: string;
  tab: IaTab;
  tabLabel: string;
  cardTitle: string;
  cardId: string;
}

/** trendsCategory を設定済みのカードから経年カテゴリ一覧を返す（/trends generateStaticParams の唯一の源） */
export function listTrendsCategories(): TrendsCategoryMeta[] {
  return CARD_REGISTRY.filter((c) => c.trendsCategory).map((c) => ({
    category: c.trendsCategory!,
    tab: c.tab,
    tabLabel: ENTRANCE_TABS.find((et) => et.tab === c.tab)?.label ?? c.tab,
    cardTitle: c.trendsTitle ?? c.title,
    cardId: c.id,
  }));
}

/** 経年カテゴリ1件のメタを引く。無ければ undefined（経年画面側で notFound に落とす） */
export function getTrendsCategory(category: string): TrendsCategoryMeta | undefined {
  return listTrendsCategories().find((c) => c.category === category);
}

/** category（cardKey）に対応する、trends 描画を持つカード定義を返す（経年ページの委譲先） */
export function getTrendsCard(category: string): CardDefinition<unknown> | undefined {
  return CARD_REGISTRY.find((c) => c.trendsCategory === category && c.trends);
}


