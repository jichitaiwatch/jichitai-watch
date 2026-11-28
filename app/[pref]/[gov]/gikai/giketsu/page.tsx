import type { Metadata } from "next";
import { Breadcrumb } from "@/components/Breadcrumb";
import Link from "@/components/SiteLink";
import { notFound } from "next/navigation";
import { giketsuMeta, giketsuYears } from "@/lib/giketsu";
import { giketsuGov, giketsuGovs } from "@/lib/giketsu-gov";
import { govPath, pageMeta, pageTitleIn } from "@/lib/site";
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
  return pageMeta({
    title: pageTitleIn(tf("gk-index-h1", { name: m.label }), m.label),
    description: tf("gk-desc-index", { name: m.label }),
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
  return (
    <main id="main" tabIndex={-1} className={`focus:outline-none min-h-screen bg-[var(--page)] px-3 py-6 sm:px-8 sm:py-10 type-large${m.isPref ? " gov-pref" : ""}`}>
      <div className="mx-auto max-w-5xl">
        <Breadcrumb items={[
          ...m.crumbs,
          { label: gikai, href: `${base}/gikai` },
          { label: t("gk-card-link") },
        ]} />
        <Link href={`${base}/gikai`} className="mt-1 inline-block py-1.5 fs-back hover:underline">{tf("gk-back-gikai", { name: m.label })}</Link>
        <h1 className="mt-2 text-xl font-bold text-[var(--identity)] sm:text-2xl">{tf("gk-index-h1", { name: m.label })}</h1>
        <p className="mt-1 fs-label text-[var(--muted)]">{t(meta.groupLevel ? "gk-index-lead-group" : "gk-index-lead")}</p>
        {meta.resultOnly && <p className="mt-2 fs-label">{t("gk-members-none")}</p>}
        <ul className="mt-5 grid grid-cols-1 gap-2 sm:grid-cols-2">
          {years.map((y) => (
            <li key={y.year} className="rounded-xl border border-[var(--line)] bg-white">
              <Link href={`${base}/gikai/giketsu/${y.year}`} className="flex flex-wrap items-baseline justify-between gap-2 px-4 py-3 hover:bg-[var(--identity-soft)]">
                <span className="fs-key font-bold text-[var(--identity)]">{tf("gk-year-label", { year: String(y.year) })}</span>
                <span className="fs-sub text-[var(--muted)]">{tf("gk-index-count", { sessions: String(y.sessions), items: String(y.items) })}</span>
              </Link>
            </li>
          ))}
        </ul>
        <p className="mt-5 fs-note text-[var(--muted)]">{t("gk-note-neutral")}</p>
      </div>
    </main>
  );
}
