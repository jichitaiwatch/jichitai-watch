import Link from "@/components/SiteLink";
import { Breadcrumb, type BreadcrumbItem } from "@/components/Breadcrumb";
import { Chev } from "@/components/ui/Parts";
import { FieldIcon } from "@/components/FieldIcon";
import { t } from "@/lib/i18n";

// components/GovPageHead.tsx — 市町村・県のページの頭（2026-12-14 UI改修・UIプロトタイプに準拠）。
// パンくず、団体の名前と「市町村を変更」（行き先は県と市町村が並ぶ県のページ＝運営者裁定⑰）、
// 4つのタブの列（選んでいるタブは太字と下線）。タブの並びは固定の順で、評価の順ではない（D-4/D-6）。
// 色は --identity（市町村＝緑、県＝青。県のページは <main> に .gov-pref を付ける）。サーバーコンポーネント。

export interface GovTabLink {
  tab: string;
  label: string;
  href: string;
}

export function GovPageHead({
  breadcrumb,
  name,
  nameSuffix,
  changeHref,
  changeLabel,
  tabs,
  currentTab,
  titleAs = "h1",
  compare,
}: {
  /** 「まちを並べて見る」の入口（タブの列の右端。スマホは下の段）。市町村のページだけ（2026-12-19 運営者の指示） */
  compare?: { href: string; label: string };
  breadcrumb: BreadcrumbItem[];
  name: string;
  /** 見出しの読み上げにだけ足す語（例：タブの名前）。画面には出さない */
  nameSuffix?: string;
  changeHref: string;
  changeLabel: string;
  tabs?: GovTabLink[];
  currentTab?: string;
  /** ページの大見出しが別にあるとき（推移のページ）は "p" */
  titleAs?: "h1" | "p";
}) {
  return (
    <div>
      <Breadcrumb items={breadcrumb} />
      <div className="ui-title">
        {titleAs === "h1" ? (
          <h1>
            {name}
            {nameSuffix && <span className="sr-only"> {nameSuffix}</span>}
          </h1>
        ) : (
          <p className="ui-name">{name}</p>
        )}
        <Link href={changeHref}>
          {changeLabel}
          <Chev />
        </Link>
      </div>
      {tabs && tabs.length > 0 && (
        <div className={compare ? "ui-tabrow" : undefined}>
          <nav aria-label={t("gv-tabs")} className="ui-tabs">
            {tabs.map((x) => (
              <Link key={x.tab} href={x.href} aria-current={x.tab === currentTab ? "page" : undefined}>
                {x.label}
              </Link>
            ))}
          </nav>
          {compare && (
            <Link href={compare.href} className="ui-mc-entry">
              <FieldIcon id="compare" />
              {compare.label}
            </Link>
          )}
        </div>
      )}
    </div>
  );
}
