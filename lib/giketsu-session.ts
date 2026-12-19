// lib/giketsu-session.ts — 会期の名前の見せ方（2026-12-16 UI改修）。
// 会期の名前の書き方は議会ごとに違う（「令和8年3月定例会」「第5回伊賀市議会（定例会） 賛否一覧」「…定例会（市会だより第202号）」など）。
// ボタンや見出しには、資料の名前の中にある「月・回・日・定例会／臨時会」だけを抜き出して短く出す。
// 抜き出せない名前は元のまま出す（推定しない＝D-25）。資料の名前の全文は、議決ページの「資料と表記について」に残る。

const Z = (s: string) =>
  s.replace(/[０-９]/g, (c) => String.fromCharCode(c.charCodeAt(0) - 0xfee0)).replace(/\(/g, "（").replace(/\)/g, "）").replace(/[~〜]/g, "～");

const TYPES = "定例月議会|定例月会議|定例議会|臨時議会|緊急会議|開会会議|閉会会議|開会議会|閉会議会|招集議会|定例会|臨時会|議会";

interface Token { head: string; nth: string | null; type: string }

/** 一覧表の題に付く語（会期の名前ではない部分）を外し、同じ名前の繰り返しを1つにする */
function tidy(label: string): string {
  let z = Z(label)
    .replace(/\s*(議案等一覧|賛否一覧|議決結果一覧表|議員別審議結果|議員別表決結果|・議会だより)\s*/g, " ")
    .replace(/\s+/g, " ")
    .trim();
  z = z.replace(/^(?:平成31年・令和元年|(?:令和|平成)(?:元|\d+)年) (?=(?:令和|平成))/, "");
  const rep = z.match(/^((?:令和|平成)\S+) \1$/);
  if (rep) z = rep[1];
  return z;
}

function tokens(label: string): Token[] {
  const z = tidy(label)
    .replace(/[^\s\d年回（）]+?[市町村]議会(?=（?(?:定例会|臨時会|\d+月))/g, "")
    .replace(/（(定例会|臨時会|\d+月)）/g, "$1");
  const out: Token[] = [];
  const re = new RegExp(`(?:第(\\d+)回)?(?:(\\d+)月(?:(\\d+)日)?)(${TYPES})|第(\\d+)回(定例会|臨時会)(?:(\\d+)月(?!\\d))?`, "g");
  for (const m of z.matchAll(re)) {
    const nth = m[1] ?? m[5] ?? null;
    const month = m[2] ?? m[7];
    const head = month ? `${month}月${m[3] ? `${m[3]}日` : ""}` : `第${nth}回`;
    const type = m[4] ?? m[6];
    if (!out.some((t) => t.head === head && t.type === type)) out.push({ head, nth: nth && `第${nth}回`, type });
  }
  // 通年の会期の中の「1月緊急会議」など：会議の名前だけを出す（外側の「第2回定例会」は重ねない）
  return out.some((t) => t.type.endsWith("会議")) ? out.filter((t) => t.type.endsWith("会議")) : out;
}

const suffix = (type: string) => (type.startsWith("定例") || type === "議会" ? "" : type.slice(0, 2));

/** 会期の種類が書かれていない名前から、日付・月・資料の号を抜き出す。無ければ null */
function plainName(label: string): string | null {
  const z = tidy(label);
  const range = z.match(/(\d+月\d+日(?:～\d+月\d+日)?)会議/);
  if (range) return range[1];
  const pdf = z.match(/「([^「」]+\.pdf)」/);
  if (pdf) return pdf[1];
  const day = z.match(/^(?:令和|平成)(?:元|\d+)年(\d+月(?:\d+日)?)(?:（.*）)?$/);
  if (day) return day[1];
  const pub = z.match(/([市町村]?[議市]会だより|ぎかいだより)\s*((?:No\.|第)?\s*\d+号?)/);
  if (pub) return `${pub[1].replace(/^[町村](?=議会)/, "")}${pub[2]}`;
  const voted = z.match(/(\d+月\d+日議決)/);
  return voted ? voted[1] : null;
}

