import { prefLabel } from "@/lib/place-names";
import { compareOn } from "@/lib/multi-max";
import type { Metadata } from "next";
import Link from "@/components/SiteLink";
import { MUNICIPALITIES, getWardsOf } from "@/lib/municipalities";
import { notFound } from "next/navigation";
import { PREFECTURES, getPrefectureBySlug } from "@/lib/prefectures";
import { SITE_NAME, pageMeta, pageTitle, regionPath } from "@/lib/site";
import { regionMeta } from "@/lib/page-meta";
import { t, tf } from "@/lib/i18n";
import { Breadcrumb } from "@/components/Breadcrumb";
import { PrefMunicipalityPicker, type PickerArea, type PickerItem } from "@/components/PrefMunicipalityPicker";
import { getPrefAreas } from "@/lib/pref-areas";
import { Arrow } from "@/components/ui/Parts";
import { FieldIcon } from "@/components/FieldIcon";
import { PREFECTURE_OUTLINES } from "@/lib/prefecture-outlines";
import { normalizeSearchKey } from "@/lib/search-normalize";
import municipalityKana from "@/data/municipality_kana.json";

// app/[pref]/page.tsx — 地域ページ（/{pref}/。現在の公開は /gifu-pref/ のみ）。正本＝ui-vi §0.13/§2.1。
// 「岐阜県という地域」＝県内市町村の一覧・県のシルエット・県庁への導線を持つ。
// 2026-12-14 UI改修：UIプロトタイプに準拠し、市町村を地域区分ごとに並べ、名前・読みで絞り込めるようにした（L-19）。
// 県庁自身の統治データは政府ページ（/gifu-pref/gifu-ken/）に分離（§0.13）。
// 県＝青系（既存ルート規約）、市区町村＝teal 系（[gov] ページと同型）。

type PageParams = { pref: string };

export function generateStaticParams() {
  return PREFECTURES.map((p) => ({ pref: p.prefSlug }));
}

export const dynamicParams = false;

export async function generateMetadata({
  params,
}: {
  params: Promise<PageParams>;
}): Promise<Metadata> {
  const { pref } = await params;
  const prefecture = getPrefectureBySlug(pref);
  if (!prefecture) return { title: SITE_NAME }; // dynamicParams=false のため到達しない
  // 見出しと説明に市町村の数を入れる（lib/page-meta.ts）
  const meta = regionMeta(prefecture, MUNICIPALITIES.filter((m) => m.prefSlug === prefecture.prefSlug).length);
  return pageMeta({
    title: pageTitle(meta.title),
    description: meta.description,
    path: regionPath(prefecture.prefSlug),
  });
}

export default async function PrefPage({
  params,
}: {
  params: Promise<PageParams>;
}) {
  const { pref } = await params;
  const prefecture = getPrefectureBySlug(pref);
  if (!prefecture) {
    notFound();
  }

  // 県内市町村（active）。区分内は団体コード昇順＝機械的な順序で、評価の順を作らない（ui-vi §2.3・D-6）。
  const municipalities = MUNICIPALITIES.filter((m) => m.prefSlug === prefecture.prefSlug).sort(
    (a, b) => a.areaCode.localeCompare(b.areaCode),
  );
  const kana = new Map(
    (municipalityKana as { data: { area_code: string; kana: string }[] }).data.map((r) => [r.area_code, r.kana]),
  );
  const toItem = (m: (typeof municipalities)[number]): PickerItem => {
    const wards = getWardsOf(m).sort((a, b) => a.areaCode.localeCompare(b.areaCode));
    return {
      code: m.areaCode,
      label: m.label,
      href: `/${m.prefSlug}/${m.slug}/`,
      keys: [m.cityName, m.label, kana.get(m.areaCode) ?? ""].filter(Boolean).map(normalizeSearchKey),
      ...(wards.length > 0
        ? {
            wards: wards.map((w) => ({ code: w.areaCode, label: w.shortLabel ?? w.label, href: `/${w.prefSlug}/${w.slug}/` })),
            wardsHeading: tf("p-rg-wards", { city: m.label }) + tf("p-fu-count", { n: `${wards.length}` }),
          }
        : {}),
    };
  };
  // 地域区分（data/pref_areas.json）。区分の無い県は1つにまとめる
  const areaDefs = getPrefAreas(prefecture.prefCode);
  const byCode = new Map(municipalities.map((m) => [m.areaCode, m]));
  const areas: PickerArea[] = areaDefs
    ? areaDefs.map((a) => {
        const items = a.areaCodes.map((c) => byCode.get(c)).filter((m) => m !== undefined).map(toItem);
        return { id: a.id, name: a.name, countLabel: tf("p-municipality-count", { n: `${items.length}` }), items };
      })
    : [{ id: "all", name: t("rg-municipalities").trim(), countLabel: tf("p-municipality-count", { n: `${municipalities.length}` }), items: municipalities.map(toItem) }];
  const outline = PREFECTURE_OUTLINES[prefecture.prefCode];

  return (
    <main id="main" tabIndex={-1} className="ui focus:outline-none min-h-screen">
      <div className="ui-wrap">
        <Breadcrumb items={[{ label: t("rg-back-top").trim(), href: "/" }, { label: prefLabel(prefecture.prefectureName) }]} />

        {/* 県の帯：県の形・県名・県自身のページ（財政・議会）への入口。県＝青（ui-vi §0.13） */}
        <div className="ui-topline">
          {outline && (
            <svg viewBox={outline.viewBox} aria-hidden="true" className="ui-shape">
              <path d={outline.d} />
            </svg>
          )}
          <h1>{prefLabel(prefecture.prefectureName)}</h1>
          <Link href={`/${prefecture.prefSlug}/${prefecture.govSlug}/`}>
            {t("pr-see-pref-gov")}
            <Arrow />
          </Link>
        </div>

        <PrefMunicipalityPicker
          heading={t("pr-choose")}
          totalLabel={tf("p-pr-total", { n: `${municipalities.length}` })}
          placeholder={t("pr-filter")}
          noneLabel={t("pr-filter-none")}
          areas={areas}
          // 「まちを並べて見る」（app/compare）。空の状態で開く（比べる相手の初期値は置かない＝運営者裁定④）。2026-12-19 運営者の指示で見出しの横へ
          extra={
            compareOn() ? (
              <Link href="/compare" className="ui-mc-entry">
                <FieldIcon id="compare" />
                {t("mc-title")}
              </Link>
            ) : undefined
          }
        />
      </div>
    </main>
  );
}
