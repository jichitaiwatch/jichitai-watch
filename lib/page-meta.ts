// lib/page-meta.ts
//
// 検索結果に出る見出し（title）と説明（meta description）に、まちの名前とそのページの主な数字を入れる
// （launch-backlog.md L-20 作業の順の1。2026-12-19 運営者了承）。
// - 数字は、そのページのカードが出しているものと同じデータ・同じ書き方で、データから自動で入れる。時点を必ず添える。
// - 評価の言葉は入れない。数字と時点だけ（20260808_decisions.md D-4/D-6）。順位は見出しに入れず、説明文で「全国順位つき」と書くだけ。
// - 最大会派の名前・議決の件数は入れない。首長の氏名は説明文だけ（2026-12-19 運営者）。
// - 欠けている数字は書かない（推定で埋めない・「未整備」とも書かない＝D-25）。数字が1つも無いときは呼び出し側が従来の文に戻す（null を返す）。
// - 文の型は用語辞書（i18n/glossary.json の pm-）にある。英語版も同じ型で、英語の氏名はローマ字だけ（漢字を meta に出さない）。
// - サーバー側でだけ使う（辞書全体を読むため）。

import { LOCALE } from "@/lib/locale";
import { t, tf } from "@/lib/i18n";
import { prefLabel } from "@/lib/place-names";
import { personNameParts } from "@/lib/person-names";
import { formatManUnit } from "@/lib/format-count";
import { formatManOku } from "@/lib/format-yen";
import { yenAmount } from "@/lib/format-units";
import { toFixedHalfUp } from "@/lib/format-decimal";
import { formatPeriodLabel, shouldSuppressComparison } from "@/lib/staleness";
import { seatsAsOf } from "@/lib/source-links";
import { giketsuMeta, giketsuYears } from "@/lib/giketsu";
import { CARD_REGISTRY, type IaTab } from "@/lib/card-registry";
import { PREF_CARD_REGISTRY } from "@/lib/pref-card-registry";
import type { MunicipalityConfig } from "@/lib/municipalities";
import type { PrefectureConfig } from "@/lib/prefectures";
import {
  getAgingRate,
  getChief,
  getFinanceOverview,
  getGikaiAssembly,
  getKaigoPremium,
  getKenzenkaSingleYear,
  getKodomoIryohi,
  getPopulationTimeseries,
  populationCurrentPeriodLabel,
  type ChiefRow,
  type FinanceOverviewRow,
  type GikaiTeiinRow,
  type PopulationTimeseriesRow,
} from "@/lib/metrics";
import {
  getAgingRateTrial,
  getChiefTrial,
  getFinanceOverviewTrial,
  getGikaiTeiinTrial,
  getKaigoPremiumTrial,
  getKenzenkaSingleYearTrial,
  getKodomoIryohiTrial,
  getPopulationTimeseriesTrial,
} from "@/lib/trial-datasets";
import {
  getPrefAgingRate,
  getPrefChief,
  getPrefFinanceOverview,
  getPrefGikaiAssembly,
  getPrefPopulationTimeseries,
  prefAgingRatePeriod,
} from "@/lib/pref-metrics";
import { getNursingCard, getPoliceCard } from "@/lib/pref-fact-cards";

/** 数字1つ（文字列）と、その時点（無ければ時点を書かない）。同じ時点の数字が続くときは、時点を最後に1回だけ書く */
export interface Fact {
  text: string;
  when?: string;
}

export interface PageFacts {
  /** 見出しに入れる数字 */
  title: Fact[];
  /** 説明文に入れる数字 */
  desc: Fact[];
  /** 説明文に「全国順位・類似団体平均つき」と書けるか（ページがその比較を出しているときだけ） */
  ranked?: boolean;
}

/** 数字を並べる。同じ時点の数字は「・」でつなぎ時点を1回だけ添え、時点の違うまとまりは「、」で区切る */
export function joinFacts(facts: Fact[]): string {
  const groups: { texts: string[]; when?: string }[] = [];
  for (const f of facts) {
    const last = groups[groups.length - 1];
    if (last && last.when === f.when) last.texts.push(f.text);
    else groups.push({ texts: [f.text], when: f.when });
  }
  return groups
    .map((g) => {
      const x = g.texts.join(t("ui-join"));
      // 英語の時点が文の頭の形（As of …）のときは、括弧の中なので小文字で始める
      const when = g.when && LOCALE === "en" ? g.when.replace(/^As of /, "as of ") : g.when;
      return when ? tf("pm-when", { x, when }) : x;
    })
    .join(t("pm-sep-group"));
}

