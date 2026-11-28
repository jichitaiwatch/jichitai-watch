import type { Metadata } from "next";
import { Breadcrumb } from "@/components/Breadcrumb";
import Link from "@/components/SiteLink";
import { notFound } from "next/navigation";
import { MUNICIPALITIES, getMunicipalityBySlug } from "@/lib/municipalities";
import { getTrendsCard, getTrendsCategory, listTrendsCategories } from "@/lib/card-registry";
import { shouldSuppressComparison } from "@/lib/staleness";
import { SITE_NAME, govPath, pageMeta, pageTitleIn } from "@/lib/site";
import { t, tf } from "@/lib/i18n";
import { TabTrendChart } from "@/components/TabTrendChart";
import { TAB_TREND_KEYS, buildTabTrend, type TabTrendKey } from "@/lib/tab-trends";
import { gyoseiTrendSections, hasTabTrend } from "@/lib/gyosei-trend";
import { PREF_TAB_TREND_KEYS, buildPrefTabTrend, type PrefTabTrendKey } from "@/lib/pref-tab-trends";
import { PREFECTURES, getPrefectureByGovSlug } from "@/lib/prefectures";
import { prefLabel } from "@/lib/place-names";
import { ENTRANCE_TABS } from "@/lib/card-registry";

const isPrefTabTrend = (c: string): c is PrefTabTrendKey => (PREF_TAB_TREND_KEYS as readonly string[]).includes(c);
const isTabTrend = (c: string): c is TabTrendKey => (TAB_TREND_KEYS as readonly string[]).includes(c);

type PageParams = { pref: string; gov: string; category: string };

/**
 * 経年画面のURLは市町村ページ直下にネスト（ui-vi-handoff §5.3・[tab] 配下ではない）。
 * 生成対象＝(全市区町村 × trendsCategory 設定済みカテゴリ)。カテゴリ一覧・描画は
 * card-registry が唯一の源（§5.6.3・§0.8.3）。cardKey ごとの chart/出典/note/lead は
 * カード定義の trends（getTrendsCard）に集約し、本ページは分岐を持たず委譲する（#11.1 直書き負債の解消）。
 * 経年は市区町村専用（県V1に経年画面なし）。gov には県庁スラッグを含めない。output:'export'（D-10）。
 */
export function generateStaticParams() {
  const cats = listTrendsCategories();
  // 県庁ページのくらしの推移（L-18）。系列のある県だけ
  const prefParams = PREFECTURES.flatMap((p) => PREF_TAB_TREND_KEYS.filter((k) => buildPrefTabTrend(k, p.prefCode)).map((k) => ({ pref: p.prefSlug, gov: p.govSlug, category: k })));
  return [...prefParams, ...MUNICIPALITIES.flatMap((m) => [
    // 描画できない（その県・団体に系列が無い）カテゴリは作らない。作ると notFound のエラー画面が出力に残る（L-18）
    ...cats
      .filter((c) => getTrendsCard(c.category)?.trends?.render(m))
      .map((c) => ({ pref: m.prefSlug, gov: m.slug, category: c.category })),
    // タブ単位の推移（B方式）。系列のある団体だけ
    ...TAB_TREND_KEYS.filter((k) => hasTabTrend(k, m)).map((k) => ({ pref: m.prefSlug, gov: m.slug, category: k })),
  ])];
}

export const dynamicParams = false;

