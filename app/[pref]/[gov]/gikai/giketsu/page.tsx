import type { Metadata } from "next";
import Link from "@/components/SiteLink";
import { Breadcrumb } from "@/components/Breadcrumb";
import { Arrow, Hall, Mark } from "@/components/ui/Parts";
import { notFound } from "next/navigation";
import { giketsuMeta, giketsuYear, giketsuYears, warekiLabel } from "@/lib/giketsu";
import { sessionShorts } from "@/lib/giketsu-session";
import { LOCALE } from "@/lib/locale";
import { giketsuGov, giketsuGovs } from "@/lib/giketsu-gov";
import { govPath, pageMeta, pageTitle } from "@/lib/site";
import { giketsuIndexMeta } from "@/lib/page-meta";
import { t, tf } from "@/lib/i18n";
import { ENTRANCE_TABS } from "@/lib/card-registry";

type PageParams = { pref: string; gov: string };

export function generateStaticParams() {
  return giketsuGovs().map((g) => ({ pref: g.prefSlug, gov: g.slug }));
}
export const dynamicParams = false;

export async function generateMetadata({ params }: { params: Promise<PageParams> }): Promise<Metadata> {
  const { pref, gov } = await params;
  const m = giketsuGov(pref, gov);
  if (!m) return {};
  // 見出しと説明に年の範囲と会期の数を入れる（lib/page-meta.ts。件数は議会ごとに意味が違うので入れない）
  const withFacts = giketsuIndexMeta(m.label, m.areaCode);
  return pageMeta({
    title: pageTitle(withFacts ? withFacts.title : tf("gk-index-h1", { name: m.label })),
    description: withFacts ? withFacts.description : tf("gk-desc-index", { name: m.label }),
    path: `${govPath(m.prefSlug, m.slug)}/gikai/giketsu`,
  });
}

export default async function GiketsuIndexPage({ params }: { params: Promise<PageParams> }) {
  const { pref, gov } = await params;
  const m = giketsuGov(pref, gov);
  if (!m) notFound();
  const years = giketsuYears(m.areaCode);
  const meta = giketsuMeta(m.areaCode)!;
  const gikai = ENTRANCE_TABS.find((et) => et.tab === "gikai")?.label ?? "";
  const base = `/${m.prefSlug}/${m.slug}`;
  // 数字だけを大きく出すため、文型から単位の語を取り出す（「{year}年」「{n}件」）
  const yearUnit = tf("gk-year-label", { year: "" }).trim();
  const itemUnit = tf("gk-n-items", { n: "" }).trim();
  return (
    <main id="main" tabIndex={-1} className={`ui focus:outline-none min-h-screen${m.isPref ? " gov-pref" : ""}`}>
      <div className="ui-wrap">
        {/* 2026-12-15 UIプロトタイプ（records.js の indexYears）の形：パンくず → 見出しと議事堂の絵 → 年を1行ずつ */}
        <Breadcrumb items={[...m.crumbs, { label: gikai, href: `${base}/gikai` }, { label: t("gk-card-h1") }]} />
        <div className="ui-rhead">
          <div>
            <p className="ui-place">{tf("gk-assembly", { name: m.label })}</p>
            <h1>
              <span className="sr-only">{m.label} </span>
              {t("gk-card-h1")}
            </h1>
            <p>{t(meta.votesNotLoaded ? "gk-index-short-not-loaded" : meta.votesPartial ? "gk-index-short-partial" : meta.resultOnly ? "gk-index-short-result" : meta.groupLevel ? "gk-index-short-group" : "gk-index-short")}</p>
          </div>
          <Hall />
        </div>
        <div className="ui-icap">
          <h2>{t("gk-choose-year")}</h2>
          <small>{t("gk-index-count-head")}</small>
        </div>
        <ul className="ui-archive">
          {years.map((y) => {
            const shorts = sessionShorts(giketsuYear(m.areaCode, y.year)?.sessions.map((s) => s.label) ?? []);
            return (
              <li key={y.year}>
                <Link href={`${base}/gikai/giketsu/${y.year}`}>
                  <span className="ui-yr">
                    <Mark k="calendar" />
                    <b>{y.year}{yearUnit && <em>{yearUnit}</em>}</b>
                    {LOCALE === "ja" && <small>{warekiLabel(y.year)}</small>}
                  </span>
                  {/* 会期名は英語版でも日本語のまま。印は1つずつ付ける（入れ子だと check-english-out が読み取れない） */}
                  <span className="ui-ses-line">{shorts.map((x, i) => <span key={i} lang="ja">{x}</span>)}</span>
                  <span className="ui-total">
                    {tf("gk-n-sessions", { n: String(y.sessions) })} <b>{y.items}</b>{itemUnit}
                  </span>
                  <Arrow />
                </Link>
              </li>
            );
          })}
        </ul>
        <div className="ui-under">
          <Link href={`${base}/gikai`}>← {tf("gk-back-gikai", { name: m.label })}</Link>
        </div>
        <p className="ui-small">{t("gk-note-neutral")}</p>
      </div>
    </main>
  );
}
