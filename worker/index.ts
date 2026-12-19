// worker/index.ts — 計測の受け口（docs/measurement-plan.md §3-2〜3-4・§3-6）。
//
// サイトは静的書き出しのまま（output:'export'・20260808_decisions.md D-10）。この Worker は数えるためだけの付け足しで、
// wrangler の run_worker_first で /r/* と /api/* だけがここを通る。ほかのURLは今の静的配信のまま。
//
// 守る線（measurement-plan.md §1・about-privacy-revision-20261219.md「実装の条件」）：
//   - IP アドレス・ブラウザの識別子・個々の操作の記録を保存しない。console に中身を書かない（Workers Logs は設定で切る）。
//   - 受け取った値は許可リストで照合し、合わないものは捨てる（D1 に自由な文字列を書かせない）。
//   - 日付はここで日本時間で付ける。D1 には件数を足すか、アンケートの回答（選択肢の番号）を1行足すだけ。
//   - /r/ は件数を足して転送するだけ。転送先に印を付けず、ブラウザに何も保存しない。

/** D1 の型（使う分だけ。@cloudflare/workers-types を入れずに済ませる） */
interface D1Result {
  meta?: { changes?: number };
}
interface D1PreparedStatement {
  bind(...values: (string | number | null)[]): D1PreparedStatement;
  run(): Promise<D1Result>;
}
interface D1Database {
  prepare(sql: string): D1PreparedStatement;
}

export interface Env {
  DB: D1Database;
  /** 静的配信（out/）。ページが実在するかの照合に使う */
  ASSETS: { fetch(req: Request): Promise<Response> };
  /** Turnstile の秘密鍵（Worker の秘密の値。リポジトリに入れない） */
  TURNSTILE_SECRET?: string;
}

export const ACTIONS = ["source", "compare", "share", "giketsu", "trend", "search"] as const;
const ACTION_SET: ReadonlySet<string> = new Set(ACTIONS);

const MAX_BODY = 512;
const MAX_PATH = 200;
const PATH_RE = /^\/[a-z0-9\-/]*$/;
const CODE_RE = /^\d{6}$/;
const POST_RE = /^[a-z]{1,5}-20\d{6}-\d{2}$/;
const PREF_RE = /^(0[1-9]|[1-3]\d|4[0-7])$/;
const SITEVERIFY = "https://challenges.cloudflare.com/turnstile/v0/siteverify";
const RETENTION_YEARS = 3;

/** 日本時間の日付（YYYY-MM-DD） */
export function jstDay(now: number = Date.now()): string {
  return new Date(now + 9 * 3600 * 1000).toISOString().slice(0, 10);
}

/** パスの形を整える（末尾の / を落とす。トップは "/"）。形が合わなければ null */
export function normalizePath(p: unknown): string | null {
  if (typeof p !== "string" || p.length === 0 || p.length > MAX_PATH) return null;
  if (!PATH_RE.test(p) || p.includes("//")) return null;
  const q = p.length > 1 ? p.replace(/\/+$/, "") : p;
  return q === "" ? "/" : q;
}

/** 静的配信にそのページが実在するか（404 のページを返されたら無い） */
async function pageExists(env: Env, origin: string, path: string): Promise<boolean> {
  const res = await env.ASSETS.fetch(new Request(origin + path, { method: "HEAD" }));
  return res.status === 200;
}

const noStore = { "Cache-Control": "no-store" };
const empty = (status: number) => new Response(null, { status, headers: noStore });

/** 同じサイトのページからの送信だけ受ける（Sec-Fetch-Site を送るブラウザでは same-origin 以外を捨てる） */
function sameOrigin(req: Request): boolean {
  const site = req.headers.get("Sec-Fetch-Site");
  return site === null || site === "same-origin";
}

async function readJson(req: Request): Promise<Record<string, unknown> | null> {
  const len = Number(req.headers.get("Content-Length") ?? "0");
  if (len > MAX_BODY) return null;
  const text = await req.text();
  if (text.length > MAX_BODY) return null;
  try {
    const v: unknown = JSON.parse(text);
    return v && typeof v === "object" && !Array.isArray(v) ? (v as Record<string, unknown>) : null;
  } catch {
    return null;
  }
}

async function handleCount(req: Request, env: Env, origin: string): Promise<Response> {
  if (req.method !== "POST") return empty(405);
  if (!sameOrigin(req)) return empty(403);
  const body = await readJson(req);
  if (!body) return empty(400);
  const keys = Object.keys(body);
  if (keys.some((k) => k !== "a" && k !== "p" && k !== "c")) return empty(400);
  const a = body.a;
  if (typeof a !== "string" || !ACTION_SET.has(a)) return empty(400);
  const path = normalizePath(body.p);
  if (!path) return empty(400);
  let code = "";
  if (a === "search") {
    if (typeof body.c !== "string" || !CODE_RE.test(body.c)) return empty(400);
    code = body.c;
  } else if (body.c !== undefined) {
    return empty(400);
  }
  if (!(await pageExists(env, origin, path))) return empty(400);
  await env.DB.prepare(
    "INSERT INTO action_counts (day, action, path, code, n) VALUES (?, ?, ?, ?, 1) " +
      "ON CONFLICT (day, action, path, code) DO UPDATE SET n = n + 1",
  )
    .bind(jstDay(), a, path, code)
    .run();
  return empty(204);
}

