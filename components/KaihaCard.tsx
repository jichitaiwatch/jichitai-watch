import { t, tf } from "@/lib/i18n";
import { nameLabelNode } from "@/components/PersonName";
import { kaihaLabel } from "@/lib/party-labels";

interface KaihaCardProps {
  status: "有" | "無" | "確認できず";
  list: { name: string; count: number }[] | null;
  /** 会派としては未確定だが判明している参考情報（例：党派別内訳）。注記としてのみ表示する */
  note?: string;
}

const COLORS = ["#79ab93", "#8cc0da", "#d9a097", "#8aa3c6", "#b3c783", "#b29bc2", "#dcb87f", "#93c7c6", "#c9a1b5", "#a9a27d"];
const NONE = "#b3bdb9";
/** i 番目の会派の色。灰色は会派に属さない議員だけ */
const inkOf = (names: string[], i: number) => (/^(会派に属さない|無所属(議員)?$)/.test(names[i]) ? NONE : COLORS[i % COLORS.length]);

/**
 * 会派別の人数（UIプロトタイプの横棒）。棒の長さは、いちばん人数の多い会派を100%にする。
 * 色は会派を見分けるための色で、並び順に機械的に割り当てる（2026-12-16 運営者指示で復活。以前の色を淡くしたもの。
 * 党派の色・良し悪しの色ではない。D-4/D-6/D-18）。会派に属さない議員は灰色。並びは資料の並び。
 * 「無」（会派を組んでいない）と「確認できず」を分けて書く（content-spec §7.10・D-25）。
 */
export function KaihaCard({ status, list, note }: KaihaCardProps) {
  if (status !== "有" || !list) {
    const none = status === "無";
    return (
      <>
        <p><b>{t(none ? "kh-none" : "kh-unconfirmed")}</b></p>
        {!none && <p>{t("kh-not-found")}</p>}
        {note && <p className="ui-note">{note}</p>}
      </>
    );
  }
  const max = Math.max(...list.map((e) => e.count), 1);
  return (
    <div className="ui-bars ui-bars-group">
      {list.map((e, i) => (
        <div key={`${i}-${e.name}`}>
          <span>{nameLabelNode(kaihaLabel(e.name))}</span>
          <div className="ui-track" aria-hidden="true"><i style={{ width: `${((e.count / max) * 100).toFixed(1)}%`, background: inkOf(list.map((x) => x.name), i) }} /></div>
          <b>{tf("p-people", { n: `${e.count}` })}</b>
        </div>
      ))}
    </div>
  );
}