export async function generateMetadata({
  params,
}: {
  params: Promise<PageParams>;
}): Promise<Metadata> {
  const { pref, gov, category } = await params;
  const municipality = getMunicipalityBySlug(gov, pref);
  const prefecture = getPrefectureByGovSlug(gov);
  if (!municipality && prefecture && prefecture.prefSlug === pref && isPrefTabTrend(category)) {
    const tabLabel = ENTRANCE_TABS.find((et) => et.tab === category)?.label ?? "";
    const name = prefLabel(prefecture.prefectureName);
    return pageMeta({
      title: pageTitleIn(tf("p-trends", { card: tabLabel }), name),
      description: tf("p-desc-trends", { name, card: tabLabel }),
      path: `${govPath(prefecture.prefSlug, prefecture.govSlug)}/trends/${category}`,
    });
  }
  if (municipality && isTabTrend(category)) {
    const tabLabel = ENTRANCE_TABS.find((et) => et.tab === category)?.label ?? "";
    return pageMeta({
      title: pageTitleIn(tf("p-trends", { card: tabLabel }), municipality.label),
      description: tf("p-desc-trends", { name: municipality.label, card: tabLabel }),
      path: `${govPath(municipality.prefSlug, municipality.slug)}/trends/${category}`,
    });
  }
  const cat = getTrendsCategory(category);
  if (!municipality || !cat) return { title: SITE_NAME }; // dynamicParams=false のため到達しない
  return pageMeta({
    title: pageTitleIn(tf("p-trends", { card: cat.cardTitle }), municipality.label),
    description: tf("p-desc-trends", { name: municipality.label, card: cat.cardTitle }),
    path: `${govPath(municipality.prefSlug, municipality.slug)}/trends/${category}`,
  });
}

export default async function TrendsPage({
  params,
}: {
  params: Promise<PageParams>;
}) {
  const { pref, gov, category } = await params;
  const municipality = getMunicipalityBySlug(gov, pref);
  const prefecture = getPrefectureByGovSlug(gov);
  if (!municipality && prefecture && prefecture.prefSlug === pref && isPrefTabTrend(category)) return <TabTrendView prefecture={prefecture} tab={category} />;
  if (municipality && category === "gyosei") return <GyoseiTrendView municipality={municipality} />;
  if (municipality && isTabTrend(category)) return <TabTrendView municipality={municipality} tab={category} />;
  const cat = getTrendsCategory(category);
  const card = getTrendsCard(category);
  if (!municipality || !cat || !card || !card.trends) {
    notFound();
  }

  // 呼び出しをまたぐネスト参照の narrowing 解除を避けるため、確定した trends を局所へ捕捉
  const trends = card.trends;
  const rendered = trends.render(municipality);
  if (!rendered) {
    notFound();
  }

  // A-5：経年集計の表示停止判定（gate4-staleness-correction-spec.md A-5「経年集計の表示を停止」）。
  // 単年カードのresolve()と同じmeta.fetchedAt・updateFrequencyを流用し、単年画面（A-4/A-5）と
  // 判定基準を揃える。停止時も出典・データ更新日は表示を続ける（停止するのはチャートのみ）。
  const cardData = card.resolve(municipality);
  const suppressTrends = cardData
    ? shouldSuppressComparison(cardData.meta.fetchedAt, card.updateFrequency)
    : false;

  return (
    <main id="main" tabIndex={-1} className="focus:outline-none min-h-screen bg-stone-100 px-3 py-6 sm:px-8 sm:py-10 type-large">
      <div className="mx-auto max-w-5xl">
        {/* パンくず（§0.8.4）: 日本＞県＞市＞入口名＞カテゴリ名 */}
        {/* 各段リンク（ui-vi §2.5・C-2 N-3：従来は文字のみで <a> 0件） */}
        <Breadcrumb
          items={[
            { label: t("crumb-japan"), href: "/" },
            { label: municipality.prefectureLabel, href: `/${municipality.prefSlug}` },
            { label: municipality.label, href: `/${municipality.prefSlug}/${municipality.slug}` },
            { label: cat.tabLabel, href: `/${municipality.prefSlug}/${municipality.slug}/${cat.tab}` },
            { label: tf("p-trends", { card: cat.cardTitle }) },
          ]}
        />

        {/* 戻り先＝当該入口の情報画面（§0.8.4） */}
        <Link
          href={`/${municipality.prefSlug}/${municipality.slug}/${cat.tab}`}
          className="mt-1 inline-block py-1.5 fs-back text-teal-700 hover:underline"
        >
          {tf("p-back-to-tab", { tab: cat.tabLabel })}
        </Link>

        <h1 className="mt-2 text-xl font-bold text-teal-950 sm:text-2xl">
          {tf("p-trends-h1", { city: municipality.label, card: cat.cardTitle })}
        </h1>
        <p className="mt-1 fs-label text-stone-600">{trends.lead}</p>

        <section className="mt-5 overflow-hidden rounded-xl border border-teal-900/10 bg-white p-3 shadow-sm sm:p-6">
          {suppressTrends ? (
            <p className="fs-label text-stone-600">
              {t("tr-suppressed")}
            </p>
          ) : (
            rendered.chart
          )}
        </section>

        <footer className="mt-3 fs-note text-stone-600">
          {t("frame-source")}{" "}
          {rendered.sourceUrl ? (
            <a
              href={rendered.sourceUrl}
              target="_blank"
              rel="noreferrer"
              className="underline decoration-dotted underline-offset-2 hover:text-teal-800"
            >
              {trends.sourceLabel}
            </a>
          ) : (
            trends.sourceLabel
          )}
          <span aria-hidden className="mx-2 text-stone-300">
            {t("ui-dot-sep")}
          </span>
          {t("frame-updated")}{rendered.updated}
          <span aria-hidden className="mx-2 text-stone-300">
            {t("ui-dot-sep")}
          </span>
          {trends.note}
        </footer>
      </div>
    </main>
  );
}

