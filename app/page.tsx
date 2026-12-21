import { prefLabel } from "@/lib/place-names";
import { SiteJsonLd } from "@/components/JsonLd";
import { LOCALE } from "@/lib/locale";
import type { Metadata } from "next";
import { REGION_LABEL, SITE_NAME, pageMeta } from "@/lib/site";
import { homeMeta } from "@/lib/page-meta";
import { msgsFor, t, tf } from "@/lib/i18n";
import { HOME_SEARCH_MSG_IDS, REGION_PICKER_MSG_IDS } from "@/lib/i18n-ids";
import { MUNICIPALITIES } from "@/lib/municipalities";
import { PREFECTURES, type PrefectureConfig } from "@/lib/prefectures";
import Link from "@/components/SiteLink";
import { HomeSearchBox } from "@/components/HomeSearchBox";
import { searchExampleLinks } from "@/lib/search-example";
import { RegionPicker } from "@/components/RegionPicker";
import { REGIONS } from "@/lib/regions";
import Image from "next/image";
import { SiteFooter } from "@/components/SiteFooter";
import { FieldIcon, type FieldId } from "@/components/FieldIcon";
import { PREFECTURE_OUTLINES } from "@/lib/prefecture-outlines";
import { Arrow } from "@/components/ui/Parts";
import { SiteHeader } from "@/components/SiteHeader";
import { MULTI_MAX, compareOn } from "@/lib/multi-max";

// app/page.tsx — トップページ。2026-12-14 UI改修：UIプロトタイプ（東海版）に準拠し、風景の絵・県のカード・4分野の紹介に組み替えた（L-19）。
// 旧：トップページ（岐阜県版・V1）。正本＝ui-vi §2.1、design/mock 岐阜県版トップ。
// 全国版（日本地図・地域から探す）は §2.6 で V1 スコープ外。V1 は「現在公開中の地域＝
// 岐阜県カード1枚」で対応範囲を正直に示す。色は mock 実測（navy/teal 系）に準拠。

// 見出しと説明に公開中の市町村と県の数を入れる（lib/page-meta.ts・launch-backlog.md L-20 作業の順の1）
const HOME_META = homeMeta(REGION_LABEL, MUNICIPALITIES.length, PREFECTURES.length);
export const metadata: Metadata = pageMeta({
  title: tf("p-title-home", { site: SITE_NAME, page: HOME_META.title }),
  description: HOME_META.description,
  path: "/",
});

const FIELDS: { id: FieldId; title: string; sub: string }[] = [
  { id: "machi", title: t("tab-machi"), sub: t("home-field-machi") },
  { id: "gyosei", title: t("tab-gyosei"), sub: t("home-field-gyosei") },
  { id: "gikai", title: t("tab-gikai"), sub: t("home-field-gikai") },
  { id: "kurashi", title: t("tab-kurashi"), sub: t("home-field-kurashi") },
];

// 県のカード：県の形・県名・市町村の数。県は青（ui-vi §0.13）。並びは団体コード順（2026-12-14 運営者裁定）
function prefCard(p: PrefectureConfig) {
  const outline = PREFECTURE_OUTLINES[p.prefCode];
  const n = MUNICIPALITIES.filter((m) => m.prefSlug === p.prefSlug).length;
  return (
    <li key={p.prefSlug}>
      <Link
        href={`/${p.prefSlug}/`}
        className="ui-pref"
      >
        {outline && (
          <svg viewBox={outline.viewBox} aria-hidden="true" className="ui-shape">
            <path d={outline.d} />
          </svg>
        )}
        <span>
          <b>{prefLabel(p.prefectureName)}</b>
          <small>{tf("p-municipality-count", { n: `${n}` })}</small>
        </span>
        <Arrow />
      </Link>
    </li>
  );
}