/** 「{name}の{数字}」 */
export function factsOf(name: string, facts: Fact[]): string {
  return tf("pm-of", { name, facts: joinFacts(facts) });
}

/**
 * 時点の文字列から日付の部分だけを取り出す（「令和8年1月1日時点（住民基本台帳）」→「令和8年1月1日」、
 * 英語「As of 1 January 2026 (Basic Resident Registration)」→「1 January 2026」）。
 * 人口と高齢化率のように同じ日の数字を1つの時点にまとめるため。日付が見つからなければそのまま返す。
 */
function dateCore(label: string | undefined): string | undefined {
  if (!label) return undefined;
  const ja = /(令和|平成)\d+年\d+月\d+日/.exec(label);
  if (ja) return ja[0];
  const en = /\d{1,2} (January|February|March|April|May|June|July|August|September|October|November|December) \d{4}/.exec(label);
  return en ? en[0] : label;
}

/**
 * 決算の年度（データの「2024年度（令和6年度）」）を、日本語「令和6年度」・英語「FY2024」にする。
 * 日本語は画面の「令和6年度（2024）」の和暦だけ（時点の括弧の中に括弧が重ならないように）。
 */
function fiscalYearLabel(year: string | undefined): string | undefined {
  if (!year) return undefined;
  const wareki = /令和\d+年度/.exec(year);
  const seireki = /(\d{4})年度/.exec(year);
  if (!wareki || !seireki) return undefined;
  return LOCALE === "ja" ? wareki[0] : formatPeriodLabel(`${wareki[0]}（${seireki[1]}）`);
}

const people = (n: number) => tf("p-people", { n: formatManUnit(n) });

// ── 部品（市区町村・県で共通） ─────────────────────────────

function popFacts(row: Pick<PopulationTimeseriesRow, "r7_2025" | "r8_2026"> | null, when: string | undefined, withChange: boolean): Fact[] {
  if (!row) return [];
  const total = row.r8_2026.人口_計;
  const facts: Fact[] = [{ text: tf("pm-f-pop", { n: people(total) }), when }];
  const prior = row.r7_2025?.人口_計;
  if (withChange && typeof prior === "number") {
    const d = total - prior;
    const text = d === 0 ? t("pm-f-pop-same") : tf(d > 0 ? "pm-f-pop-up" : "pm-f-pop-down", { n: people(Math.abs(d)) });
    facts.push({ text, when });
  }
  return facts;
}

function agingFact(rate: number | undefined, when: string | undefined): Fact[] {
  return typeof rate === "number" ? [{ text: tf("pm-f-aging", { n: toFixedHalfUp(rate, 1) }), when }] : [];
}

function financeFacts(row: FinanceOverviewRow | null, debtService: number | null | undefined, withRevenue: boolean): Fact[] {
  if (!row) return [];
  const when = fiscalYearLabel(row.fiscalYear);
  const facts: Fact[] = [];
  if (withRevenue && row.revenue.total > 0) facts.push({ text: tf("pm-f-revenue", { v: formatManOku(row.revenue.total) }), when });
  if (row.expenditure.total > 0) facts.push({ text: tf("pm-f-expenditure", { v: formatManOku(row.expenditure.total) }), when });
  if (typeof debtService === "number") facts.push({ text: tf("pm-f-debt-service", { n: debtService.toLocaleString("ja-JP") }), when });
  return facts;
}

/** 首長（説明文だけに入れる）。英語版はローマ字の読みがある人だけ（読みの無い人は漢字を meta に出さず、書かない） */
function chiefFact(row: ChiefRow | null, office: string | undefined): Fact[] {
  if (!row || !office || !row.氏名) return [];
  const name = LOCALE === "ja" ? row.氏名 : personNameParts(row.area_code, row.氏名).romaji;
  if (!name) return [];
  return [{ text: tf("pm-f-chief", { office, name, n: `${row.回}` }) }];
}

function seatsFact(row: GikaiTeiinRow | null, periodLabel: string | undefined): Fact[] {
  if (!row || typeof row.議員定数 !== "number") return [];
  if (typeof row.現員数 === "number") {
    return [{ text: tf("pm-f-seats", { n: `${row.議員定数}`, m: `${row.現員数}` }), when: seatsAsOf(row.現員_時点) }];
  }
  return [{ text: tf("pm-f-seats-only", { n: `${row.議員定数}` }), when: periodLabel }];
}

// ── 市区町村 ─────────────────────────────────────────

const muniCard = (id: string) => CARD_REGISTRY.find((c) => c.id === id);

