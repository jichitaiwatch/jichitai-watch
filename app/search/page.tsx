"use client";

// app/search/page.tsx
//
// 検索結果ページ（/search#q=…）。検索語は「#」以降で受ける（外へ送られない。D-5）。旧形式の /search?q=… も読む。docs/frontend-architecture.md §7 の実装仕様に準拠。
// - 索引は data/search_index.json（scripts/gen_search_index.py が生成）をimport。DB不要・
//   output:'export' 整合（§7.0/§7.4）。実行時は入力を正規化して索引を全走査するのみ。
// - マッチ評価は §7.1 の機械的順序（完全→前方→部分。読みカナ/ローマ字は索引キーに含むため
//   完全一致段で拾える）。異体字辞書(§7.1-3)・誤字候補(§7.1-6)はV1対象外（§7.5）。
// - 段内並び＝団体コード昇順（§7.1・D-6 中立性。総合スコア・順位付けをしない）。
// - 同名（府中市＝東京都/広島県）は両方表示し都道府県で区別（§7.0・design/mock 同名の場合の処理）。
// - 公開スコープ外（published=false）は「準備中」表示（未公開分岐・ui-vi §2.6 正直さの担保）。
//   ただし、このビルドにページがある団体（試作ビルドの愛知・三重。app/search/layout.tsx が団体コードで渡す）は
//   「自治体ページ」としてリンクにする（2026-10-18 運営者裁定・launch-backlog.md L-9。公開用ビルドでは該当なし）。
//
// 見た目は UIプロトタイプの検索欄・市町村の一覧と同じ形（app/ui.css の .ui-search・.ui-results。2026-12-16 UI改修）。

import { Suspense, useMemo, useState, useSyncExternalStore } from "react";
import { useSearchExample, useSearchExtraPages } from "@/components/SearchExtraPages";
import { useSearchEnglish, type SearchEnglish } from "@/components/SearchEnglish";
import Link from "@/components/SiteLink";
import { Chev, SearchIcon } from "@/components/ui/Parts";
import { useSearchParams } from "next/navigation";
import searchIndex from "@/data/search_index.json";
import { normalizeSearchKey } from "@/lib/search-normalize";
import { useMsgs } from "@/components/MessagesProvider";
import { m, mf } from "@/lib/i18n-client";
import { count } from "@/lib/count";

interface SearchRecord {
  area_code: string;
  pref_code: string;
  level: "prefecture" | "municipality";
  name: string;
  pref_name: string;
  keys: string[];
  published: boolean;
  url: string | null;
  /** 英語版だけ：英語の名前（無い団体は undefined＝日本語の名前を lang="ja" で出す） */
  nameEn?: string;
  prefEn?: string;
}

/**
 * 英語版だけ：英語の名前と英語の検索キーを索引に重ねる（作業単位8）。日本語の名前・キーはそのまま残す
 * （英語版でも漢字・かな・統計局の形 Gifu-shi で探せる）。
 */
function withEnglish(index: SearchRecord[], en: SearchEnglish): SearchRecord[] {
  return index.map((r) => {
    const unit = r.level === "prefecture" ? en.prefs[r.pref_code] : en.units[r.area_code];
    return {
      ...r,
      keys: unit ? [...r.keys, ...unit.keys] : r.keys,
      nameEn: unit?.name,
      prefEn: en.prefs[r.pref_code]?.name,
    };
  });
}

const INDEX = (searchIndex as { data: SearchRecord[] }).data;

// マッチ段（数値が小さいほど厳密＝上位）。§7.1 の順序を数値化。
const TIER_EXACT = 1;
const TIER_PREFIX = 2;
const TIER_PARTIAL = 3;

function tierOf(rec: SearchRecord, q: string): number | null {
  if (rec.keys.some((k) => k === q)) return TIER_EXACT;
  if (rec.keys.some((k) => k.startsWith(q))) return TIER_PREFIX;
  if (rec.keys.some((k) => k.includes(q))) return TIER_PARTIAL;
  return null;
}

interface Hit {
  rec: SearchRecord;
  tier: number;
}

function runSearch(rawQuery: string, index: SearchRecord[]): Hit[] {
  const q = normalizeSearchKey(rawQuery);
  if (!q) return [];
  const hits: Hit[] = [];
  for (const rec of index) {
    const tier = tierOf(rec, q);
    if (tier !== null) hits.push({ rec, tier });
  }
  // 段昇順 → 団体コード昇順（§7.1）
  hits.sort((a, b) => a.tier - b.tier || a.rec.area_code.localeCompare(b.rec.area_code));
  return hits;
}