export default function Home() {
  const totalMunis = MUNICIPALITIES.filter((m) => PREFECTURES.some((p) => p.prefSlug === m.prefSlug)).length;
  return (
    <div>
      <SiteHeader />

      <main id="main" tabIndex={-1} className="ui ui-wrap focus:outline-none">
        {/* 見出し・検索・風景の絵 */}
        <section className="ui-hero">
          <div>
            <h1>
              {/* スマホ幅で「知」と「る。」の間で折れないよう、句ごとに折り返さない塊にする（2026-10-15 運営者指示） */}
              <span>{t("home-h1-1")}</span>
              {/* 英語は2つの句の間に空白が要る（塊の端の空白は消えるため、塊の外に置く）。日本語版は空白なし */}
              {LOCALE === "en" ? " " : <br />}
              <span>{t("home-h1-2")}</span>
            </h1>
            <p className="ui-hero-sub">{t("home-sub")}</p>
            <p className="ui-hero-lead">{t("home-lead-short")}</p>
            <HomeSearchBox msgs={msgsFor(HOME_SEARCH_MSG_IDS)} />
            <p className="ui-ex">
              {t("home-example")}
              {searchExampleLinks().map((x) => <Link key={x.href} href={x.href}>{x.label}</Link>)}
            </p>
          </div>
          {/* 風景の絵（架空のまち。UIプロトタイプの共通画像。原画は design/ui-20261214/townscape-original.png）。飾りなので代替テキストは空 */}
          <Image src="/townscape.webp" alt="" width={1200} height={400} priority className="ui-scene" />
        </section>

        {PREFECTURES.length <= 6 ? (
          // 県が6つまで（岐阜版・東海版・東海北陸版）：県のカードを並べる（UIプロトタイプ）
          <section className="ui-band">
            <div className="ui-btitle">
              <h2>{t("home-by-pref")}</h2>
              <span className="ui-cover">{tf("p-home-scope", { n: `${PREFECTURES.length}`, m: `${totalMunis}` })}</span>
            </div>
            <ul className="ui-prefs">{PREFECTURES.map((p) => prefCard(p))}</ul>
          </section>
        ) : (
          // 県が多い（全国版）：「地域から探す」の地図と地方のタブ（§2.6・L-10）
          <section className="ui-band">
            <div className="ui-btitle">
              <h2>{t("home-by-region")}</h2>
              <span className="ui-cover">{t("home-region-hint")}</span>
            </div>
            <RegionPicker
              msgs={msgsFor(REGION_PICKER_MSG_IDS)}
              labels={Object.fromEntries(REGIONS.flatMap((r) => r.prefectures).map((n) => [n, prefLabel(n)]))}
              active={PREFECTURES.map((p) => ({
                name: p.prefectureName,
                href: `/${p.prefSlug}/`,
                count: MUNICIPALITIES.filter((m) => m.prefSlug === p.prefSlug).length,
              }))}
              initialRegionId={
                REGIONS.find((r) => r.prefectures.includes(PREFECTURES[0].prefectureName))?.id ?? REGIONS[0].id
              }
            />
          </section>
        )}

        {/* 自治体Watchで見られること：4分野（市町村の入口と同じ絵） */}
        <section className="ui-band">
          <div className="ui-btitle">
            <h2>{t("home-features")}</h2>
            <Link href="/about">{t("ui-nav-about")}<Arrow /></Link>
          </div>
          <ul className="ui-topics">
            {FIELDS.map((f) => (
              <li key={f.id}>
                <FieldIcon id={f.id} />
                <div>
                  <h3>{f.title}</h3>
                  <small>{f.sub}</small>
                </div>
              </li>
            ))}
            {/* まちを並べて見る（2026-12-19 運営者の指示）。この項目だけページへのリンク。公開の切り替えは lib/multi-max.ts */}
            {compareOn() && <li>
              <Link href="/compare">
                <FieldIcon id="compare" />
                <div>
                  <h3>{t("mc-title")}</h3>
                  <small>{tf("p-mc-entry", { n: `${MULTI_MAX}` })}</small>
                </div>
              </Link>
            </li>}
          </ul>
          <p className="ui-about-note">{t("home-field-note")}</p>
        </section>
      </main>

      <SiteFooter dates />
      {/* 検索エンジン向けのサイト名（JSON-LD）。最後に置く（ほかの部品の位置を変えないため） */}
      <SiteJsonLd />
    </div>
  );
}
