// 議会タブのカード「議案と議決」（2026-11-28 運営者指示）。最新の年の会期へのリンクと「議案と議決結果を見る」ボタン。
// 事実の導線だけを置く（件数の集計・反対の多さなどは出さない＝D-4/D-6）。データの無い議会は理由の文を出す（D-25）。
import Link from "@/components/SiteLink";
import { t, tf } from "@/lib/i18n";

export type GiketsuCardRow =
  | { kind: "data"; basePath: string; year: number; sessions: { label: string; anchor: string }[] }
  | { kind: "notice"; text: string };

export function GiketsuCard({ row }: { row: GiketsuCardRow }) {
  if (row.kind === "notice") return <p className="fs-label text-[var(--muted)]">{row.text}</p>;
  const yearHref = `${row.basePath}/${row.year}`;
  return (
    <div className="flex h-full flex-col gap-3">
      <div>
        <p className="fs-sub font-semibold text-[var(--muted)]">
          <Link href={yearHref} className="underline decoration-dotted underline-offset-2">{tf("gk-year-label", { year: String(row.year) })}</Link>
        </p>
        <ul className="mt-1.5 flex flex-col gap-1">
          {row.sessions.map((s) => (
            <li key={s.anchor}>
              <Link href={`${yearHref}#${s.anchor}`} className="fs-label underline decoration-dotted underline-offset-2 hover:text-[var(--identity)]">
                <span lang="ja">{s.label}</span>
              </Link>
            </li>
          ))}
        </ul>
      </div>
      <Link
        href={row.basePath}
        className="mt-auto inline-flex w-full items-center justify-center rounded-full border border-[var(--identity)] bg-[var(--identity)] px-5 py-2 fs-label font-semibold text-white shadow-sm hover:opacity-90 sm:w-fit"
      >
        {t("gk-card-link")}
      </Link>
    </div>
  );
}
