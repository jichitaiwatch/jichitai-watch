import { SiteFooter } from "@/components/SiteFooter";
import { SiteHeader } from "@/components/SiteHeader";
import { SurveyBox, type SurveyMsgs } from "@/components/SurveyBox";
import { getPrefectureBySlug } from "@/lib/prefectures";
import { t } from "@/lib/i18n";
import { LOCALE } from "@/lib/locale";
import { countMode, measurementOn, surveySitekey } from "@/lib/measure";

// app/[pref]/layout.tsx — 地域ページ・入口・4タブ・経年（/{pref}/**）共通のフッター。
// C-2 N-4：これらのページからトップ・検索・/about・/data・/corrections（訂正窓口・Gate 4）へ
// 到達できなかった導線欠落の解消。フッター本体は components/SiteFooter.tsx（文書ページ・検索と共通）。
// 県は動的セグメント [pref]（pre-launch-blockers #2・2026-10-17 D-24 の共通化。県の一覧は lib/prefectures.ts）。

// 任意の利用者アンケート（measurement-plan.md §3-4）は、本文とフッターのあいだに置く。入れ切り lib/measure.ts が off の本番には出さない。
function surveyMsgs(): SurveyMsgs {
  const opts = (q: number, n: number) => Array.from({ length: n }, (_, i) => t(`sv-q${q}-${i + 1}`));
  return {
    title: t("sv-title"),
    lead: t("sv-lead"),
    open: t("sv-open"),
    close: t("sv-close"),
    // 画面の並びは 目的 → 役立ち → 立場（2026-12-20 運営者）。key は D1 の列（q1＝立場・q2＝目的・q3＝役立ち）
    questions: [
      { key: "q2", label: t("sv-q2"), options: opts(2, 7) },
      { key: "q3", label: t("sv-q3"), options: opts(3, 4) },
      { key: "q1", label: t("sv-q1"), options: opts(1, 9) },
    ],
    note1: t("sv-note-1"),
    noteLink: t("ab-h-privacy"),
    note2: t("sv-note-2"),
    verify: t("sv-verify"),
    send: t("sv-send"),
    sending: t("sv-sending"),
    thanks: t("sv-thanks"),
    failed: t("sv-failed"),
  };
}

export default async function PrefLayout({ children, params }: { children: React.ReactNode; params: Promise<{ pref: string }> }) {
  const { pref } = await params;
  const prefCode = getPrefectureBySlug(pref)?.prefCode;
  const sitekey = surveySitekey();
  return (
    <>
      <SiteHeader />
      {children}
      {measurementOn() && prefCode && sitekey && (
        <SurveyBox prefCode={prefCode} sitekey={sitekey} mode={countMode()} lang={LOCALE} msgs={surveyMsgs()} />
      )}
      <SiteFooter />
    </>
  );
}
