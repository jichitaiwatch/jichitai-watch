import type { Metadata } from "next";
import { Breadcrumb } from "@/components/Breadcrumb";
import Link from "@/components/SiteLink";
import { notFound } from "next/navigation";
import { giketsuYear, giketsuYears, giketsuMeta } from "@/lib/giketsu";
import { giketsuGov, giketsuGovs } from "@/lib/giketsu-gov";
import { GiketsuYearView } from "@/components/GiketsuView";
import { govPath, pageMeta, pageTitleIn } from "@/lib/site";
import { t, tf } from "@/lib/i18n";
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
  return pageMeta({
    title: pageTitleIn(tf("gk-year-h1", { name: m.label, year }), m.label),
    description: tf("gk-desc-year", { name: m.label, year }),
    path: `${govPath(m.prefSlug, m.slug)}/gikai/giketsu/${year}`,
  });
}

export default async function GiketsuYearPage({ params }: { params: Promise<PageParams> }) {
  const { pref, gov, year } = await params;
  const m = giketsuGov(pref, gov);
  const y = m ? giketsuYear(m.areaCode, Number(year)) : null;
  if (!m || !y) notFound();
  const gikai = ENTRANCE_TABS.find((et) => et.tab === "gikai")?.label ?? "";
  const base = `/${m.prefSlug}/${m.slug}`;
  return (
    <main id="main" tabIndex={-1} className={`focus:outline-none min-h-screen bg-[var(--page)] px-3 py-6 sm:px-8 sm:py-10 type-large${m.isPref ? " gov-pref" : ""}`}>
      <div className="mx-auto max-w-6xl">
        <Breadcrumb items={[
          ...m.crumbs,
          { label: gikai, href: `${base}/gikai` },
          { label: t("gk-card-link"), href: `${base}/gikai/giketsu` },
          { label: tf("gk-year-label", { year }) },
        ]} />
        <Link href={`${base}/gikai/giketsu`} className="mt-1 inline-block py-1.5 fs-back hover:underline">{t("gk-back-index")}</Link>
        <h1 className="mt-2 text-xl font-bold text-[var(--identity)] sm:text-2xl">{tf("gk-year-h1", { name: m.label, year })}</h1>
        <p className="mt-2 fs-note text-[var(--muted)]">{t(giketsuMeta(m.areaCode)?.groupLevel ? "gk-note-legend-group" : "gk-note-legend")}</p>
        <p className="mt-1 fs-note text-[var(--muted)]">{t("gk-note-en")}</p>
        <p className="mt-1 fs-note text-[var(--muted)]">{t("gk-note-neutral")}</p>

        <nav aria-label={t("gk-sessions-nav")} className="mt-4">
          <p className="fs-sub font-medium">{t("gk-sessions-nav")}</p>
          <ul className="mt-1 flex flex-wrap gap-x-4 gap-y-1">
            {y.sessions.map((s) => (
              <li key={s.anchor}><a href={`#${s.anchor}`} className="fs-sub underline decoration-dotted underline-offset-2"><span lang="ja">{s.label}</span></a></li>
            ))}
          </ul>
        </nav>

        <GiketsuYearView areaCode={m.areaCode} sessions={y.sessions} groupLevel={Boolean(giketsuMeta(m.areaCode)?.groupLevel)} />
      </div>
    </main>
  );
}
