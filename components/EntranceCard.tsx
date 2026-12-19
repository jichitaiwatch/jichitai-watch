import Link from "@/components/SiteLink";
import type { EntranceSummaryItem } from "@/lib/card-registry";
import { FieldIcon, type FieldId } from "@/components/FieldIcon";
import { Arrow } from "@/components/ui/Parts";
import { t } from "@/lib/i18n";

interface EntranceCardProps {
  href: string;
  label: string;
  /** 4分野の絵（2026-12-14 UI改修）。区の一覧など絵の無いカードは未指定 */
  icon?: FieldId;
  /** 何が分かるかの短い説明（2026-12-14 UI改修・予期の導線） */
  desc?: string;
  summary?: EntranceSummaryItem[];
  /** 横幅いっぱい（「まちを並べて見る」の入口。2026-12-19） */
  wide?: boolean;
}

/**
 * 入口画面（4カード：まち／行政／議会／くらし）用のリンクカード。
 * 2026-12-14 UI改修（UIプロトタイプに準拠）：絵・分野名・何が分かるかの説明・右矢印を並べ、枠全体をリンクにする。
 * 中身の要約（0-1〜0-4。content-spec-v1.md §7.15）は運営者裁定②で残す。
 * 並び順はENTRANCE_TABS配列順・summary配列順であって優劣ではない（D-4/D-6/D-12）。
 * 要約は事実の文字列のみで、強調色・信号色・順位バッジ・矢印色分け等は付けない。
 */
export function EntranceCard({ href, label, icon, desc, summary, wide }: EntranceCardProps) {
  return (
    <Link href={href} className={wide ? "ui-tile ui-tile-wide" : "ui-tile"}>
      {icon && <FieldIcon id={icon} />}
      <div className="min-w-0">
        <h3>{label}</h3>
        {desc && <p>{desc}</p>}
        {summary && summary.length > 0 && (
          <ul>
            {summary.map((item) => (
              <li key={item.label}>{item.label}{t("ui-label-sep")}{item.value}</li>
            ))}
          </ul>
        )}
      </div>
      <Arrow />
    </Link>
  );
}
