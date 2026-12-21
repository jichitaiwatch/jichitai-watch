import Link from "@/components/SiteLink";
import { Chev } from "@/components/ui/Parts";
import { t } from "@/lib/i18n";
import { BreadcrumbJsonLd } from "@/components/JsonLd";

// components/Breadcrumb.tsx
// パンくず（ui-vi-handoff §2.5「各段はリンク・任意階層へジャンプ」／§0.8.4「入口名・カテゴリ名の段を増やす」）。
// 最後の段（現在地）はリンクにせず aria-current="page"。形はUIプロトタイプ（区切りは線の矢印）。
// サーバーコンポーネント（"use client" を持たない。output:'export' 整合）。

export interface BreadcrumbItem {
  label: string;
  /** 省略時は現在地（リンクにしない） */
  href?: string;
}

export function Breadcrumb({ items }: { items: BreadcrumbItem[] }) {
  return (
    <nav aria-label={t("ui-aria-breadcrumb")} className="ui-crumb">
      <ol>
        {items.map((item, i) => {
          const isLast = i === items.length - 1;
          return (
            <li key={`${i}-${item.label}`}>
              {item.href && !isLast ? <Link href={item.href}>{item.label}</Link> : <span aria-current={isLast ? "page" : undefined}>{item.label}</span>}
              {!isLast && <Chev />}
            </li>
          );
        })}
      </ol>
      {/* 検索エンジン向けの同じ組（JSON-LD）。nav の最後に置く（ほかの部品の位置を変えないため） */}
      <BreadcrumbJsonLd items={items} />
    </nav>
  );
}
