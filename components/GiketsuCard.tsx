// 議会タブのカード「議案と議決」（UIプロトタイプ）：最新の年の会期のボタン（2列）と、一覧へ進む主ボタン。
// 事実の導線だけを置く（反対の多さなどは出さない＝D-4/D-6）。データの無い議会は理由の文を出す（D-25）。
import Link from "@/components/SiteLink";
import { Arrow, Chev, Mark } from "@/components/ui/Parts";
import { t } from "@/lib/i18n";

export type GiketsuCardRow =
  | { kind: "data"; basePath: string; year: number; sessions: { label: string; short: string; anchor: string }[] }
  | { kind: "notice"; text: string };

/** 年の会期が多い議会（毎月臨時会を開くなど）は、新しい8つまで。残りは一覧のページで見られる */
const MAX = 8;

export function GiketsuCard({ row }: { row: GiketsuCardRow }) {
  if (row.kind === "notice") return <p>{row.text}</p>;
  return (
    <>
      <p>{t("gk-card-lead")}</p>
      <div className="ui-ses">
        {row.sessions.slice(-MAX).reverse().map((s) => (
          <Link key={s.anchor} href={`${row.basePath}/${row.year}#${s.anchor}`}>
            <span lang="ja">{s.short}</span>
            <Chev />
          </Link>
        ))}
      </div>
      <Link href={row.basePath} className="ui-btn">
        <Mark k="book" />
        {t("gk-card-link")}
        <Arrow />
      </Link>
    </>
  );
}