function ResultCard({ rec }: { rec: SearchRecord }) {
  const msgs = useMsgs();
  // 英語版：英語の名前があれば英語、無ければ日本語の名前に lang="ja" を付ける。日本語版は従来どおり
  const english = rec.prefEn !== undefined;
  const prefName = english ? rec.prefEn : rec.pref_name;
  const name = !english ? rec.name : rec.nameEn ?? <span lang="ja">{rec.name}</span>;
  const inner = (
    <span>
      {rec.level === "municipality" && <small>{prefName}</small>}
      <b>{name}</b>
    </span>
  );
  // 未公開：リンクにしない（飛び先が無い）。「準備中」と書く。
  return (
    <li>
      {rec.published && rec.url ? (
        <Link href={rec.url} onClick={() => count("search", rec.area_code)}>{inner}<Chev /></Link>
      ) : (
        <div>{inner}<em>{m(msgs, "val-in-preparation")}</em></div>
      )}
    </li>
  );
}

function subscribeHash(onChange: () => void) {
  window.addEventListener("hashchange", onChange);
  return () => window.removeEventListener("hashchange", onChange);
}

function SearchResults() {
  const params = useSearchParams();
  const initialQ = params.get("q") ?? ""; // 旧形式（/search?q=…）への互換。新しい導線は「#」以降を使う。
  // 検索語は「#q=…」で受ける。「#」以降は静的書き出しの段階では存在せず、ブラウザ上でのみ読める（表示後に反映）。
  const hash = useSyncExternalStore(subscribeHash, () => window.location.hash, () => "");
  const hashQ = new URLSearchParams(hash.replace(/^#/, "")).get("q");
  // 利用者が入力欄を触るまでは、アドレス由来の語を表示する。触ったあとは入力欄の値が優先。
  const [typed, setQuery] = useState<string | null>(null);
  const query = typed ?? hashQ ?? initialQ;

  const msgs = useMsgs();
  const extra = useSearchExtraPages();
  const english = useSearchEnglish();
  const jaExample = useSearchExample();
  const example = english ? english.example : jaExample;
  const index = useMemo(() => {
    const base =
      Object.keys(extra).length === 0
        ? INDEX
        : INDEX.map((r) => (extra[r.area_code] ? { ...r, published: true, url: extra[r.area_code] } : r));
    return english ? withEnglish(base, english) : base;
  }, [extra, english]);
  const hits = useMemo(() => runSearch(query, index), [query, index]);

  const prefs = hits.filter((h) => h.rec.level === "prefecture");
  const munis = hits.filter((h) => h.rec.level === "municipality");

  // 同名（正規化名称が2件以上）の市町村がいるか（§7.0 同名両掲の注記）
  const nameCount = new Map<string, number>();
  for (const h of munis) {
    const key = normalizeSearchKey(h.rec.name);
    nameCount.set(key, (nameCount.get(key) ?? 0) + 1);
  }
  const hasDuplicateName = [...nameCount.values()].some((c) => c >= 2);

  const trimmed = query.trim();
  const hasResults = hits.length > 0;

  return (
    <main id="main" tabIndex={-1} className="ui-wrap ui-find-page focus:outline-none">
      <h1 className="ui-find-h1">{m(msgs, "ui-nav-search")}</h1>
      <div className="ui-search">
        <SearchIcon />
        <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder={m(msgs, "sr-placeholder")} aria-label={m(msgs, "sr-input-label")} />
        {query && (
          <button type="button" onClick={() => setQuery("")} aria-label={m(msgs, "sr-clear")} className="is-clear">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true"><path d="m6 6 12 12M18 6 6 18" /></svg>
          </button>
        )}
      </div>

      <p className="sr-only" role="status">{trimmed ? mf(msgs, "p-sr-results", { q: trimmed }) : ""}</p>
      {trimmed === "" ? (
        <p className="ui-find-note">{mf(msgs, "p-sr-hint", { example })}</p>
      ) : !hasResults ? (
        <div className="ui-find-note">
          <p><b>{m(msgs, "sr-none")}</b></p>
          <p>{m(msgs, "sr-none-tip")}</p>
        </div>
      ) : (
        <>
          {hasDuplicateName && <p className="ui-find-note">{m(msgs, "sr-dup")}</p>}
          {[{ id: "sr-prefs", list: prefs }, { id: "sr-munis", list: munis }].map((g) => g.list.length > 0 && (
            <section key={g.id}>
              <div className="ui-psub">
                <h2>{m(msgs, g.id)}<small>{mf(msgs, "p-fu-count", { n: `${g.list.length}` })}</small></h2>
              </div>
              <ul className="ui-results">
                {g.list.map((h) => <ResultCard key={h.rec.area_code} rec={h.rec} />)}
              </ul>
            </section>
          ))}
          <p className="ui-find-note">{m(msgs, "sr-narrow-1")}<br />{m(msgs, "sr-narrow-2")}</p>
        </>
      )}
    </main>
  );
}

export default function SearchPage() {
  const msgs = useMsgs();
  return (
    <Suspense
      fallback={
        <main id="main" tabIndex={-1} className="ui-wrap ui-find-page focus:outline-none">
          {/* 静的HTMLにもh1を持たせる（C-7）。水和後は SearchResults の h1 に置き換わる */}
          <h1 className="ui-find-h1">{m(msgs, "ui-nav-search")}</h1>
          <p className="ui-find-note">{m(msgs, "sr-loading")}</p>
        </main>
      }
    >
      <SearchResults />
    </Suspense>
  );
}
