"use client";
// 1年分の議案と議決結果（2026-11-28 運営者指示。2026-12-15 UIプロトタイプ records.js の形に作り直し）。
// 議案ごと：行には番号・件名・議決結果・賛否の内訳（1行）だけを出し、右の大きい「∨」で開くと、区分ごとに氏名を並べる。
//   氏名を押すと、その議員の記録（議員ごと）へ移る。
// 議員ごと：1人を選ぶと、議案ごとのその議員の賛否を並べる。回数・率などの集計は出さない（D-4/D-6）。
// 区分の順・書式は全議案で同じ。区分は色と形の両方で見分ける（app/ui.css の .ui-sig0〜9）。
// はじめは最も新しい会期を出す。ほかの会期もページの HTML に残す（hidden）。#s0 などの目印つきで来たら、その会期を選ぶ。
import { useEffect, useMemo, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { Mark, SearchIcon } from "@/components/ui/Parts";

export type GiketsuRowData = {
  /** 議案番号。資料に記載が無ければ null */
  no: string | null;
  /** 件名（日本語版）。英語版は titleEn に英訳、title に原文 */
  title: string;
  titleEn: string | null;
  result: string;
  /** 行に出す賛否の人数（「賛成 36、反対 1、議長 1」など）または「議員別の記載なし」 */
  summary: string;
  /** 賛否の内訳を点で描くときの区分（VOTE_ORDER の番号）と文字。議員ごと・会派ごとの記録が無い議案は null（summary を出す） */
  parts: { k: number; label: string; n: string }[] | null;
  /** 議決日（資料の表記のまま）。議員別の賛否が無い会期の表で出す */
  date: string | null;
  note: string | null;
  /** 名簿の順に1人1字（区分の番号・"-"＝記載なし）。空＝議員別の記載なし */
  marks: string;
  /** 反対・欠席などがあった議案（絞り込み用） */
  split: boolean;
};
export type NameParts = { romaji: string | null; kanji: string; /** 会派ごとのデータ：会派名の表示（英語版で政党名などは英語、それ以外は日本語のまま）。ja＝日本語のまま出す名前 */ label?: GroupLabel };
/** 会派の表示名。ja＝日本語のまま出す名前（英語版でも訳さない） */
export type GroupLabel = { text: string; ja: boolean };
export type GiketsuSessionData = {
  /** 見出しに出す会期の名前（資料の号などの（）書きを外したもの） */
  title: string;
  label: string; /** 会期の短い呼び名（「3月」「5月臨時」など。読み取れなければ label のまま） */ short: string; anchor: string; source: string; sourceUrl: string | null;
  /** 議決結果の出どころが別の資料のとき */
  resultSource: { label: string; url: string | null } | null;
  /** 賛否の記録が1件も無い会期（議決結果だけの資料）。hasDate＝議決日の記載が1件でもある */
  plain: boolean; hasDate: boolean;
  roster: NameParts[]; groups: (GroupLabel | null)[] | null; rows: GiketsuRowData[];
  /** 会派ごとのデータ：名簿の行（会派等）の人数と、会派・所属議員の表（資料の「会派等所属議員」） */
  sizes: (number | null)[] | null;
  groupMembers: { group: GroupLabel; count: number | null; names: string[] }[] | null;
};
export type GiketsuLabels = {
  kinds: string[];
  titleOrig: string;
  unreadableTitle: string;
  noRecord: string;
  /** 意味の説明が無い記号の文型「記号「{s}」」の前後 */
  otherSymbol: [string, string];
  sourcePrefix: string;
  cols: [string, string, string, string];
  filterBills: string;
  tabBills: string;
  tabMembers: string;
  memberSelect: string;
  memberFilter: string;
  memberVoteCol: string;
  memberNote: string;
  memberEmpty: string;
  /** 会派等の人数の文型「（{n}人）」の前後と、会派・所属議員の表の見出し */
  groupSize: [string, string];
  groupMembersTitle: string;
  /** 英語版の氏名の文型「{romaji} ({kanji})」を {kanji} の位置で分けたもの。日本語版は null */
  nameTpl: [string, string] | null;
  /** 2026-12-14 UI改修：「{year}年の会期」「年間すべて」、「{n}会期」「{n}件」の前後、検索欄、「{shown}件 / {total}件」（\u0000＝表示数・\u0001＝全体）、該当なし */
  yearSessions: string;
  allYear: string;
  nSessions: [string, string];
  nItems: [string, string];
  search: string;
  shown: string;
  searchNone: string;
  /** 2026-12-15 UIプロトタイプの形：開いた中身の案内、「{n}人」の前後、議決日の列、資料へのリンク、全会期の見出し、名簿に無いとき、資料と表記について */
  pickName: string;
  nPeople: [string, string];
  dateCol: string;
  noDate: string;
  noNumber: string;
  sourceLink: string;
  allSessions: string;
  memberAbsent: string;
  about: string;
};

// 区分の番号（lib/giketsu.ts の VOTE_ORDER の順）。賛成と議長以外を「反対・欠席等」とする
const YES = 0, CHAIR = 7;

const CJK = /([々぀-ヿ㐀-鿿豈-﫿＀-￯]+)/;
function enText(s: string): ReactNode {
  return s.split(CJK).map((part, i) => (i % 2 === 1 ? <span key={i} lang="ja">{part}</span> : part));
}
function Name({ n, tpl }: { n: NameParts; tpl: GiketsuLabels["nameTpl"] }) {
  if (n.label) return n.label.ja ? <span lang="ja">{n.label.text}</span> : <>{n.label.text}</>;
  if (!tpl || !n.romaji) return <span lang="ja">{n.kanji}</span>;
  return (<>{n.romaji}{tpl[0]}<span lang="ja">{n.kanji}</span>{tpl[1]}</>);
}
const nameText = (n: NameParts, tpl: GiketsuLabels["nameTpl"]) => (tpl && n.romaji ? `${n.romaji}${tpl[0]}${n.kanji}${tpl[1]}` : n.kanji);
// 印：数字＝区分の番号、"-"＝記載なし、それ以外＝意味の説明が無い記号そのもの（-2 として扱う）
const kindOf = (c: string | undefined) => (c === undefined || c === "-" ? -1 : /^[0-9]$/.test(c) ? Number(c) : -2);
/** 区分を見分ける小さな図形（色と形の両方を変える。app/ui.css の .ui-sig0〜9） */
const Sig = ({ k }: { k: number }) => <i aria-hidden className={`ui-sig ${k >= 0 ? `ui-sig${k}` : "ui-sigx"}`} />;
function Kind({ c, labels }: { c: string | undefined; labels: GiketsuLabels }) {
  const k = kindOf(c);
  return (
    <>
      <Sig k={k} />
      {k === -2 ? <>{labels.otherSymbol[0]}<span lang="ja">{c}</span>{labels.otherSymbol[1]}</> : k >= 0 ? labels.kinds[k] : labels.noRecord}
    </>
  );
}
function Group({ g }: { g: GroupLabel }) {
  return g.ja ? <span lang="ja">{g.text}</span> : <>{g.text}</>;
}
function Title({ r, labels }: { r: GiketsuRowData; labels: GiketsuLabels }) {
  if (r.titleEn === null) return <span lang="ja">{r.title}</span>;
  return (
    <>
      {r.titleEn === "!UNREADABLE" ? labels.unreadableTitle : enText(r.titleEn)}
      <small>{labels.titleOrig}<span lang="ja">{r.title}</span></small>
    </>
  );
}

/** 賛否の内訳の1行の幅（px）の見積もり。同じ表の全行で列の幅をそろえるため、いちばん長い行に合わせる */
const partsWidth = (r: GiketsuRowData) =>
  (r.parts ?? []).reduce((w, p) => w + 30 + [...`${p.label}${p.n}`].reduce((a, ch) => a + (ch.charCodeAt(0) > 255 ? 14 : 8), 0), 0);

/** 賛否の内訳（議案ごと）。1行に収める（2026-12-15 運営者指示） */
function Tally({ r }: { r: GiketsuRowData }) {
  if (!r.parts) return <span>{r.summary}</span>;
  return (
    <span className={`ui-vlist${r.parts.length > 3 ? " is-many" : ""}`}>
      {r.parts.map((p) => (
        <span key={p.k}><Sig k={p.k} />{p.label} <b>{p.n}</b></span>
      ))}
    </span>
  );
}

/** 開いた中身：区分ごとに氏名を並べる。氏名を押すと、その議員の記録へ移る。会派ごとのデータは会派名と人数 */
function Detail({ s, r, labels, onMember }: { s: GiketsuSessionData; r: GiketsuRowData; labels: GiketsuLabels; onMember: ((kanji: string) => void) | null }) {
  const by = new Map<string, number[]>();
  s.roster.forEach((_, i) => {
    const c = r.marks[i] ?? "-";
    by.set(c, [...(by.get(c) ?? []), i]);
  });
  // 区分は固定の順（VOTE_ORDER）、次に意味の説明が無い記号、最後に記載なし。区分の中は名簿の並び
  const rank = (c: string) => { const k = kindOf(c); return k >= 0 ? k : k === -2 ? 50 : 99; };
  const kinds = r.marks ? [...by.keys()].sort((a, b) => rank(a) - rank(b)) : [];
  return (
    <div className="ui-vdetail">
      {onMember && kinds.length > 0 && <p>{labels.pickName}</p>}
      {kinds.map((c) => (
        <div key={c} className="ui-vgroup">
          <b><Kind c={c} labels={labels} /> {onMember ? fill(labels.nPeople, by.get(c)!.length) : ""}</b>
          <div>
            {by.get(c)!.map((i) => {
              const n = s.roster[i];
              if (!onMember) return <span key={i}><Name n={n} tpl={labels.nameTpl} />{s.sizes && s.sizes[i] !== null && <>{labels.groupSize[0]}{s.sizes[i]}{labels.groupSize[1]}</>}</span>;
              return <button key={i} type="button" onClick={() => onMember(n.kanji)}><Name n={n} tpl={labels.nameTpl} /></button>;
            })}
          </div>
        </div>
      ))}
      {r.note && <p lang="ja">（{r.note}）</p>}
    </div>
  );
}

function Row({ s, r, labels, onMember }: { s: GiketsuSessionData; r: GiketsuRowData; labels: GiketsuLabels; onMember: ((kanji: string) => void) | null }) {
  const [open, setOpen] = useState(false);
  const cells = (
    <>
      <span className="ui-serial">{r.no ? <span lang="ja">{r.no}</span> : labels.noNumber}</span>
      <span className="ui-subject"><Title r={r} labels={labels} /></span>
      <b className="ui-outcome"><span lang="ja">{r.result}</span></b>
      <span className="ui-vcell">{!s.plain || !s.hasDate ? <Tally r={r} /> : r.date ? <span lang="ja">{r.date}</span> : labels.noDate}</span>
    </>
  );
  if (!(r.marks.length > 0 || r.note)) return <li><div className="ui-rrow">{cells}</div></li>;
  return (
    <li>
      <details data-count="giketsu" onToggle={(e) => setOpen((e.currentTarget as HTMLDetailsElement).open)}>
        <summary className="ui-rrow ui-open">{cells}<Mark k="down" className="ui-down" /></summary>
        {open && <Detail s={s} r={r} labels={labels} onMember={onMember} />}
      </details>
    </li>
  );
}

function GroupMembers({ s, labels }: { s: GiketsuSessionData; labels: GiketsuLabels }) {
  if (!s.groupMembers) return null;
  return (
    <details className="ui-fold ui-about">
      <summary><span>{labels.groupMembersTitle}</span></summary>
      <div className="ui-foldbody">
        {s.groupMembers.map((g) => (
          <p key={g.group.text}>
            <b><Group g={g.group} />{g.count !== null && <>{labels.groupSize[0]}{g.count}{labels.groupSize[1]}</>}</b><br />
            <span lang="ja">{g.names.join("、")}</span>
          </p>
        ))}
      </div>
    </details>
  );
}

/** 会期の資料へのリンク（見出しの右）。資料の正確な名前は、下の「資料と表記について」に書く。URL が無い会期は資料の名前を出す */
function SourceLink({ s, labels }: { s: GiketsuSessionData; labels: GiketsuLabels }) {
  if (!s.sourceUrl) return <span className="ui-small">{labels.sourcePrefix}<span lang="ja">{s.source}</span></span>;
  return <a className="ui-src" data-count="source" href={s.sourceUrl} target="_blank" rel="noreferrer"><Mark k="book" />{labels.sourceLink} ↗</a>;
}

// 検索：議案番号・件名（日本語の原文と英訳）に、入れた語が含まれる議案（全角・半角、大文字・小文字、空白の違いは無視）
const norm = (x: string) => x.normalize("NFKC").toLowerCase().replace(/\s/g, "");
const hit = (r: GiketsuRowData, q: string) => !q || [r.no ?? "", r.title, r.titleEn ?? ""].some((x) => norm(x).includes(q));
const fill = (tpl: [string, string], n: number) => `${tpl[0]}${n}${tpl[1]}`;

export function GiketsuYear({ sessions, labels, groupLevel = false, notes }: { sessions: GiketsuSessionData[]; labels: GiketsuLabels; groupLevel?: boolean; notes: string[] }) {
  const [tab, setTab] = useState<"bills" | "members">("bills");
  // はじめは最も新しい会期（sessions は古い順。lib/giketsu.ts の chronological）
  const [sel, setSel] = useState<string>(sessions[sessions.length - 1].anchor);
  const [query, setQuery] = useState("");
  const [only, setOnly] = useState(false);
  const tabsRef = useRef<HTMLDivElement>(null);
  // その年の議員（最も新しい会期の名簿を先に）。同じ議会・同じ年の名簿で氏名が同じ人を同じ議員とする
  const members = useMemo(() => {
    const out: NameParts[] = [];
    const seen = new Set<string>();
    for (const s of [...sessions].reverse()) {
      if (!s.rows.some((r) => r.marks)) continue;
      for (const n of s.roster) if (!seen.has(n.kanji)) { seen.add(n.kanji); out.push(n); }
    }
    return out;
  }, [sessions]);
  const [who, setWho] = useState(members[0]?.kanji ?? "");

  // 議会タブのカードから会期の目印（#s0 など）つきで来たら、その会期を選ぶ
  useEffect(() => {
    const pick = () => {
      const h = decodeURIComponent(window.location.hash.slice(1));
      if (sessions.some((s) => s.anchor === h)) setSel(h);
    };
    pick();
    window.addEventListener("hashchange", pick);
    return () => window.removeEventListener("hashchange", pick);
  }, [sessions]);

  // 会派ごとのデータ（県議会）は、議員ごとの切り替えを出さない（議員ごとの記録が無い）
  const hasMembers = !groupLevel && sessions.some((s) => s.rows.some((r) => r.marks));
  const byMember = hasMembers && tab === "members";
  const all = sel === "all";
  const ordered = all ? [...sessions].reverse() : sessions; // 年間すべては新しい会期から
  const q = norm(query);
  const inView = (s: GiketsuSessionData) => all || s.anchor === sel;
  const current = sessions.find((s) => s.anchor === sel);
  const anySplit = sessions.some((s) => s.rows.some((r) => r.split));

  const seatOf = (s: GiketsuSessionData) => s.roster.findIndex((n) => n.kanji === who);
  const keep = (s: GiketsuSessionData, r: GiketsuRowData) => {
    if (!hit(r, q)) return false;
    if (!byMember) return !only || r.split;
    const k = kindOf(r.marks[seatOf(s)]);
    return Boolean(r.marks) && (!only || ![YES, CHAIR, -1].includes(k));
  };
  const base = (s: GiketsuSessionData) => (byMember ? (seatOf(s) < 0 ? [] : s.rows.filter((r) => r.marks)) : s.rows);
  const total = sessions.filter(inView).reduce((n, s) => n + base(s).length, 0);
  const found = sessions.filter(inView).reduce((n, s) => n + base(s).filter((r) => keep(s, r)).length, 0);
  const allItems = sessions.reduce((n, s) => n + s.rows.length, 0);
  const openMember = (kanji: string) => {
    setWho(kanji);
    setTab("members");
    setOnly(false);
    tabsRef.current?.scrollIntoView({ block: "start" });
  };
  const choose = (anchor: string) => {
    setSel(anchor);
    window.history.replaceState(null, "", anchor === "all" ? window.location.pathname : `#${anchor}`);
  };

  const ledger = (s: GiketsuSessionData) => {
    const rows = base(s).filter((r) => keep(s, r));
    if (byMember && seatOf(s) < 0) return <p className="ui-nothing">{labels.memberAbsent}</p>;
    if (rows.length === 0) return <p className="ui-nothing">{byMember ? labels.memberEmpty : labels.searchNone}</p>;
    const seat = seatOf(s);
    const plain = !byMember && s.plain;
    // 議決結果の列：いちばん長い語（「全会一致で可決」など）が1行に収まる幅（上限つき）
    const result = Math.min(172, Math.max(90, ...s.rows.map((r) => [...r.result].length * 15 + 4)));
    const width = Math.min(430, Math.max(304, ...(plain ? [] : s.rows.map(partsWidth))));
    return (
      <div className={`ui-ledger${byMember ? " is-member" : plain ? " is-plain" : ""}`} style={{ "--vcol": `${width}px`, "--ocol": `${result}px` } as CSSProperties}>
        <div className="ui-rrow ui-rcap" aria-hidden>
          <span>{labels.cols[0]}</span>
          <span>{labels.cols[1]}</span>
          <span>{labels.cols[2]}</span>
          <span>{byMember ? labels.memberVoteCol : plain && s.hasDate ? labels.dateCol : labels.cols[3]}</span>
        </div>
        <ul>
          {rows.map((r, i) =>
            byMember ? (
              <li key={`${i}-${r.no}`}>
                <div className="ui-rrow">
                  <span className="ui-serial">{r.no ? <span lang="ja">{r.no}</span> : labels.noNumber}</span>
                  <span className="ui-subject"><Title r={r} labels={labels} /></span>
                  <b className="ui-outcome"><span lang="ja">{r.result}</span></b>
                  <span className="ui-vcell"><Kind c={r.marks[seat]} labels={labels} /></span>
                </div>
              </li>
            ) : (
              <Row key={`${i}-${r.no}`} s={s} r={r} labels={labels} onMember={groupLevel ? null : openMember} />
            ),
          )}
        </ul>
      </div>
    );
  };
  const whoGroup = current?.groups?.[seatOf(current)];

  return (
    <>
      <div className="ui-period">
        <p><Mark k="calendar" /><b>{labels.yearSessions}</b><small>{fill(labels.nSessions, sessions.length)}・{fill(labels.nItems, allItems)}</small></p>
        <div role="group" aria-label={labels.yearSessions}>
          <button type="button" aria-pressed={all} className="ui-sesbtn" onClick={() => choose("all")}>{labels.allYear}</button>
          {sessions.map((s) => (
            <button key={s.anchor} type="button" aria-pressed={sel === s.anchor} className="ui-sesbtn" onClick={() => choose(s.anchor)}>
              <span lang="ja">{s.short}</span>
              <small>{fill(labels.nItems, s.rows.length)}</small>
            </button>
          ))}
        </div>
      </div>
      <div className="ui-stitle">
        <h2>{current ? <span lang="ja">{current.title}</span> : labels.allSessions}</h2>
        {current && <SourceLink s={current} labels={labels} />}
      </div>
      {hasMembers && (
        <div ref={tabsRef} role="tablist" className="ui-vtabs">
          <button type="button" role="tab" aria-selected={!byMember} className="ui-tabbtn" onClick={() => setTab("bills")}><Mark k="papers" />{labels.tabBills}</button>
          <button type="button" role="tab" aria-selected={byMember} className="ui-tabbtn" onClick={() => setTab("members")}><Mark k="people" />{labels.tabMembers}</button>
        </div>
      )}
      {byMember && (
        <div className="ui-who">
          <label>
            {labels.memberSelect}
            <select className="ui-select" value={who} onChange={(e) => setWho(e.target.value)}>
              {members.map((n) => <option key={n.kanji} value={n.kanji}>{nameText(n, labels.nameTpl)}</option>)}
            </select>
          </label>
          {whoGroup && <span><Group g={whoGroup} /></span>}
          <small>{labels.memberNote}</small>
        </div>
      )}
      <div className="ui-filters">
        <label className="ui-find">
          <SearchIcon />
          <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} aria-label={labels.search} placeholder={labels.search} />
        </label>
        {anySplit && (
          <label className="ui-check">
            <input type="checkbox" checked={only} onChange={(e) => setOnly(e.target.checked)} />
            {byMember ? labels.memberFilter : labels.filterBills}
          </label>
        )}
        <span className="ui-found" aria-live="polite">{labels.shown.replace("\u0000", String(found)).replace("\u0001", String(total))}</span>
      </div>
      {/* 選んでいない会期も HTML に残す（hidden）。検索エンジンと、スクリプトの動かない環境のため */}
      {ordered.map((s) => (
        <section key={s.anchor} hidden={!inView(s)} className="ui-session">
          {all && <div className="ui-sbreak"><b lang="ja">{s.title}</b><SourceLink s={s} labels={labels} /></div>}
          {ledger(s)}
          <GroupMembers s={s} labels={labels} />
        </section>
      ))}
      <details className="ui-fold ui-about">
        <summary><span>{labels.about}</span></summary>
        <div className="ui-foldbody">
          {ordered.filter(inView).map((s) => (
            <p key={s.anchor}>
              <span lang="ja">{s.label}</span>{" "}
              {labels.sourcePrefix}
              {s.sourceUrl ? <a href={s.sourceUrl} data-count="source" target="_blank" rel="noreferrer"><span lang="ja">{s.source}</span></a> : <span lang="ja">{s.source}</span>}
              {s.resultSource && (
                <>
                  {" ／ "}
                  {s.resultSource.url ? <a href={s.resultSource.url} data-count="source" target="_blank" rel="noreferrer"><span lang="ja">{s.resultSource.label}</span></a> : <span lang="ja">{s.resultSource.label}</span>}
                </>
              )}
            </p>
          ))}
          {notes.map((x) => <p key={x}>{x}</p>)}
        </div>
      </details>
    </>
  );
}
