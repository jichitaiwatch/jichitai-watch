import { SITE_NAME, SITE_URL } from "@/lib/site";
import { LOCALE, localePath } from "@/lib/locale";
import { t } from "@/lib/i18n";

// components/JsonLd.tsx
// 検索エンジン向けの構造化データ（JSON-LD）。docs/search-visibility-plan-20261221.md 案D（2026-12-21 運営者了承）。
// - 画面に出ている事実（パンくずの組・サイト名）だけを書く。評価・順位・数値は書かない（D-4/D-6）。
// - 静的書き出しのまま、ページの HTML に <script type="application/ld+json"> を置くだけ（D-10）。
// - サーバーコンポーネント（"use client" を持たない）。

/** サイト内のパス（"/gifu-pref"）を、いまの言語版の絶対 URL にする */
export function absUrl(path: string): string {
  const p = localePath(path, LOCALE);
  return p === "/" ? SITE_URL : `${SITE_URL}${p}`;
}

function LdScript({ data }: { data: object }) {
  // "<" を逃がす（中身に </script> が現れても script が閉じないように）
  const json = JSON.stringify(data).replace(/</g, "\\u003c");
  return <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: json }} />;
}

/** パンくず（BreadcrumbList）。画面のパンくずと同じ組。最後の段（現在地）は URL を持たない */
export function BreadcrumbJsonLd({ items }: { items: { label: string; href?: string }[] }) {
  if (items.length < 2) return null;
  return (
    <LdScript
      data={{
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        itemListElement: items.map((item, i) => ({
          "@type": "ListItem",
          position: i + 1,
          name: item.label,
          ...(item.href && i < items.length - 1 ? { item: absUrl(item.href) } : {}),
        })),
      }}
    />
  );
}

/** トップだけ：サイト名（WebSite）と運営の名前（Organization） */
export function SiteJsonLd() {
  return (
    <LdScript
      data={{
        "@context": "https://schema.org",
        "@graph": [
          {
            "@type": "WebSite",
            "@id": `${SITE_URL}/#website`,
            url: absUrl("/"),
            name: SITE_NAME,
            alternateName: LOCALE === "ja" ? ["Jichitai Watch", "jichitaiwatch.jp"] : ["自治体Watch", "jichitaiwatch.jp"],
            description: t("ui-site-description"),
            inLanguage: LOCALE,
            publisher: { "@id": `${SITE_URL}/#organization` },
          },
          {
            "@type": "Organization",
            "@id": `${SITE_URL}/#organization`,
            name: SITE_NAME,
            url: SITE_URL,
            logo: `${SITE_URL}/brand-logo.png`,
          },
        ],
      }}
    />
  );
}