function answer(v: unknown, max: number): number | null | undefined {
  if (v === null || v === undefined) return null;
  if (typeof v === "number" && Number.isInteger(v) && v >= 1 && v <= max) return v;
  return undefined; // 不正
}

async function handleSurvey(req: Request, env: Env): Promise<Response> {
  if (req.method !== "POST") return empty(405);
  if (!sameOrigin(req)) return empty(403);
  if (!env.TURNSTILE_SECRET) return empty(503);
  const body = await readJson(req);
  if (!body) return empty(400);
  const allowed = new Set(["pref", "q1", "q2", "q3", "token"]);
  if (Object.keys(body).some((k) => !allowed.has(k))) return empty(400);
  const pref = body.pref;
  if (typeof pref !== "string" || !PREF_RE.test(pref)) return empty(400);
  const q1 = answer(body.q1, 9); // 立場（9択）
  const q2 = answer(body.q2, 7); // 目的（7択）
  const q3 = answer(body.q3, 4); // 役立ち（4択）
  if (q1 === undefined || q2 === undefined || q3 === undefined) return empty(400);
  if (q1 === null && q2 === null && q3 === null) return empty(400);
  const token = body.token;
  if (typeof token !== "string" || token.length === 0 || token.length > 2048) return empty(400);
  // Siteverify（サーバー側の確認）。IP アドレスは渡さない。トークンはどこにも残さない。
  const form = new FormData();
  form.append("secret", env.TURNSTILE_SECRET);
  form.append("response", token);
  let ok = false;
  try {
    const r = await fetch(SITEVERIFY, { method: "POST", body: form });
    const j = (await r.json()) as { success?: boolean };
    ok = j.success === true;
  } catch {
    ok = false;
  }
  if (!ok) return empty(403);
  await env.DB.prepare("INSERT INTO survey (day, pref, q1, q2, q3) VALUES (?, ?, ?, ?, ?)")
    .bind(jstDay(), pref, q1, q2, q3)
    .run();
  return empty(204);
}

async function handleRedirect(req: Request, env: Env, url: URL): Promise<Response> {
  if (req.method !== "GET" && req.method !== "HEAD") return empty(405);
  const rest = url.pathname.slice("/r/".length);
  const slash = rest.indexOf("/");
  const post = slash === -1 ? rest : rest.slice(0, slash);
  const target = slash === -1 ? "/" : normalizePath(rest.slice(slash));
  const notFound = async () => {
    const page = await env.ASSETS.fetch(new Request(url.origin + "/404.html"));
    return new Response(page.body, { status: 404, headers: { "Content-Type": "text/html; charset=utf-8", ...noStore } });
  };
  if (!POST_RE.test(post) || !target || target.startsWith("/r/") || target.startsWith("/api/")) return notFound();
  if (!(await pageExists(env, url.origin, target))) return notFound();
  await env.DB.prepare(
    "INSERT INTO link_counts (day, post, n) VALUES (?, ?, 1) ON CONFLICT (day, post) DO UPDATE SET n = n + 1",
  )
    .bind(jstDay(), post)
    .run();
  return new Response(null, { status: 302, headers: { Location: target, ...noStore } });
}

/** 3年を過ぎたアンケートの回答を消す（件数の表は消さない） */
export async function purgeOldSurvey(env: Env, now: number = Date.now()): Promise<number> {
  const d = new Date(now + 9 * 3600 * 1000);
  d.setUTCFullYear(d.getUTCFullYear() - RETENTION_YEARS);
  const cutoff = d.toISOString().slice(0, 10);
  const r = await env.DB.prepare("DELETE FROM survey WHERE day < ?").bind(cutoff).run();
  return r.meta?.changes ?? 0;
}

const worker = {
  async fetch(req: Request, env: Env): Promise<Response> {
    const url = new URL(req.url);
    try {
      if (url.pathname === "/api/count") return await handleCount(req, env, url.origin);
      if (url.pathname === "/api/survey") return await handleSurvey(req, env);
      if (url.pathname.startsWith("/r/")) return await handleRedirect(req, env, url);
      if (url.pathname.startsWith("/api/")) return empty(404);
      return await env.ASSETS.fetch(req);
    } catch {
      // 例外の中身（リクエストの値を含み得る）は出力しない
      return empty(500);
    }
  },
  async scheduled(_event: unknown, env: Env): Promise<void> {
    await purgeOldSurvey(env);
  },
};

export default worker;
