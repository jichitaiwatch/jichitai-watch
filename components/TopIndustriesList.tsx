import { t } from "@/lib/i18n";
import { industryLabel } from "@/lib/industry-labels";
import { Mark, Sector } from "@/components/ui/Parts";
import { IndustryIcon, getIndustryIconColors } from "./IndustryIcon";

interface TopIndustryEntry {
  産業名: string;
  就業者数: number;
}

/** 業種の絵（UIプロトタイプ）。プロトタイプに絵の無い業種は、これまでの絵（IndustryIcon）を使う。色は業種ごとに全部違う（2026-12-16 運営者指示。IndustryIcon の表） */
function iconOf(name: string): React.ReactNode {
  const n = name.normalize("NFKC").replace(/[,、，\s]/g, "");
  if (n === "製造業") return <Sector i={1} />;
  if (n.startsWith("卸売業")) return <Mark k="store" className="ui-sector" />;
  if (n.startsWith("医療")) return <Mark k="cross" className="ui-sector" />;
  if (n.startsWith("農業") || n === "林業") return <Sector i={0} />;
  return <span className="ui-sector"><IndustryIcon industryName={name} size={36} /></span>;
}

/**
 * 就業者数の多い3業種（UIプロトタイプの行の形）：順位・絵・業種名・人数。
 * 順位は就業者数の多い順という事実で、優劣の評価ではない（D-4/D-6）。
 */
export function TopIndustriesList({ industries }: { industries: TopIndustryEntry[] }) {
  return (
    <ol className="ui-occ">
      {industries.map((item, i) => {
        return (
          <li key={item.産業名} style={{ "--t": getIndustryIconColors(item.産業名).color } as React.CSSProperties}>
            <span className="ui-rank">{i + 1}</span>
            {iconOf(item.産業名)}
            <b>{industryLabel(item.産業名)}</b>
            <div className="ui-occ-n">
              <strong>
                {item.就業者数.toLocaleString()}
                {t("u-people") && <em>{t("u-people")}</em>}
              </strong>
            </div>
          </li>
        );
      })}
    </ol>
  );
}
