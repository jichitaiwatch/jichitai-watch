import { t, tf } from "@/lib/i18n";
import { LOCALE } from "@/lib/locale";
import { personNameParts } from "@/lib/person-names";
import type { ItemView, SessionView } from "@/lib/giketsu";
import { VOTE_ORDER } from "@/lib/giketsu";
import { kaihaLabel } from "@/lib/party-labels";
import { GiketsuYear, type GiketsuLabels, type GiketsuSessionData, type GroupLabel } from "@/components/GiketsuItems";

// 議案と議決結果の1年分（サーバー側の部品）。表示と切り替えは GiketsuItems（画面側の部品）。
// 中立性の点検表（docs/giketsu-ui-design-draft-20261127.md §3。2026-11-28 運営者裁定で改訂）：
// 区分の順序・書式は全議案で同じ（lib/giketsu.ts の VOTE_ORDER）／集計値・順位を出さない／議決結果は原文のまま／
// 「記載なし」「読み取れず」を空欄や「—」に丸めない。区分ごとの色は運営者裁定で可（賛成と反対の両方に同じ強さの色）。

function tally(item: ItemView, groupLevel: boolean): string {
  const v = item.votes;
  if (v.type === "none") return t(groupLevel ? "gk-groups-none" : "gk-members-none");
  if (v.type === "kubun") return t("gk-kubun-unanimous");
  if (v.type === "counts") return tf("gk-counts-only", { detail: v.counts.map(([k, n]) => `${k} ${n}`).join(t("gk-sep-names")) });
  // 会派ごとのデータでは、数えているのは会派等（会派と無所属の1人1列）の数であって、議員の数ではない
  const detail = v.groups.map((g) => `${t(`v-${g.kind}`)} ${groupLevel ? tf("gk-unit-groups", { n: String(g.names.length) }) : g.names.length}`).join(t("gk-sep-names"));
  return v.plain ? tf("gk-no-against", { detail }) : detail;
}

// 文型の {x} の位置で前後に分ける（文型に出てこない印を使う）
function around(id: string, key: string, extra: Record<string, string> = {}): [string, string] {
  const s = tf(id, { ...extra, [key]: "\u0000" });
  const [a, b] = s.split("\u0000");
  return [a, b ?? ""];
}

function labels(): GiketsuLabels {
  let nameTpl: [string, string] | null = null;
  if (LOCALE === "en") {
    const s = tf("p-person-name", { romaji: "\u0001", kanji: "\u0000" });
    const [a, b] = s.slice(s.indexOf("\u0001") + 1).split("\u0000");
    nameTpl = [a, b];
  }
  return {
    kinds: VOTE_ORDER.map((k) => t(`v-${k}`)),
    titleOrig: t("gk-title-orig"),
    unreadableTitle: t("gk-title-unreadable"),
    noRecord: t("gk-mark-none"),
    otherSymbol: around("gk-mark-symbol", "s"),
    sourcePrefix: t("gk-source"),
    cols: [t("gk-col-no"), t("gk-col-title"), t("gk-col-result"), t("gk-col-votes")],
    filterBills: t("gk-filter"),
    tabBills: t("gk-tab-bills"),
    tabMembers: t("gk-tab-members"),
    memberSelect: t("gk-member-select"),
    memberFilter: t("gk-member-filter"),
    memberVoteCol: t("gk-member-vote"),
    memberGroup: around("gk-member-group", "group"),
    memberNote: t("gk-member-note"),
    memberEmpty: t("gk-member-empty"),
    groupSize: around("gk-group-size", "n"),
    groupMembersTitle: t("gk-gm-title"),
    nameTpl,
  };
}

const NO_GROUP = "会派の記載なし"; // 取り込み時に、資料の「-」（会派の記載なし）に付けた語

// 会派ごとのデータの名前：「無所属Ａ」は会派の名前ではないので、英語版は「Independent A」。会派名は party-labels の規則（政党名は英語、他は日本語のまま）
function groupLabel(g: string): GroupLabel {
  const m = g.match(/^(無所属)([A-EＡ-Ｅ])$/);
  if (m) { const k = kaihaLabel(m[1]); return { text: LOCALE === "en" ? `${k.text} ${m[2]}` : g, ja: LOCALE === "en" ? k.ja : true }; }
  const k = kaihaLabel(g);
  return { text: k.text, ja: k.ja };
}

export function GiketsuYearView({ areaCode, sessions, groupLevel = false }: { areaCode: string; sessions: SessionView[]; groupLevel?: boolean }) {
  const en = LOCALE === "en";
  const data: GiketsuSessionData[] = sessions.map((s) => ({
    label: s.label,
    anchor: s.anchor,
    source: [s.sourceKind, s.sourceFile].filter(Boolean).join(" / ") || t("gk-source-kind-none"),
    sourceUrl: s.sourceUrl,
    // 会派ごとのデータでは、名簿の行は会派名（人名ではないので、英語版でも訳さない）
    roster: s.roster.map((n) => (groupLevel ? { romaji: null, kanji: n, label: groupLabel(n) } : en ? personNameParts(areaCode, n) : { romaji: null, kanji: n })),
    sizes: s.sizes,
    groupMembers: s.groupMembers ? s.groupMembers.map((g) => ({ ...g, group: groupLabel(g.group) })) : null,
    // 会派名は資料の表記のまま（英語版でも訳さない）。記載なしは辞書の語
    groups: s.groups ? s.groups.map((g) => (g === null ? null : g === NO_GROUP ? { text: t("gk-group-none"), ja: false } : { text: g, ja: true })) : null,
    rows: s.items.map((it) => ({
      no: it.no,
      title: it.title || t(it.titleUntranscribed ? "gk-title-untranscribed" : "gk-no-title"),
      titleEn: en && it.titleEn ? it.titleEn : null,
      result: it.result ?? t(it.resultUntranscribed ? "gk-result-untranscribed" : "gk-no-result"),
      summary: tally(it, groupLevel),
      note: it.note,
      marks: it.marks,
      split: it.votes.type === "members" && !it.votes.plain,
    })),
  }));
  return <GiketsuYear sessions={data} labels={labels()} groupLevel={groupLevel} />;
}
