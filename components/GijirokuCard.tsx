import { t } from "@/lib/i18n";
import { nameLabelNode } from "@/components/PersonName";
import { Arrow, SearchIcon } from "@/components/ui/Parts";
import { dataTextLabel } from "@/lib/data-text";

/**
 * 会議録（UIプロトタイプ）：何を調べられるか、公開の形、会議録を開くリンク。
 * 会議録の本文のWeb公開があるかどうかを事実として書く（「無」に評価語を付けない。D-6）。
 */
export function GijirokuCard({ status, format, url }: { status: "有" | "無"; format: string | null; url: string | string[] | null }) {
  if (status === "無") return <p>{t("gj-none")}</p>;
  const urls = url === null ? [] : Array.isArray(url) ? url : [url];
  return (
    <>
      <p>{t("gj-what")}</p>
      <div className="ui-lookup">
        <SearchIcon />
        <span>
          {t("gj-published-1")}{t("gj-published-2")}
          {format && <><br />{t("gj-format")}{nameLabelNode(dataTextLabel("minutes_format", format))}</>}
        </span>
      </div>
      {urls.map((u, i) => (
        <a key={u} href={u} data-count="source" target="_blank" rel="noopener noreferrer" className="ui-go">
          {urls.length > 1 ? `${t("gj-open")}（${i + 1}）` : t("gj-open")}
          <Arrow />
        </a>
      ))}
    </>
  );
}
