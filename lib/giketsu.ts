// lib/giketsu.ts
//
// 議案と議決結果（content-spec §7.9・docs/giketsu-ui-design-draft-20261127.md）。ビルド時に data/giketsu/21/<area_code>.json を読み、
// 年ごと（会期の暦年）のページ用の軽い形にする。2MB級の JSON を画面の JS に入れない（D-10）。サーバー側でだけ使う。
// 中立性（D-4/D-6）：賛否の区分は固定の順・同じ書式で並べ、集計値（回数・率・順位）は作らない。議決結果は原文どおり。
// 欠損（D-25）：議員別の記載が無い議案は「記載なし」、読み取れなかったマスは「読み取れず」と出す。推定で埋めない。
import { existsSync, readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";

const ROOT = join(process.cwd(), "data", "giketsu");

type RawVote = { orig?: string | null; std: string | null };
type RawItem = {
  /** 県議会：資料の区分（全一＝全会一致、賛多＝賛成多数、継続＝継続審査 など）。賛否が会派ごとのデータだけ */
  kubun?: string;
  no?: string; title?: string; title_ocr?: string; result_ocr?: string; date?: string | null; result_orig?: string | null; result?: string | null; note?: string | null;
  counts?: Record<string, number> | null; votes?: Record<string, RawVote> | null;
};
type RawMember = { seat: number | string; name: string | null; vacant?: boolean; group?: string | null };
type RawSession = {
  label: string; year?: number | string | null; members?: RawMember[]; items: RawItem[];
  source?: { file?: string; kind?: string; url?: string; page_url?: string };
  /** 県議会：資料の「会派等所属議員」の表（会派・議員数・所属議員名） */
  group_members?: { group: string; count: number | null; names: string[] }[] | null;
};
type RawCouncil = { area_code: string; council: string; legend_note?: string; granularity?: string; roster_verified?: boolean; sessions: RawSession[] };

/** 賛否の区分の固定順（全議案で同じ。反対だけを目立たせない）。
 * 読み取れず＝マスの記号を判読できなかった（"?"）・std が無く記号も無い。
 * その他の記号＝記号は読めたが、資料の凡例に意味の説明が無い（郡上の「／」など）。意味を推定せず、記号をそのまま出す（D-25） */
export const VOTE_ORDER = ["賛成", "反対", "棄権", "欠席", "欠席等", "退席", "除斥", "議長", "読み取れず", "その他の記号"] as const;
const OTHER = VOTE_ORDER.indexOf("その他の記号");
function kindIx(v: RawVote): number {
  if (v.std) { const i = (VOTE_ORDER as readonly string[]).indexOf(v.std); return i >= 0 ? i : VOTE_ORDER.indexOf("読み取れず"); }
  const o = (v.orig ?? "").trim();
  return o && o !== "?" && o !== "？" ? OTHER : VOTE_ORDER.indexOf("読み取れず");
}
export type VoteKind = (typeof VOTE_ORDER)[number];
export type VoteGroup = { kind: VoteKind; names: string[] };

export type ItemView = {
  no: string;
  title: string;
  titleEn: string | null;
  result: string | null;
  note: string | null;
  /** members＝議員別あり（会派ごとのデータでは、会派ごと）／counts＝件数のみ／kubun＝賛否の記録は無く、資料の区分だけ（全会一致など）／none＝記載なし */
  votes: { type: "members"; groups: VoteGroup[]; plain: boolean } | { type: "counts"; counts: [string, number][] } | { type: "kubun"; unanimous: boolean } | { type: "none" };
  /** 件名・議決結果が画像の資料で、まだ転記していない（OCR の読みだけがあり、確かめていない）。「記載なし」と区別する */
  titleUntranscribed: boolean;
  resultUntranscribed: boolean;
  /** 名簿の順に1人1字：VOTE_ORDER の番号（"0"〜"8"）、記載なしは "-"、意味の説明が無い記号はその記号。行を開いたときの議員ごとの表示に使う（2026-11-28 運営者指示） */
  marks: string;
};
export type SessionView = {
  label: string; anchor: string; sourceKind: string | null; sourceFile: string | null; sourceUrl: string | null; items: ItemView[];
  /** 会期の名簿（欠員の議席を除く・資料の並び） */
  roster: string[];
  /** 名簿の各議員の会派（資料に会派の記載がある会期だけ。無い会期は null。推定で補わない＝D-25） */
  groups: (string | null)[] | null;
  /** 名簿の各行の人数（会派ごとのデータで、行＝会派のとき。資料の「議員数」） */
  sizes: (number | null)[] | null;
  /** 会派と所属議員の表（県議会。資料の「会派等所属議員」） */
  groupMembers: { group: string; count: number | null; names: string[] }[] | null;
};
export type YearView = { year: number; sessions: SessionView[]; itemCount: number };

const ERA: Record<string, number> = { 令和: 2018, 平成: 1988 };
const Z = (s: string) => s.replace(/[０-９]/g, (c) => String.fromCharCode(c.charCodeAt(0) - 0xfee0));

/** 会期の暦年。①year キー ②ラベル ③議案の日付の最頻の年。決められなければ null（推定しない）。scripts/giketsu/session_year.py と同じ規則 */
export function sessionYear(s: RawSession): number | null {
  if (typeof s.year === "number") return s.year;
  if (typeof s.year === "string" && /^\d+$/.test(Z(s.year))) return Number(Z(s.year));
  const fromText = (x: string): number | null => {
    const z = Z(x);
    let m = z.match(/(20\d\d)年/);
    if (m) return Number(m[1]);
    m = z.match(/(令和|平成)(元|\d+)年/);
    return m ? ERA[m[1]] + (m[2] === "元" ? 1 : Number(m[2])) : null;
  };
  const a = fromText(s.label);
  if (a) return a;
  const ys = new Map<number, number>();
  for (const it of s.items) {
    const d = Z(it.date ?? "");
    const y = fromText(d) ?? (/^(20\d\d)/.test(d) ? Number(d.slice(0, 4)) : null);
    if (y) ys.set(y, (ys.get(y) ?? 0) + 1);
  }
  let best: number | null = null;
  for (const [y, n] of ys) if (best === null || n > (ys.get(best) ?? 0)) best = y;
  return best;
}

let _en: Record<string, string> | null = null;
function titleEn(title: string): string | null {
  if (!_en) _en = JSON.parse(readFileSync(join(ROOT, "title_en", "titles_en.json"), "utf-8"));
  return _en![title] ?? null;
}

const cache = new Map<string, RawCouncil | null>();
function load(areaCode: string): RawCouncil | null {
  if (cache.has(areaCode)) return cache.get(areaCode)!;
  const f = join(ROOT, areaCode.slice(0, 2), `${areaCode}.json`);
  const d = existsSync(f) ? (JSON.parse(readFileSync(f, "utf-8")) as RawCouncil) : null;
  cache.set(areaCode, d);
  return d;
}

/** 議案データのある団体の area_code 一覧 */
export function giketsuAreaCodes(prefCode = "21"): string[] {
  const dir = join(ROOT, prefCode);
  return existsSync(dir) ? readdirSync(dir).filter((n) => /^\d{6}\.json$/.test(n)).map((n) => n.slice(0, 6)) : [];
}
export function hasGiketsu(areaCode: string): boolean { return load(areaCode) !== null; }

export function giketsuYears(areaCode: string): { year: number; sessions: number; items: number }[] {
  const d = load(areaCode);
  if (!d) return [];
  const m = new Map<number, { sessions: number; items: number }>();
  for (const s of d.sessions) {
    const y = sessionYear(s);
    if (y === null) continue;
    const e = m.get(y) ?? { sessions: 0, items: 0 };
    e.sessions += 1; e.items += s.items.length; m.set(y, e);
  }
  return [...m].map(([year, v]) => ({ year, ...v })).sort((a, b) => b.year - a.year);
}

export function giketsuMeta(areaCode: string) {
  const d = load(areaCode);
  return d ? { council: d.council, legendNote: d.legend_note ?? "", resultOnly: (d.granularity ?? "").includes("のみ（議員別の賛否なし）"), groupLevel: (d.granularity ?? "").includes("議案×会派") } : null;
}

function voteView(it: RawItem, members: RawMember[]): ItemView["votes"] {
  if (it.votes && Object.keys(it.votes).length > 0) {
    const bySeat = new Map(members.map((m) => [String(m.seat), m]));
    const buckets = new Map<VoteKind, string[]>();
    for (const [k, v] of Object.entries(it.votes)) {
      const m = bySeat.get(k);
      if (m?.vacant) continue; // 欠員の議席は議員ではない
      const name = m ? (m.name ?? "") : k; // 議席番号で引けなければ、キーが氏名。
      const key: VoteKind = VOTE_ORDER[kindIx(v)];
      (buckets.get(key) ?? buckets.set(key, []).get(key)!).push(name);
    }
    // 名簿の順（資料の並び）のまま。五十音順・人数順に並べ替えない
    const order = new Map(members.map((m, i) => [m.name ?? "", i]));
    const groups = VOTE_ORDER.filter((k) => buckets.has(k)).map((kind) => ({ kind, names: buckets.get(kind)!.sort((a, b) => (order.get(a) ?? 1e9) - (order.get(b) ?? 1e9)) }));
    const plain = groups.every((g) => g.kind === "賛成" || g.kind === "議長");
    return { type: "members", groups, plain };
  }
  if (it.counts && Object.keys(it.counts).length > 0) return { type: "counts", counts: Object.entries(it.counts) };
  if (it.kubun === "全一") return { type: "kubun", unanimous: true };
  return { type: "none" };
}

export function giketsuYear(areaCode: string, year: number): YearView | null {
  const d = load(areaCode);
  if (!d) return null;
  const sessions: SessionView[] = [];
  let n = 0;
  d.sessions.forEach((s, i) => {
    if (sessionYear(s) !== year) return;
    const members = s.members ?? [];
    // 名簿：議席番号のある会期は名簿の並び（欠員を除く）。名簿の無い会期（賛否のキーが氏名）は、キーの出てくる順
    const named = members.filter((mm) => !mm.vacant && mm.name);
    const roster: { key: string; name: string; group?: string | null }[] = named.length
      ? named.map((mm) => ({ key: String(mm.seat), name: mm.name as string, group: mm.group ?? null }))
      : [...new Set(s.items.flatMap((it) => Object.keys(it.votes ?? {})))].map((k) => ({ key: k, name: k }));
    const marksOf = (it: RawItem): string =>
      roster.map((r) => {
        const v = it.votes?.[r.key] ?? it.votes?.[r.name];
        if (!v) return "-";
        const ix = kindIx(v);
        if (ix !== OTHER) return String(ix);
        // 意味の説明が無い記号は、記号そのもの（1字）を入れる。"-" と数字は印と区別できないので全角にする
        const o = [...(v.orig ?? "").trim()][0] ?? "?";
        return o === "-" ? "－" : /[0-9]/.test(o) ? String.fromCharCode(o.charCodeAt(0) + 0xfee0) : o;
      }).join("");
    const items = s.items.map((it): ItemView => ({
      no: it.no ?? "", title: it.title ?? "", titleEn: it.title ? titleEn(it.title) : null,
      result: it.result_orig ?? it.result ?? null, note: it.note ?? null, votes: voteView(it, members),
      marks: it.votes && Object.keys(it.votes).length ? marksOf(it) : "",
      titleUntranscribed: !it.title && it.title_ocr !== undefined,
      resultUntranscribed: !(it.result_orig ?? it.result) && it.result_ocr !== undefined,
    }));
    n += items.length;
    const gm = s.group_members ?? null;
    const sizeOf = (name: string) => gm?.find((g) => g.group === name)?.count ?? null;
    sessions.push({ label: s.label, anchor: `s${i}`, sourceKind: s.source?.kind ?? null, sourceFile: s.source?.file ?? null, sourceUrl: s.source?.url ?? s.source?.page_url ?? null, items, roster: roster.map((r) => r.name), groups: roster.some((r) => r.group) ? roster.map((r) => r.group ?? null) : null, sizes: gm ? roster.map((r) => sizeOf(r.name)) : null, groupMembers: gm });
  });
  return sessions.length ? { year, sessions, itemCount: n } : null;
}

/** 議会タブのカード「議案と議決」（2026-11-28 運営者指示）：最新の年の会期の一覧（年ページ内のアンカーつき）と、データの取得日。 */
export function giketsuLatest(areaCode: string): { year: number; sessions: { label: string; anchor: string }[]; fetchedAt: string | null; sourceUrl: string | null } | null {
  const d = load(areaCode);
  if (!d) return null;
  const years = d.sessions.map(sessionYear).filter((y): y is number => y !== null);
  if (!years.length) return null;
  const year = Math.max(...years);
  const picked = d.sessions.map((s, i) => ({ s, i })).filter(({ s }) => sessionYear(s) === year);
  const fetched = picked.map(({ s }) => (s.source as { fetched_at?: string } | undefined)?.fetched_at).filter((x): x is string => Boolean(x)).sort();
  const last = picked[picked.length - 1]?.s.source;
  return {
    year,
    // 年ページ（giketsuYear）と同じアンカー（s＋会期の通し番号）
    sessions: picked.map(({ s, i }) => ({ label: s.label, anchor: `s${i}` })),
    fetchedAt: fetched.length ? fetched[fetched.length - 1] : null,
    sourceUrl: last?.url ?? last?.page_url ?? null,
  };
}

/** 議決結果の一覧が公開資料に無い議会（2026-11-28 運営者裁定A：待たずに注記つきで公開）。unconfirmed＝公式サイト停止中で確認できず（D-25） */
export function giketsuNotice(areaCode: string): "none-published" | "unconfirmed" | null {
  if (["213811", "213837", "214019", "215040"].includes(areaCode)) return "none-published";
  if (areaCode === "215074") return "unconfirmed";
  return null;
}