/** タブ単位の推移ページ（B方式）。節ごとに折れ線グラフ。出典・更新日・注記はページ下部にまとめる */
function TabTrendView({ municipality, prefecture, tab }: { municipality?: NonNullable<ReturnType<typeof getMunicipalityBySlug>>; prefecture?: NonNullable<ReturnType<typeof getPrefectureByGovSlug>>; tab: TabTrendKey }) {
  // 県庁ページのくらし（L-18）は系列を県のデータから、市町村は市町村のデータから組み立てる。見た目は同じ
  const page = prefecture ? (isPrefTabTrend(tab) ? buildPrefTabTrend(tab, prefecture.prefCode) : null) : municipality && tab !== "gyosei" ? buildTabTrend(tab, municipality) : null;
  if (!page || (!municipality && !prefecture)) notFound();
  const tabLabel = ENTRANCE_TABS.find((et) => et.tab === tab)?.label ?? "";
  const subjectName = prefecture ? prefLabel(prefecture.prefectureName) : municipality!.label;
  const tabHref = prefecture ? `/${prefecture.prefSlug}/${prefecture.govSlug}/${tab}` : `/${municipality!.prefSlug}/${municipality!.slug}/${tab}`;
  const crumbs = prefecture
    ? [
        { label: t("crumb-japan"), href: "/" },
        { label: subjectName, href: `/${prefecture.prefSlug}` },
        { label: tf("p-pref-gov", { pref: subjectName }), href: `/${prefecture.prefSlug}/${prefecture.govSlug}` },
      ]
    : [
        { label: t("crumb-japan"), href: "/" },
        { label: municipality!.prefectureLabel, href: `/${municipality!.prefSlug}` },
        { label: municipality!.label, href: `/${municipality!.prefSlug}/${municipality!.slug}` },
      ];
  const noteIds = [...new Set(page.sections.flatMap((s) => s.noteIds)), "tn-nodata-years"];
  return (
    <main id="main" tabIndex={-1} className={`focus:outline-none min-h-screen bg-stone-100 px-3 py-6 sm:px-8 sm:py-10 type-large${prefecture ? " gov-pref" : ""}`}>
      <div className="mx-auto max-w-5xl">
        <Breadcrumb
          items={[
            ...crumbs,
            { label: tabLabel, href: tabHref },
            { label: tf("p-trends", { card: tabLabel }) },
          ]}
        />
        <Link href={tabHref} className="mt-1 inline-block py-1.5 fs-back text-teal-700 hover:underline">
          {tf("p-back-to-tab", { tab: tabLabel })}
        </Link>
        <h1 className="mt-2 text-xl font-bold text-teal-950 sm:text-2xl">
          {tf("p-trends-h1", { city: subjectName, card: tabLabel })}
        </h1>
        <p className="mt-1 fs-label text-stone-600">{t(page.leadId)}</p>
        <div className="mt-5 flex flex-col gap-4">
          {page.sections.map((s) => (
            <section key={s.id} className="overflow-hidden rounded-xl border border-teal-900/10 bg-white p-3 shadow-sm sm:p-6">
              <TabTrendChart
                {...s.chart}
                unitNote={tf("p-unit-note", { u: s.chart.unit.trim() })}
                yearPattern={t(s.yearPatternId ?? page.yearPatternId)}
                noData={t("val-no-data")}
                yearHeader={t({ "p-fy": "col-fiscal-year", "p-kaigo-term": "col-term" }[s.yearPatternId ?? page.yearPatternId] ?? "col-year")}
                graphLabel={tf("p-kz-graph", { label: s.chart.title })}
                scrollLabel={tf("p-scroll-region", { label: tf("p-kz-graph", { label: s.chart.title }) })}
              />
            </section>
          ))}
        </div>
        <footer className="mt-3 flex flex-col gap-1 fs-note text-stone-600">
          <p>
            {t("frame-source")} {page.sourceIds.map((id) => t(id)).join(t("ui-dot-sep"))}
            {page.updated && (
              <>
                <span aria-hidden className="mx-2 text-stone-300">{t("ui-dot-sep")}</span>
                {t("frame-updated")}{page.updated}
              </>
            )}
          </p>
          {noteIds.map((id) => (
            <p key={id}>{t(id)}</p>
          ))}
        </footer>
      </div>
    </main>
  );
}

