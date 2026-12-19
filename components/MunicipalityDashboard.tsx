import { t, tf } from "@/lib/i18n";
import Link from "@/components/SiteLink";
import { Arrow } from "@/components/ui/Parts";
import { MetricCard } from "./MetricCard";
import type { BreadcrumbItem } from "./Breadcrumb";
import { GovPageHead, type GovTabLink } from "./GovPageHead";
import type { MunicipalityConfig } from "@/lib/municipalities";
import { isStale, shouldSuppressComparison } from "@/lib/staleness";
import { pickSourceUrl } from "@/lib/metrics";
import { multiCompareHref } from "@/lib/compare";
import { findUnderReview } from "@/lib/under-review";
import { TAB_TREND_KEYS, type TabTrendKey } from "@/lib/tab-trends";
import { groupBySection } from "@/lib/tab-sections";
import { hasTabTrend } from "@/lib/gyosei-trend";
import {
  cardsForTab,
  entranceTabsFor,
  resolveSourceLabel as defaultResolveSourceLabel,
  type IaTab,
  type CardDefinition,
} from "@/lib/card-registry";

interface MunicipalityDashboardProps<E = MunicipalityConfig> {
  municipality: E;
  tab: IaTab;
  tabLabel: string;
  cardsForTabFn?: (tab: IaTab) => CardDefinition<unknown, E>[];
  resolveSourceLabelFn?: (def: CardDefinition<unknown, E>, entity: E) => string;
  displayName?: string;
  backHref?: string;
  identityColor?: string;
  /** パンくず（ui-vi §2.5）。呼び出し側が団体種別（県庁／市区町村）に応じて組み立てて渡す。 */
  breadcrumb?: BreadcrumbItem[];
  /** 4つのタブの列（県のページで渡す。未指定＝市区町村の入口の下のタブ） */
  tabs?: GovTabLink[];
  /** 名前の横のボタンの行き先と文言（未指定＝県のページ・「市町村を変更」） */
  changeHref?: string;
  changeLabel?: string;
  /** 推移ページへの導線（県庁ページ用。市区町村は系列の有無から自動で決める） */
  trendHref?: string;
}

function DataPlaceholder({ label }: { label: string }) {
  return (
    <div className="ui-empty">
      <b>{t("val-data-not-available")}</b>
      <span>{tf("p-db-preparing", { label })}</span>
    </div>
  );
}

// 団体コード：市区町村＝areaCode（6桁）、県＝prefCode（2桁）。「確認中」の一覧（lib/under-review.ts）の照合に使う。
function areaCodeOf(entity: unknown): string | undefined {
  const e = entity as { areaCode?: string; prefCode?: string };
  return e.areaCode ?? e.prefCode;
}

