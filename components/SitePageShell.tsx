import { noBreakAfterDot } from "@/lib/text";
import { SiteFooter } from "@/components/SiteFooter";
import { SiteHeader } from "@/components/SiteHeader";

// components/SitePageShell.tsx
// 文書ページ（about/data/corrections）の共通の器。トップ（app/page.tsx）と同じ
// ヘッダー・フッターVI（navy/teal 系・mock実測）を使い回す。本文は各ページが children で渡す。
// フッターは components/SiteFooter.tsx（自治体ページ・検索と共通）。「訂正・お問い合わせ」導線を
// 置く（Gate 4・spec B-1）。

const INK = "#173737"; // UIプロトタイプの見出しの色

export function SitePageShell({
  title,
  children,
  wide = false,
}: {
  title: string;
  children: React.ReactNode;
  /** 広い本文（複数のまちを並べるページ app/compare。文書ページは狭いまま） */
  wide?: boolean;
}) {
  return (
    <div>
      <SiteHeader />

      <main id="main" tabIndex={-1} className={`focus:outline-none ui mx-auto w-[90%] ${wide ? "max-w-5xl" : "max-w-3xl"} pb-8 pt-10`}>
        <h1 className="text-[26px] font-bold sm:text-[36px]" style={{ color: INK }}>{title}</h1>
        <div className="mt-8">{children}</div>
      </main>

      <SiteFooter />
    </div>
  );
}

// 文書ページ本文の共通パーツ（見出し・段落・区切り）。
export function DocSection({ heading, id, children }: { heading?: string; id?: string; children: React.ReactNode }) {
  return (
    <section id={id} className="mt-10 scroll-mt-6 first:mt-0">
      {heading && (
        <h2 className="text-xl font-bold sm:text-2xl" style={{ color: INK }}>{heading}</h2>
      )}
      <div className="mt-4 space-y-4 text-base leading-relaxed" style={{ color: "#182f39" }}>
        {noBreakAfterDot(children)}
      </div>
    </section>
  );
}
