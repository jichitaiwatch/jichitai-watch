import Image from "next/image";
import Link from "@/components/SiteLink";
import { t } from "@/lib/i18n";
import { LAST_UPDATED_ON, PUBLISHED_ON } from "@/lib/site-updates";
import { ymd } from "@/lib/ymd";

// components/SiteFooter.tsx
// サイト共通フッター（ヘッダー3項目相当＋訂正・お問い合わせ）。文書ページの共通の器
// （components/SitePageShell.tsx）から抽出し、自治体ページ（app/[pref]/layout.tsx）・
// 検索（app/search/layout.tsx）でも同一のものを使う（C-2 N-4：市区町村ページから
// 訂正窓口・検索・トップへ到達できなかった導線欠落の解消。Gate 4「訂正導線はフッター」）。
// VI は app/page.tsx / SitePageShell と同じ（navy/teal 系・mock実測）。サーバーコンポーネント。


export const SITE_NAV = [
  { label: t("ui-nav-search"), href: "/search" },
  { label: t("ui-nav-about"), href: "/about" },
  { label: t("ui-nav-data"), href: "/data" },
];

// サイトのロゴ（ページ上部・下部）。正式ロゴ（原本 design/brand/logo-official.png・2026-10-04運営者提供）を
// scripts/gen_site_images.py で切り抜き・縮小した public/brand-logo.png を表示する（ui-vi-handoff.md §4.11）。
// トップページ（app/page.tsx）もこの部品を使う。隣に「自治体Watch」の文字があるため、画像の代替テキストは空にして
// 読み上げの重複を避ける（以前は「自」の文字を描いていたため「自 自治体Watch」と読まれていた）。
export function Brand() {
  return (
    <span className="ui-brand">
      <Image src="/brand-logo.png" alt="" width={44} height={44} />
      <span>{t("ui-site-name")}</span>
    </span>
  );
}

/** dates：公開日と最終更新日を出す（トップ画面だけ。2026-12-17 運営者承認） */
export function SiteFooter({ dates = false }: { dates?: boolean }) {
  return (
    <footer className="ui-footer">
      <div className="ui-wrap">
        <Link href="/"><Brand /></Link>
        <nav aria-label={t("ui-aria-site-info")}>
          {SITE_NAV.map((n) => (
            <Link key={n.href} href={n.href}>{n.label}</Link>
          ))}
          <Link href="/corrections">{t("ui-nav-corrections")}</Link>
        </nav>
        <span>{t("ui-copyright")}</span>
        {dates && (
          <dl className="ui-dates">
            <div><dt>{t("ft-published")}</dt><dd>{ymd(PUBLISHED_ON)}</dd></div>
            <div><dt>{t("ft-last-updated")}</dt><dd>{ymd(LAST_UPDATED_ON)}</dd></div>
            <div><dd><Link href="/data#updates">{t("dt-h-updates")}</Link></dd></div>
          </dl>
        )}
      </div>
    </footer>
  );
}
