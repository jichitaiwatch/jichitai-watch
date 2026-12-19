import type { Metadata } from "next";
import "./globals.css";
import { SITE_NAME, SITE_URL } from "@/lib/site";
import { t } from "@/lib/i18n";
import { LOCALE } from "@/lib/locale";
import { WebAnalytics } from "@/components/WebAnalytics";
import { UsageCounter } from "@/components/UsageCounter";
import { countMode, measurementOn } from "@/lib/measure";

// metadataBase＝正規ホスト（lib/site.ts）。各ページの canonical はこの基準からの相対パスで書く（D-2）。
// canonical はここ（ルート）には置かない：置くと子ページへ継承され、全ページが "/" を正規URLと名乗ってしまう。
export const metadata: Metadata = {
  metadataBase: new URL(SITE_URL),
  title: SITE_NAME,
  description: t("ui-site-description"),
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang={LOCALE}>
      <body className="antialiased">
        {/* スキップリンクと言語の切り替えリンクは1つの塊（<>…</>）に入れる。塊を分けて並べると、後ろの {children} の
            位置がずれ、ページ内の部品の自動の id（useId）が変わってしまう（日本語版の出力を変えないため）。 */}
        <>
          {/* スキップリンク（WCAG 2.4.1・C-7。2026-10-03運営者裁定）。通常は非表示、Tabでフォーカスしたときだけ表示。
              飛び先は各ページに1つだけある <main id="main">。 */}
          <a
            href="#main"
            className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-md focus:bg-[var(--identity)] focus:px-4 focus:py-2 focus:text-base focus:font-bold focus:text-white"
          >
            {t("ui-skip-to-main")}
          </a>
          {/* 言語の切り替えリンクは、サイト共通のヘッダー（components/SiteHeader.tsx）に移した（2026-12-14 UI改修） */}
        </>
        {children}
        {/* アクセス解析（D-3）。トークン未設定・開発サーバーでは何も出さない（lib/analytics.ts）。 */}
        <WebAnalytics />
        {/* 操作の回数（measurement-plan.md §3-2）。入れ切り lib/measure.ts が off の本番には出さない */}
        {measurementOn() && <UsageCounter mode={countMode()} />}
      </body>
    </html>
  );
}
