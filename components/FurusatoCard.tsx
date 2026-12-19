import { yenAmountMan } from "@/lib/format-units";
import { MoneyBig } from "@/components/FinanceOverviewCard";
import { t, tf } from "@/lib/i18n";

export interface FurusatoBlock {
  /** 総額（円）。画面は万円位まで（切り捨て）、正確値は「＋」の中 */
  amountYen: number;
  /** 一人あたり（円） */
  perCapitaYen: number;
  /** 補足の件数・人数ラベルと値（例「寄附件数」「10,689件」） */
  detailLabel: string;
  detailValue: string;
  /** 比較（全国順位の文言と類似団体平均）。省略時は一人あたり額のみ表示 */
  comparison?: { rankSuffix: string; averageText: string };
}
interface FurusatoCardProps {
  /** 当該自治体が受け入れた寄附 */
  intake: FurusatoBlock;
  /** 住民が他自治体へ行った寄附に伴う住民税（市町村民税分）の控除 */
  deduction: FurusatoBlock;
}

/**
 * ふるさと納税（UIプロトタイプ）：受入額と、住民税の控除額を、同じ形で上下に並べる。
 * 期間と対象が違うので、差し引き・収支は出さない。大小に評価色・矢印・評価語を付けない（D-4/D-6/D-18）。
 */
export function FurusatoCard({ intake, deduction }: FurusatoCardProps) {
  const block = (heading: string, period: string, b: FurusatoBlock) => (
    <div>
      <p>{heading}{t("ui-gap")}<span className="ui-small">{period}</span></p>
      <p className="ui-value"><MoneyBig thousandYen={Math.floor(b.amountYen / 1000)} /></p>
      <p className="ui-cmp">
        <span>{t("fu-per-resident")}{tf("p-yen", { amount: yenAmountMan(b.perCapitaYen) })}</span>{" "}
        {b.comparison && <><span>{b.comparison.rankSuffix}</span> <span>{b.comparison.averageText}</span></>}
      </p>
    </div>
  );
  return (
    <>
      {block(t("fu-intake"), t("fu-intake-period"), intake)}
      <hr className="ui-hr" />
      {block(t("fu-deduction"), t("fu-deduction-period"), deduction)}
      <p className="ui-notice">{t("fu-note-1")}</p>
    </>
  );
}

/** 「＋」の中：正確な金額・件数・人数 */
export function FurusatoDetails({ intake, deduction }: FurusatoCardProps) {
  const line = (heading: string, b: FurusatoBlock) => (
    <p>
      {tf("p-fu-exact", { heading, amount: b.amountYen.toLocaleString("ja-JP"), per: b.perCapitaYen.toLocaleString("ja-JP") })}{" "}
      {b.detailLabel}{t("ui-label-sep")}{b.detailValue}
    </p>
  );
  return (
    <>
      {line(t("fu-intake"), intake)}
      {line(t("fu-deduction"), deduction)}
      <p>{t("fu-note-2")}</p>
    </>
  );
}
