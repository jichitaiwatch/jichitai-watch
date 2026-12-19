import { prefLabel } from "@/lib/place-names";
import { multiCompareHref } from "@/lib/compare";
import { MULTI_MAX } from "@/lib/multi-max";
import type { Metadata } from "next";

import { notFound } from "next/navigation";
import Link from "@/components/SiteLink";
import { Breadcrumb } from "@/components/Breadcrumb";
import { Chev } from "@/components/ui/Parts";
import { EntranceCard } from "@/components/EntranceCard";
import { ENTRANCE_TABS, entranceTabsFor, getEntranceSummary } from "@/lib/card-registry";
import { getPrefEntranceSummary } from "@/lib/pref-card-registry";
import { MUNICIPALITIES, WARDS, getMunicipalityBySlug, getWardParent, getWardsOf } from "@/lib/municipalities";
import { PREFECTURES, getPrefectureByGovSlug } from "@/lib/prefectures";

import { SITE_NAME, govPath, pageMeta, pageTitle } from "@/lib/site";
import { entranceTitleAndDescription, muniEntranceFacts, prefEntranceFacts } from "@/lib/page-meta";
import { t, tf } from "@/lib/i18n";

type PageParams = { pref: string; gov: string };

// 政府（{gov}）スロットは県庁と市区町村を同一解決する（§5.6.1）。
// param 集合＝市区町村スラッグ ∪ 県庁スラッグ（gifu-shi / mizuho-shi / gifu-ken）。
export function generateStaticParams() {
  return [
    ...[...MUNICIPALITIES, ...WARDS].map((m) => ({ pref: m.prefSlug, gov: m.slug })),
    ...PREFECTURES.map((p) => ({ pref: p.prefSlug, gov: p.govSlug })),
  ];
}

export const dynamicParams = false;

export async function generateMetadata({
  params,
}: {
  params: Promise<PageParams>;
}): Promise<Metadata> {
  const { pref, gov } = await params;
  const prefecture = getPrefectureByGovSlug(gov);
  if (prefecture) {
    // 地域ページ（/gifu-pref・title「岐阜県」）と同名にならないよう県庁は「庁」付き（WCAG 2.4.2・C-7）
    // 見出しと説明に主な数字を入れる（lib/page-meta.ts）。数字が無ければ従来の文
    // 数字は県の数字なので、文の主語は県の名前（「岐阜県庁の人口」と読めないように）
    const govName = tf("p-pref-gov", { pref: prefLabel(prefecture.prefectureName) });
    const withFacts = entranceTitleAndDescription(prefLabel(prefecture.prefectureName), prefEntranceFacts(prefecture));
    return pageMeta({
      title: pageTitle(withFacts ? withFacts.title : govName),
      description: withFacts ? withFacts.description : entranceDescription(prefLabel(prefecture.prefectureName)),
      path: govPath(prefecture.prefSlug, prefecture.govSlug),
    });
  }
  const municipality = getMunicipalityBySlug(gov, pref);
  if (!municipality) return { title: SITE_NAME }; // dynamicParams=false のため到達しない
  const withFacts = entranceTitleAndDescription(municipality.label, muniEntranceFacts(municipality));
  // 政令市の区の入口は「まちのすがた」だけなので、見出しに「財政・議会・くらし」を書かない（名前のまま。説明文だけ数字を入れる）
  const ward = municipality.kind === "ward";
  return pageMeta({
    title: pageTitle(withFacts && !ward ? withFacts.title : municipality.label),
    description: withFacts ? withFacts.description : entranceDescription(municipality.label, entranceTabsFor(municipality)),
    path: govPath(municipality.prefSlug, municipality.slug),
  });
}

/**
 * 政府入口の説明文。入口の名前はそのページに実際にあるタブから取る（手書きしない）。
 * 県庁・市町村は ENTRANCE_TABS の4入口。政令市の区は entranceTabsFor が返す入口だけ（いまは「まちのすがた」。L-9）。
 */
function entranceDescription(name: string, tabs: { label: string }[] = ENTRANCE_TABS): string {
  const labels = tabs.map((tb) => tf("p-quoted", { x: tb.label })).join(t("ui-join-quoted"));
  return tf("p-desc-entrance", { name, tabs: labels });
}

