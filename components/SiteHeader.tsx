import Link from "@/components/SiteLink";
import { Brand, SITE_NAV } from "@/components/SiteFooter";
import { LanguageLink } from "@/components/LanguageLink";
import { BILINGUAL } from "@/lib/locale";
import { pageTitle } from "@/lib/site";
import { t, tf } from "@/lib/i18n";

// components/SiteHeader.tsx — サイト共通のヘッダー（2026-12-14 UI改修・UIプロトタイプに準拠）。
// 左にロゴ、右に「自治体を探す・自治体Watchとは・データについて」と言語の切り替え。
// トップ（app/page.tsx）・文書ページ（SitePageShell）・検索（app/search/layout.tsx）・
// 自治体のページ（app/[pref]/layout.tsx）の全部で同じものを使う。サーバーコンポーネント。
// 言語の切り替えは日本語版と英語版をまとめて作ったときだけ出す（lib/locale.ts の BILINGUAL）。

export function SiteHeader() {
  return (
    <header className="border-b border-[var(--rule)]">
      {/* 2026-12-15 UI改修(5)：スマホは2段（1段目＝ロゴと言語の切り替え、2段目＝メニュー）。PC は1段（ロゴ｜メニュー｜言語） */}
      <div className="ui-wrap ui-header">
        <Link href="/" className="ui-logo"><Brand /></Link>
        <nav aria-label={t("ui-aria-main-nav")} className="ui-nav">
          {SITE_NAV.map((n) => (
            <Link key={n.href} href={n.href} className="hover:underline underline-offset-4">{n.label}</Link>
          ))}
        </nav>
        {BILINGUAL && (
          <div className="ui-lang">
            <LanguageLink
              inline
              native={t("ui-lang-switch-native")}
              paren={tf("p-lang-switch-paren", { x: t("ui-lang-switch-local") })}
              label={t("ui-aria-lang-switch")}
              notFoundTitle={pageTitle(t("ui-404-title"))}
            />
          </div>
        )}
      </div>
    </header>
  );
}