/** 名前の終わりの（）の中の、はじめの1句（同じ呼び名を区別するため。「令和6年6月13日採決」は「6月13日採決」に） */
const noteOf = (label: string) => Z(label).match(/（([^（）]+)）[^（）]*$/)?.[1].split(/[・。]/)[0].replace(/^(?:令和|平成)(?:元|\d+)年(?=\d)/, "") ?? null;

const ERA_YEAR = /^(?:令和|平成)(?:元|\d+)年/;
/** 会期の名前から、はじめの年を外したもの（年だけの名前はそのまま） */
const noYear = (label: string) => tidy(label).replace(ERA_YEAR, "").trim() || tidy(label);

/** 同じ年の中で重なった呼び名を区別する。回 → 元号の年（平成31年と令和元年）→ 名前の（）の中 → それも無ければ資料の並びの順に「その1」 */
function unique(labels: string[], names: string[], byNth: (string | null)[]): string[] {
  const group = (xs: string[], n: string) => xs.flatMap((x, j) => (x === n ? [j] : []));
  const distinct = (xs: (string | null | undefined)[]) => xs.every(Boolean) && new Set(xs).size === xs.length;
  const era = labels.map((l) => Z(l).match(ERA_YEAR)?.[0] ?? null);
  const step = names.map((n, i) => {
    const same = group(names, n);
    if (same.length === 1) return n;
    if (distinct(same.map((j) => byNth[j]))) return byNth[i]!;
    if (distinct(same.map((j) => era[j]))) return `${era[i]}${n}`;
    const note = noteOf(labels[i]);
    return note && !n.includes(note) ? `${n}（${note}）` : n;
  });
  return step.map((n, i) => {
    const same = group(step, n);
    return same.length === 1 ? n : `${n}（その${same.indexOf(i) + 1}）`;
  });
}

/** 1年分の会期の短い呼び名（年の一覧・会期の切り替え用）：「令和8年3月定例会」→「3月」、「第2回臨時会」→「第2回臨時」。
 *  同じ年に同じ呼び名が重なるときは、回か、資料の名前の（）の中で区別する */
export function sessionShorts(labels: string[]): string[] {
  const tk = labels.map(tokens);
  const names = labels.map((l, i) => (tk[i].length ? tk[i].map((x) => `${x.head}${suffix(x.type)}`).join("・") : plainName(l) ?? noYear(l)));
  return unique(labels, names, tk.map((x) => (x.length === 1 && x[0].nth ? `${x[0].nth}${suffix(x[0].type)}` : null)));
}

/** カードの会期のボタン用：「令和8年3月定例会」→「3月 定例会」 */
export function sessionCards(labels: string[]): string[] {
  const tk = labels.map(tokens);
  const names = labels.map((l, i) => (tk[i].length ? tk[i].map((x) => `${x.head} ${x.type}`).join("・") : plainName(l) ?? noYear(l)));
  return unique(labels, names, tk.map((x) => (x.length === 1 && x[0].nth ? `${x[0].nth} ${x[0].type}` : null)));
}

/** 議決ページの見出し用：会期の名前から、資料の号や作成日などの（）書きを外したもの。重なるときは外さない */
export function sessionTitles(labels: string[]): string[] {
  const full = labels.map(tidy);
  const titles = full.map((z, i) => {
    if (tokens(labels[i]).length) return z.replace(/（(?!定例会|臨時会|\d+月）|[^）]*(?:定例会|臨時会|\d月議会)）|初議会|(?:令和|平成)(?:元|\d+)）|20\d\d年）|令和\d+年第)[^（）]*）/g, "").replace(/\s+/g, " ").trim();
    const name = plainName(labels[i]);
    const year = z.match(/^(?:令和|平成)(?:元|\d+)年/)?.[0];
    if (!name) return z;
    return year ? (/^\d+月/.test(name) ? `${year}${name}` : `${year}（${name}）`) : z;
  });
  const same = (xs: string[], t: string) => xs.flatMap((x, j) => (x === t ? [j] : []));
  const kept = titles.map((t, i) => (same(titles, t).length > 1 ? full[i] : t));
  return kept.map((t, i) => (same(kept, t).length > 1 ? `${t}（その${same(kept, t).indexOf(i) + 1}）` : t));
}