export default async function GovEntrancePage({
  params,
}: {
  params: Promise<PageParams>;
}) {
  const { pref, gov } = await params;

  // 県庁（政府＝都道府県）: 青・pref registry のサマリー、tab 先は {pref}/{govSlug}/{tab}
  const prefecture = getPrefectureByGovSlug(gov);
  if (prefecture) {
    return (
      <main id="main" tabIndex={-1} className="ui gov-pref focus:outline-none min-h-screen">
        <div className="ui-wrap">
          {/* パンくず・名前・「県内の市町村を見る」（2026-12-14 UI改修。1つ上＝県と市町村が並ぶ県のページ） */}
          <Breadcrumb
            items={[
              { label: t("crumb-top"), href: "/" },
              { label: prefLabel(prefecture.prefectureName), href: `/${prefecture.prefSlug}` },
              { label: tf("p-pref-gov", { pref: prefLabel(prefecture.prefectureName) }) },
            ]}
          />
          <div className="ui-city">
            <div>
              <h1>{prefLabel(prefecture.prefectureName)}</h1>
              <Link href={`/${prefecture.prefSlug}/`}>{t("gv-pref-munis")}<Chev /></Link>
            </div>
          </div>
          <h2 className="ui-choose">{t("gv-what")}</h2>
          <div className="ui-tiles">
            {ENTRANCE_TABS.map(({ tab, label }) => (
              <EntranceCard
                key={tab}
                href={`/${prefecture.prefSlug}/${prefecture.govSlug}/${tab}`}
                label={label}
                icon={tab}
                desc={t(`home-field-${tab}`)}
                summary={getPrefEntranceSummary(tab, prefecture)}
              />
            ))}
          </div>
        </div>
      </main>
    );
  }

  // 市区町村: teal・既定サマリー、tab 先は {pref}/{slug}/{tab}
  const municipality = getMunicipalityBySlug(gov, pref);
  if (!municipality) {
    notFound();
  }

  const parent = getWardParent(municipality); // 政令市の区（試作）のときだけ親の市
  const wards = getWardsOf(municipality); // 区を持つ市（試作）のときだけ区の一覧
  const compareHref = multiCompareHref(municipality.areaCode);
  return (
    <main id="main" tabIndex={-1} className="ui focus:outline-none min-h-screen">
      <div className="ui-wrap">
        {/* パンくず・名前・「市町村を変更」（2026-12-14 UI改修。行き先は県と市町村が並ぶ県のページ＝運営者裁定⑰） */}
        <Breadcrumb
          items={[
            { label: t("crumb-top"), href: "/" },
            { label: municipality.prefectureLabel, href: `/${municipality.prefSlug}` },
            ...(parent ? [{ label: parent.label, href: `/${parent.prefSlug}/${parent.slug}` }] : []),
            { label: municipality.label },
          ]}
        />
        <div className="ui-city">
          <p>{municipality.prefectureLabel}</p>
          <div>
            <h1>{municipality.label}</h1>
            <Link href={`/${municipality.prefSlug}/`}>{t("gv-change-muni")}<Chev /></Link>
          </div>
        </div>
        <h2 className="ui-choose">{t("gv-what")}</h2>
        <div className="ui-tiles">
          {[
            ...entranceTabsFor(municipality).map(({ tab, label }) => (
              <EntranceCard
                key={tab}
                href={`/${municipality.prefSlug}/${municipality.slug}/${tab}`}
                label={label}
                icon={tab}
                desc={t(`home-field-${tab}`)}
                summary={getEntranceSummary(tab, municipality)}
              />
            )),
            // 「まちを並べて見る」（2026-12-19 運営者の指示）：このまちが入った状態で開く。政令市の区は並べられないので出さない
            ...(compareHref
              ? [<EntranceCard key="compare" wide href={compareHref} label={t("mc-title")} icon="compare" desc={tf("p-mc-entry", { n: `${MULTI_MAX}` })} />]
              : []),
            // 区を持つ市（試作）：区のページへの導線。区を持たない市では何も足さない
            ...(wards.length > 0
              ? [
                  <h2 key="wards-heading" className="ui-choose">
                    {tf("p-city-wards", { city: municipality.label })}
                  </h2>,
                  ...wards.map((w) => (
                    <EntranceCard
                      key={w.slug}
                      href={`/${w.prefSlug}/${w.slug}`}
                      label={w.shortLabel ?? w.label}
                      summary={getEntranceSummary("machi", w)}
                    />
                  )),
                ]
              : []),
          ]}
        </div>
      </div>
    </main>
  );
}
