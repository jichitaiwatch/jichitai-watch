import type { Metadata } from "next";
import { Breadcrumb } from "@/components/Breadcrumb";
import Link from "@/components/SiteLink";
import { notFound } from "next/navigation";
import { giketsuYear, giketsuYears, giketsuMeta } from "@/lib/giketsu";
import { GiketsuYearSelect } from "@/components/GiketsuYearSelect";
import { giketsuGov, giketsuGovs } from "@/lib/giketsu-gov";
import { GiketsuYearView } from "@/components/GiketsuView";
import { govPath, pageMeta, pageTitle } from "@/lib/site";
import { giketsuYearMeta } from "@/lib/page-meta";
import { t, tf } from "@/lib/i18n";
import { LOCALE } from "@/lib/locale";
import { ENTRANCE_TABS } from "@/lib/card-registry";

type PageParams = { pref: string; gov: string; year: string };

export function generateStaticParams() {
  return giketsuGovs().flatMap((g) => giketsuYears(g.areaCode).map((y) => ({ pref: g.prefSlug, gov: g.slug, year: String(y.year) })));
}
export const dynamicParams = false;

export async function generateMetadata({ params }: { params: Promise<PageParams> }): Promise<Metadata> {
  const { pref, gov, year } = await params;
  const m = giketsuGov(pref, gov);
  if (!m) return {};
  // 見出しと説明にその年の会期の数を入れる（lib/page-meta.ts）
  const withFacts = giketsuYearMeta(m.label, m.areaCode, Number(year));
  return pageMeta({
    title: pageTitle(withFacts ? withFacts.title : tf("gk-year-h1", { name: m.label, year })),
    description: withFacts ? withFacts.description : tf("gk-desc-year", { name: m.label, year }),
    path: `${govPath(m.prefSlug, m.slug)}/gikai/giketsu/${year}`,
  });
}

export default async function GiketsuYearPage({ params }: { params: Promise<PageParams> }) {
  const { pref, gov, year } = await params;
  const m = giketsuGov(pref, gov);
  const y = m ? giketsuYear(m.areaCode, Number(year)) : null;
  if (!m || !y) notFound();
  const years = giketsuYears(m.areaCode);
  const gikai = ENTRANCE_TABS.find((et) => et.tab === "gikai")?.label ?? "";
  const base = `/${m.prefSlug}/${m.slug}`;
  const meta = giketsuMeta(m.areaCode);
  // 賛否が一部の議案だけの議会は、賛否のある年にだけ記号の説明を出す
  const noVotes = meta?.resultOnly && !y.sessions.some((s) => s.items.some((i) => i.votes.type === "members"));
  const notes = [
    ...(noVotes ? [] : [t(meta?.groupLevel ? "gk-note-legend-group" : "gk-note-legend")]),
    ...(meta?.voteObject ? [t(meta.voteObject === "result" ? "gk-note-vote-object-result" : "gk-note-vote-object-unspecified")] : []),
    ...(LOCALE === "en" ? [t("gk-note-en")] : []),
    t("gk-note-neutral"),
  ];
  return (
    <main id="main" tabIndex={-1} className={`ui focus:outline-none min-h-screen${m.isPref ? " gov-pref" : ""}`}>
      <div className="ui-wrap">
        {/* 2026-12-15 UIプロトタイプ（records.js の annual）の形。注記は下の「資料と表記について」に畳む */}
        <Breadcrumb
          items={[
            ...m.crumbs,
            { label: gikai, href: `${base}/gikai` },
            { label: t("gk-card-h1"), href: `${base}/gikai/giketsu` },
            { label: tf("gk-year-label", { year }) },
          ]}
        />
        <div className="ui-ytitle">
          <h1>{tf("gk-index-h1", { name: m.label })}</h1>
          <GiketsuYearSelect years={years.map((x) => x.year)} current={Number(year)} base={`${base}/gikai/giketsu`} label={t("gk-choose-year")} yearLabels={years.map((x) => tf("gk-year-label", { year: String(x.year) }))} />
          <Link href={`${base}/gikai/giketsu`}>{t("gk-to-index")}</Link>
        </div>
        <GiketsuYearView areaCode={m.areaCode} year={Number(year)} sessions={y.sessions} groupLevel={Boolean(meta?.groupLevel)} notes={notes} />
        <div className="ui-under">
          <Link href={`${base}/gikai/giketsu`}>← {t("gk-back-index")}</Link>
        </div>
      </div>
    </main>
  );
}
