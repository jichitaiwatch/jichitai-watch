import { Fragment, type ReactNode } from "react";
import Link from "@/components/SiteLink";
import { Arrow, Mark, type MarkId } from "@/components/ui/Parts";
import { formatSince, type UnderReviewEntry } from "@/lib/under-review";
import { t } from "@/lib/i18n";

interface MetricCardProps {
  /** 見出し（指標名） */
  title: string;
  /** 見出しの左の線画（学校・医療。UIプロトタイプ） */
  mark?: MarkId;
  /** 見出しの右に出す時点（無ければ出さない） */
  periodLabel?: string;
  /** 「推移を見る」の行き先（見出しの横の小さなリンク） */
  trendHref?: string;
  /** 横幅いっぱい */
  wide?: boolean;
  /** 比べる相手の選択欄を見出しの右に置くカード */
  pick?: boolean;
  updateFrequency: string;
  source: string;
  sourceUrl?: string;
  /** 出典が複数あるとき・団体ごとに違うときの名前とリンク（lib/source-links.ts）。あれば source・sourceUrl より優先 */
  sourceLinks?: { label: string; url?: string }[];
  updatedDate: string;
  /** データ取得日（Gate 4）。無ければ非表示 */
  fetchedDate?: string;
  /** Gate 4: 期限超過（次回更新予定＋猶予を過ぎた）。畳まずに出す */
  stale?: boolean;
  /** 誤りの指摘を受けて確認中（lib/under-review.ts）。畳まずに出す。数値は非表示にしない */
  underReview?: UnderReviewEntry;
  note?: string;
  /** 自治体Watchが加工した値か（§4.5 I3）。出典の行に「自治体Watchが加工して作成」を出す */
  processed?: boolean;
  /** 「＋」の中の詳しい説明（定義・内訳・県内と全国の件数など。カードごと） */
  details?: ReactNode;
  children: ReactNode;
}

/**
 * 全カード共通の枠。形はUIプロトタイプ（2026-12-15 運営者指示「UIプロトタイプが正」）：
 * 見出し・時点・「推移を見る」→ 中身 → 下端の1行（出典）。1行を押すと、詳しい説明・更新頻度・取得日が開く。
 * 出典名の1行は常に出す（運営者裁定⑧）。長い注意書きはすべて「＋」の中（2026-12-15 運営者指示）。
 */
export function MetricCard({
  title,
  mark,
  periodLabel,
  trendHref,
  wide,
  pick,
  updateFrequency,
  source,
  sourceUrl,
  sourceLinks,
  updatedDate,
  fetchedDate,
  stale,
  underReview,
  note,
  processed,
  details,
  children,
}: MetricCardProps) {
  return (
    <article className={["ui-card", wide && "ui-wide", pick && "ui-card-pick"].filter(Boolean).join(" ")}>
      <header className="ui-cap">
        <h3>
          {mark && <Mark k={mark} className={`ui-mark ui-mark-${mark}`} />}
          {title}
        </h3>
        {(periodLabel || trendHref) && (
          <div className="ui-cap-r">
            {periodLabel && <span className="ui-small">{periodLabel}</span>}
            {trendHref && (
              <Link href={trendHref} data-count="trend" className="ui-trend" aria-label={`${title}${t("ui-label-sep")}${t("db-trend")}`}>
                {t("db-trend")}
                <Arrow />
              </Link>
            )}
          </div>
        )}
      </header>

      {underReview && (
        <p role="note" className="ui-review">
          {t("frame-review-1")}{formatSince(underReview.since)}{t("frame-review-2")}
          <Link href="/corrections" className="underline underline-offset-2">{t("ui-nav-corrections")}</Link>
          {t("frame-review-3")}
        </p>
      )}
      {stale && <p className="ui-review">{t("frame-stale")}</p>}

      <div className="ui-inside">{children}</div>

      <details className="ui-fold">
        <summary>
          <span>
            {t("frame-source-short")}
            {(sourceLinks ?? [{ label: source, url: sourceUrl }]).map((s, i) => (
              <Fragment key={s.label}>
                {i > 0 && t("ui-list-sep")}
                {s.url ? (
                  <a href={s.url} data-count="source" target="_blank" rel="noreferrer">
                    {s.label}
                    {/* 英語版だけ：リンク先は日本語のページ（日本語版は空） */}
                    {t("frame-ja-page")}
                  </a>
                ) : (
                  s.label
                )}
              </Fragment>
            ))}
            {processed && <>{t("ui-list-sep")}{t("frame-processed")}</>}
            <span className="sr-only"> {t("frame-details")}</span>
          </span>
        </summary>
        <div className="ui-foldbody">
          {details}
          {note && <p>{note}</p>}
          <p className="ui-meta">
            <span>{t("frame-freq")}{updateFrequency}</span>
            <span>{t("frame-updated")}{updatedDate}</span>
            {fetchedDate && <span>{t("frame-fetched")}{fetchedDate}</span>}
          </p>
        </div>
      </details>
    </article>
  );
}
