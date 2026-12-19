import { t, tf } from "@/lib/i18n";
import { Sector } from "@/components/ui/Parts";
import type { ComparisonNoteProps } from "./ComparisonNote";

export interface SectorRow {
  pct: number;
  count: number | null;
  comparison?: ComparisonNoteProps;
}

const LABELS = ["ind-sector-primary", "ind-sector-secondary", "ind-sector-tertiary"];

/**
 * 産業別就業者構成比（UIプロトタイプの行の形）：絵・産業名と例・構成比と人数。全国順位と平均は小さく添える（2026-12-15 運営者指示）。
 * 色は産業を見分けるための色で、背景は同じ色をごく薄くしたもの、枠線は付けない（2026-12-15・16 運営者裁定。D-4/D-6/D-18）。
 */
export function IndustryCompositionSummary({ rows }: { rows: [SectorRow, SectorRow, SectorRow] }) {
  return (
    <ul className="ui-occ ui-occ-tint">
      {rows.map((r, i) => (
        <li key={LABELS[i]} className={`ui-tone${i}`}>
          <Sector i={i as 0 | 1 | 2} />
          <div>
            <b>{t(LABELS[i])}</b>
            <small>{t(`ind-sector-ex-${i + 1}`)}</small>
            {r.comparison && (
              <small className="ui-tiny">
                <span>{r.comparison.rankText}</span> <span>{r.comparison.averageText}</span>
              </small>
            )}
          </div>
          <div className="ui-occ-n">
            <strong>{r.pct}<em>%</em></strong>
            {r.count !== null && <small>{tf("p-people", { n: r.count.toLocaleString() })}</small>}
          </div>
        </li>
      ))}
    </ul>
  );
}