function muniPop(m: MunicipalityConfig) {
  return getPopulationTimeseries(m.areaCode) ?? getPopulationTimeseriesTrial(m.areaCode);
}

function muniMachi(m: MunicipalityConfig, withChange: boolean): Fact[] {
  const pop = muniPop(m);
  const aging = getAgingRate(m.areaCode) ?? getAgingRateTrial(m.areaCode);
  const popWhen = dateCore(pop?.meta.periodLabel);
  return [...popFacts(pop?.row ?? null, popWhen, withChange), ...agingFact(aging?.row.高齢化率, dateCore(aging?.meta.periodLabel))];
}

function muniChief(m: MunicipalityConfig): Fact[] {
  return chiefFact((getChief(m.areaCode) ?? getChiefTrial(m.areaCode))?.row ?? null, muniCard("m2-chief")?.titleOf?.(m));
}

function muniSeats(m: MunicipalityConfig): Fact[] {
  const d = getGikaiAssembly(m.areaCode) ?? getGikaiTeiinTrial(m.areaCode);
  return seatsFact(d?.row ?? null, d?.meta.periodLabel);
}

function muniCare(m: MunicipalityConfig): Fact[] {
  const d = getKaigoPremium(m.areaCode) ?? getKaigoPremiumTrial(m);
  if (!d) return [];
  // 「第9期」「9th period」だけ（カードの見出しの時点「第9期（2024〜2026年度）」の前半。時点の括弧の中に括弧が重ならないように）
  const period = d.meta.periodLabel;
  const short = period?.replace(/（.*$/, "").replace(/\s*\(.*$/, "");
  // 広域連合が保険者のとき：日本語は保険者の名前、英語は広域連合の訳語を添える（保険者名の漢字を meta に出さない）
  const shared = d.row.市区町村名 !== m.cityName;
  const insurer = LOCALE === "ja" ? d.row.市区町村名 : t("area-wide-area-union").toLowerCase();
  const when = short && shared ? tf("pm-when-insurer", { when: short, insurer }) : short;
  return [{ text: tf("pm-f-care", { n: yenAmount(d.row.第9期月額基準保険料_円) }), when }];
}

function muniChild(m: MunicipalityConfig): Fact[] {
  const d = getKodomoIryohi(m.areaCode) ?? getKodomoIryohiTrial(m.areaCode);
  if (!d) return [];
  const age = (s: string | null | undefined) => (s ? /^(\d+)歳年度末$/.exec(s)?.[1] : undefined);
  const o = age(d.row.対象年齢_通院);
  const i = age(d.row.対象年齢_入院);
  if (!o || !i) return [];
  const text = o === i ? tf("pm-f-child", { n: o }) : tf("pm-f-child-split", { o, i });
  return [{ text, when: dateCore(d.meta.periodLabel) }];
}

/** 4入口のページの数字 */
export function muniTabFacts(tab: IaTab, m: MunicipalityConfig): PageFacts {
  if (tab === "machi") {
    const pop = muniPop(m);
    const card = muniCard("m1-population");
    // 全国順位・類似団体平均は人口のカードの比較値で確かめる（古くなって比較を止めているときは書かない）
    const ranked = !!pop?.row.r8_2026.comparison?.人口_計 && !!card && !shouldSuppressComparison(pop.meta.fetchedAt, card.updateFrequency);
    return { title: muniMachi(m, false), desc: muniMachi(m, true), ranked };
  }
  if (tab === "gyosei") {
    const fin = (getFinanceOverview(m.areaCode) ?? getFinanceOverviewTrial(m.areaCode))?.row ?? null;
    const kz = (getKenzenkaSingleYear(m.areaCode) ?? getKenzenkaSingleYearTrial(m.areaCode))?.row;
    // 「-」（該当なし）の団体は比率の数字が無いので書かない
    const debt = kz && kz.ratio_source_tokens?.実質公債費比率 !== "-" ? kz.実質公債費比率 : null;
    return { title: financeFacts(fin, debt, false), desc: [...financeFacts(fin, debt, true), ...muniChief(m)] };
  }
  if (tab === "gikai") {
    const seats = muniSeats(m);
    return { title: seats, desc: seats };
  }
  const kurashi = [...muniCare(m), ...muniChild(m)];
  return { title: kurashi, desc: kurashi };
}

/** 入口のページの数字（政令市の区は「まちのすがた」の数字だけ） */
export function muniEntranceFacts(m: MunicipalityConfig): { pop: string | null; desc: Fact[] } {
  const pop = muniPop(m);
  const machi = muniMachi(m, false);
  const desc = m.kind === "ward" ? machi : [...machi, ...muniChief(m), ...muniSeats(m), ...muniCare(m)];
  return { pop: pop ? people(pop.row.r8_2026.人口_計) : null, desc };
}

// ── 県（県庁のページ） ───────────────────────────────────

const prefCard = (id: string) => PREF_CARD_REGISTRY.find((c) => c.id === id);

function prefMachi(p: PrefectureConfig, withChange: boolean): Fact[] {
  const pop = getPrefPopulationTimeseries(p.prefectureName);
  const aging = getPrefAgingRate(p.prefectureName);
  return [
    ...popFacts(pop?.row ?? null, dateCore(populationCurrentPeriodLabel()), withChange),
    ...agingFact(aging?.row.高齢化率, dateCore(formatPeriodLabel(prefAgingRatePeriod()))),
  ];
}

function prefChief(p: PrefectureConfig): Fact[] {
  return chiefFact(getPrefChief(p.prefCode)?.row ?? null, prefCard("m2-chief")?.titleOf?.(p));
}

function prefSeats(p: PrefectureConfig): Fact[] {
  const d = getPrefGikaiAssembly(p.prefCode);
  return seatsFact(d?.row ?? null, d?.meta.periodLabel);
}

export function prefTabFacts(tab: IaTab, p: PrefectureConfig): PageFacts {
  if (tab === "machi") return { title: prefMachi(p, false), desc: prefMachi(p, true) };
  if (tab === "gyosei") {
    const fin = getPrefFinanceOverview(p.prefCode)?.row ?? null;
    return { title: financeFacts(fin, null, false), desc: [...financeFacts(fin, null, true), ...prefChief(p)] };
  }
  if (tab === "gikai") {
    const seats = prefSeats(p);
    return { title: seats, desc: seats };
  }
  // くらし：看護師数と警察官数（入口の要約と同じ。カードの時点を添える）
  const items = [
    getNursingCard(p.prefCode)?.row.items.find((i) => i.labelId === "pl-nurses"),
    getPoliceCard(p.prefCode)?.row.items.find((i) => i.labelId === "pl-police"),
  ].filter((x) => x !== undefined);
  const facts = items.map((i) => ({ text: tf("pm-f-labeled", { label: t(i.labelId), v: people(i.value) }), when: i.when }));
  return { title: facts, desc: facts };
}

export function prefEntranceFacts(p: PrefectureConfig): { pop: string | null; desc: Fact[] } {
  const pop = getPrefPopulationTimeseries(p.prefectureName);
  return {
    pop: pop ? people(pop.row.r8_2026.人口_計) : null,
    desc: [...prefMachi(p, false), ...prefChief(p), ...prefSeats(p)],
  };
}

// ── 見出しと説明の組み立て ────────────────────────────────

/** 4入口のページ。数字が1つも無ければ null（呼び出し側が従来の文に戻す） */
export function tabTitleAndDescription(
  name: string,
  facts: PageFacts,
  cardTitles: string[],
): { title: string; description: string } | null {
  if (facts.title.length === 0 && facts.desc.length === 0) return null;
  const title = facts.title.length > 0 ? factsOf(name, facts.title) : null;
  const desc = facts.desc.length > 0 ? factsOf(name, facts.desc) : null;
  if (!title || !desc) return null;
  const cards = cardTitles.join(t("ui-join"));
  return { title, description: tf(facts.ranked ? "pm-d-tab-ranked" : "pm-d-tab", { facts: desc, cards }) };
}

/** 入口のページ（まち・県庁） */
export function entranceTitleAndDescription(
  name: string,
  facts: { pop: string | null; desc: Fact[] },
): { title: string; description: string } | null {
  if (!facts.pop || facts.desc.length === 0) return null;
  return {
    title: tf("pm-t-entrance", { name, pop: facts.pop }),
    description: tf("pm-d-entrance", { facts: factsOf(name, facts.desc) }),
  };
}

/** 会期の数（英語は1のとき単数） */
function sessionsLabel(n: number): string {
  return n === 1 ? t("pm-one-session") : tf("gk-n-sessions", { n: `${n}` });
}

/**
 * 議決のページ名の主語と賛否の単位（docs/search-visibility-plan-20261221.md 案C）。
 * 検索で打たれる「〇〇市議会」の形にし、賛否のある議会は「議員別の賛否」「会派別の賛否」を添える（画面にあるものだけ）。
 */
function giketsuVotes(areaCode: string): string | null {
  const meta = giketsuMeta(areaCode);
  if (!meta || meta.resultOnly) return null;
  return t(meta.groupLevel ? "pm-votes-group" : "pm-votes-member");
}

function giketsuTitle(name: string, areaCode: string, years: string, sessions: string): string {
  const assembly = tf("gk-assembly", { name });
  const votes = giketsuVotes(areaCode);
  if (!votes) return tf("pm-t-gk", { name: assembly, years, sessions });
  return tf("pm-t-gk-votes", { name: assembly, votes, years, sessions });
}

/** 議決の一覧：年の範囲と会期の数（件数は議会ごとに意味が違うので入れない） */
export function giketsuIndexMeta(name: string, areaCode: string): { title: string; description: string } | null {
  const years = giketsuYears(areaCode);
  if (years.length === 0) return null;
  const from = Math.min(...years.map((y) => y.year));
  const to = Math.max(...years.map((y) => y.year));
  const range = from === to ? tf("gk-year-label", { year: `${from}` }) : tf("pm-years", { from: `${from}`, to: `${to}` });
  const sessions = sessionsLabel(years.reduce((s, y) => s + y.sessions, 0));
  return {
    // 1年分だけの議会は、年のページ（{年}・{n}会期）と同じ見出しにならないよう、会期の数を書かない
    title: from === to ? tf("gk-year-h1", { name, year: `${from}` }) : giketsuTitle(name, areaCode, range, sessions),
    description: giketsuVotes(areaCode)
      ? tf("pm-d-gk-index-votes", { name: tf("gk-assembly", { name }), votes: giketsuVotes(areaCode)!, years: range, sessions })
      : tf("pm-d-gk-index", { name, years: range, sessions }),
  };
}

/** 議決の年のページ：その年の会期の数 */
export function giketsuYearMeta(name: string, areaCode: string, year: number): { title: string; description: string } | null {
  const y = giketsuYears(areaCode).find((x) => x.year === year);
  if (!y) return null;
  const sessions = sessionsLabel(y.sessions);
  return {
    title: giketsuTitle(name, areaCode, tf("gk-year-label", { year: `${year}` }), sessions),
    description: giketsuVotes(areaCode)
      ? tf("pm-d-gk-year-votes", { name: tf("gk-assembly", { name }), votes: giketsuVotes(areaCode)!, year: `${year}`, sessions })
      : tf("pm-d-gk-year", { name, year: `${year}`, sessions }),
  };
}

/**
 * 経年のページの見出しと説明（docs/search-visibility-plan-20261221.md §8）。
 * items＝そのページに実際に出ているグラフの見出し（複数グラフの推移のページ）。カード1枚の推移は source（出典の名前）を説明に入れる。
 * 年の範囲は入れない（ページにより年・年度・期と単位が違い、機械で同じ形にそろえられないため）。
 */
export function trendsMeta(name: string, card: string, items: string[], source?: string): { title: string; description: string } {
  const list = [...new Set(items)].filter((x) => x && x !== card);
  if (list.length > 0) {
    // 見出しの中に「・」があるので、見出しどうしは「、」で区切る。日本語は見出しに3つ・説明文に8つまで（残りは「など」）。
    // 英語は項目名が長く、前の形でも長さは足りていたので、見出しに項目を入れず、説明文も3つまで
    const upTo = (n: number) => list.slice(0, n).join(t("pm-sep-group")) + (list.length > n ? t("pm-etc") : "");
    const en = LOCALE === "en";
    return {
      title: en ? tf("pm-t-trends", { name, card }) : tf("pm-t-trends-items", { name, card, items: upTo(3) }),
      description: tf("pm-d-trends-items", { name, items: upTo(en ? 3 : 8) }),
    };
  }
  return {
    title: tf("pm-t-trends", { name, card }),
    description: source ? tf("pm-d-trends-src", { name, card, source }) : tf("p-desc-trends", { name, card }),
  };
}

/** 県のページ（市町村の一覧） */
export function regionMeta(p: PrefectureConfig, muniCount: number): { title: string; description: string } {
  const pref = prefLabel(p.prefectureName);
  const n = `${muniCount}`;
  return { title: tf("pm-t-region", { pref, n }), description: tf("pm-d-region", { pref, n }) };
}

/** トップ */
export function homeMeta(region: string, muniCount: number, prefCount: number): { title: string; description: string } {
  return {
    title: tf("pm-t-home", { region, n: `${muniCount}` }),
    description: tf("pm-d-home", { region, n: `${muniCount}`, k: `${prefCount}` }),
  };
}