/** 行政のすがたの推移（他のタブと同じタブ単位の1ページ）。既存のカード別の経年グラフを節として並べる */
function GyoseiTrendView({ municipality }: { municipality: NonNullable<ReturnType<typeof getMunicipalityBySlug>> }) {
  const sections = gyoseiTrendSections(municipality);
  if (sections.length === 0) notFound();
  const tabLabel = ENTRANCE_TABS.find((et) => et.tab === "gyosei")?.label ?? "";
  const tabHref = `/${municipality.prefSlug}/${municipality.slug}/gyosei`;
  return (
    <main id="main" tabIndex={-1} className="focus:outline-none min-h-screen bg-stone-100 px-3 py-6 sm:px-8 sm:py-10 type-large">
      <div className="mx-auto max-w-5xl">
        <Breadcrumb
          items={[
            { label: t("crumb-japan"), href: "/" },
            { label: municipality.prefectureLabel, href: `/${municipality.prefSlug}` },
            { label: municipality.label, href: `/${municipality.prefSlug}/${municipality.slug}` },
            { label: tabLabel, href: tabHref },
            { label: tf("p-trends", { card: tabLabel }) },
          ]}
        />
        <Link href={tabHref} className="mt-1 inline-block py-1.5 fs-back text-teal-700 hover:underline">
          {tf("p-back-to-tab", { tab: tabLabel })}
        </Link>
        <h1 className="mt-2 text-xl font-bold text-teal-950 sm:text-2xl">
          {tf("p-trends-h1", { city: municipality.label, card: tabLabel })}
        </h1>
        <p className="mt-1 fs-label text-stone-600">{t("tr-lead-gyosei")}</p>
        <div className="mt-5 flex flex-col gap-4">
          {sections.map((s) => (
            <section key={s.category} className="overflow-hidden rounded-xl border border-teal-900/10 bg-white p-3 shadow-sm sm:p-6">
              <h2 className="text-base font-bold text-teal-950">{s.title}</h2>
              <p className="mt-1 fs-label text-stone-600">{s.lead}</p>
              <div className="mt-3">{s.suppressed ? <p className="fs-label text-stone-600">{t("tr-suppressed")}</p> : s.chart}</div>
              <p className="mt-3 fs-note text-stone-600">
                {t("frame-source")}{" "}
                {s.sourceUrl ? (
                  <a href={s.sourceUrl} target="_blank" rel="noreferrer" className="underline decoration-dotted underline-offset-2 hover:text-teal-800">
                    {s.sourceLabel}
                  </a>
                ) : (
                  s.sourceLabel
                )}
                <span aria-hidden className="mx-2 text-stone-300">{t("ui-dot-sep")}</span>
                {t("frame-updated")}{s.updated}
                <span aria-hidden className="mx-2 text-stone-300">{t("ui-dot-sep")}</span>
                {s.note}
              </p>
            </section>
          ))}
        </div>
      </div>
    </main>
  );
}