export function MunicipalityDashboard<E = MunicipalityConfig>({
  municipality,
  tab,
  tabLabel,
  cardsForTabFn,
  resolveSourceLabelFn,
  displayName,
  backHref,
  identityColor,
  breadcrumb,
  trendHref,
  tabs,
  changeHref,
  changeLabel,
}: MunicipalityDashboardProps<E>) {
  const resolveCards =
    cardsForTabFn ?? (cardsForTab as unknown as (tab: IaTab) => CardDefinition<unknown, E>[]);
  const resolveLabel =
    resolveSourceLabelFn ??
    (defaultResolveSourceLabel as unknown as (def: CardDefinition<unknown, E>, entity: E) => string);
  // 政令市の区（試作）：「まちのすがた」は市と同じカードを並べ、区の値が無いカードは市区町村と同じ「データ未整備」（D-25）。
  // それ以外のタブ（行政・議会・くらし）は市の単位の情報なので、区の値があるカードだけを載せる（無ければタブ自体を出さない）
  const isWard = (municipality as unknown as MunicipalityConfig).kind === "ward";
  const cards =
    isWard && tab !== "machi"
      ? resolveCards(tab).filter((d) => d.resolve(municipality) !== null)
      : resolveCards(tab);

  // 市区町村版の既存挙動フォールバック。都道府県呼び出しは displayName・backHref を
  // 必ず明示的に渡すため、この cast の中身（cityName/prefSlug/slug）が実行時に参照されるのは
  // 市区町村パス（既存呼び出し）のみ。trendsCategory は都道府県カードに一つも設定されない
  // （V1に経年画面なし）ため、経年リンク分岐も pref 呼び出しでは発火しない。
  const muni = municipality as unknown as MunicipalityConfig;
  const resolvedDisplayName = displayName ?? muni.label;
  const resolvedBackHref = backHref ?? `/${muni.prefSlug}/${muni.slug}`;
  // 「まちを並べて見る」の入口（市町村だけ。県・政令市の区は null）。2026-12-19 運営者の指示
  const compareHref = multiCompareHref(areaCodeOf(municipality));

  // 区の注記（運営者裁定 2026-10-17）。順位＝区の値を全国の市区町村の値と並べたときの位置、類似団体平均＝親の市の区分
  const wardParent = isWard ? (muni.parentLabel ?? "") : "";
  const wardNote = tf("p-db-ward-note", { city: wardParent });

  // タブ単位の推移ページ（B方式）への導線。市区町村の入口だけ・系列のあるタブだけ（県庁・区には出さない）
  const tabTrendHref = trendHref ??
    (displayName === undefined && !isWard && (TAB_TREND_KEYS as readonly string[]).includes(tab) &&
    hasTabTrend(tab as TabTrendKey, muni)
      ? `/${muni.prefSlug}/${muni.slug}/trends/${tab}`
      : null);

  const renderCard = (def: CardDefinition<unknown, E>, wide: boolean) => {
    const data = def.resolve(municipality);
    // 値の無い比較のカードは出さない（もとのカードが「データ未整備」を出している）
    if (!data && def.hideWhenEmpty) return null;
    const source = resolveLabel(def, municipality);
    // A-5：比較値・経年集計の表示停止判定（A-4のisStaleより厳しい閾値）。
    const suppressComparison = data ? shouldSuppressComparison(data.meta.fetchedAt, def.updateFrequency) : false;
    const trendKey = def.trendsCategory ?? def.trendsLink;
    return (
      <MetricCard
        key={def.id}
        title={def.titleOf ? def.titleOf(municipality) : def.title}
        mark={def.mark}
        wide={wide}
        pick={Boolean(data && def.pick)}
        trendHref={data && trendKey && !isWard && displayName === undefined ? `/${muni.prefSlug}/${muni.slug}/trends/${trendKey}` : undefined}
        updateFrequency={def.updateFrequency}
        source={source}
        // 出典はリンクにする（運営者裁定⑧）。getter が URL を入れていないときは系譜の最後の出典（最新年）から取る
        sourceUrl={data ? (data.meta.sourceUrl ?? pickSourceUrl(data.meta.sources?.[data.meta.sources.length - 1])) : undefined}
        sourceLinks={data?.meta.links}
        updatedDate={data ? data.meta.updated : "-"}
        periodLabel={data ? (def.periodOf ? def.periodOf(data) : data.meta.periodLabel) : undefined}
        fetchedDate={data?.meta.fetchedAt}
        stale={data ? isStale(data.meta.fetchedAt, def.updateFrequency) : false}
        underReview={findUnderReview(def.id, areaCodeOf(municipality))}
        // 加工した旨（I3）：注記が自治体Watchによる整理・算出を述べているカードだけ
        processed={Boolean(data && def.note && /自治体Watch|Jichitai Watch/.test(def.note))}
        note={data ? (isWard ? [def.note, wardNote].filter(Boolean).join(" ") : def.note) : undefined}
        details={data && def.renderDetails ? def.renderDetails(data, municipality, suppressComparison) : undefined}
      >
        {data ? def.renderVisualization(data, municipality, suppressComparison) : <DataPlaceholder label={def.title} />}
      </MetricCard>
    );
  };
  const sections = groupBySection(tab, cards.filter((d) => !d.hideWhenEmpty || d.resolve(municipality) !== null));

  return (
    <main id="main" tabIndex={-1} className={`ui focus:outline-none${identityColor ? " gov-pref" : ""}`}>
      <div className="ui-wrap">
        <GovPageHead
          breadcrumb={breadcrumb ?? []}
          name={resolvedDisplayName}
          nameSuffix={tabLabel}
          changeHref={changeHref ?? `/${muni.prefSlug}/`}
          changeLabel={changeLabel ?? t("gv-change-muni")}
          tabs={tabs ?? entranceTabsFor(muni).map((x) => ({ tab: x.tab, label: x.label, href: `${resolvedBackHref}/${x.tab}` }))}
          currentTab={tab}
          compare={compareHref && displayName === undefined ? { href: compareHref, label: t("mc-title") } : undefined}
        />
        {/* スマホだけ：節へ移るボタン（UIプロトタイプ） */}
        {sections.filter((s) => s.id).length > 1 && (
          <nav className="ui-jump" aria-label={t("ui-aria-sections")}>
            {sections.map((sec, i) => sec.id && <a key={sec.id} href={`#sec-${i}`}>{t(sec.id)} ↓</a>)}
          </nav>
        )}
        {cards.length === 0 && <p className="ui-empty" style={{ marginTop: 30 }}>{t("db-tab-empty")}</p>}
        {sections.map((sec, i) => (
          <section key={sec.id ?? "rest"} aria-labelledby={sec.id ? `sec-${i}` : undefined}>
            {sec.id && (
              <div className="ui-sub">
                <h2 id={`sec-${i}`}>
                  <span className="ui-no">{String(i + 1).padStart(2, "0")}</span>{" "}
                  {t(sec.id)}
                </h2>
                {i === 0 && tabTrendHref && (
                  <Link href={tabTrendHref} data-count="trend" className="ui-more">
                    {t("db-trend-all")}
                    <Arrow />
                  </Link>
                )}
              </div>
            )}
            <div className="ui-cards">
              {sec.cells.map((cell) =>
                cell.cards.length > 1 ? (
                  <div key={cell.cards[0].id} className={`ui-stack${cell.wide ? " ui-wide" : ""}`}>{cell.cards.map((d) => renderCard(d, false))}</div>
                ) : (
                  renderCard(cell.cards[0], cell.wide)
                ),
              )}
            </div>
          </section>
        ))}
      </div>
    </main>
  );
}
