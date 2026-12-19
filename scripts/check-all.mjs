// scripts/check-all.mjs — ビルドの前に走らせる点検をまとめて回す（`npm run check`）。
//
// 目的（2026-12-19 運営者了承）：点検が別々のコマンドに散らばり、走らせ忘れが起きる。
// 失敗が起きたら教訓を書くだけでなく、ここへ点検を1つ足す（実際の失敗から回帰の点検を作る）。
// 1つが失敗しても残りは最後まで回し、最後に合否の一覧を出す。1つでも失敗なら終了コード1。
//
// 含めないもの（理由）：
//   - scripts/check-english-out.mjs … ビルドの出力（out/en）が要る。日英ビルドの後に Skill「build-and-publish」の手順で走らせる。
//   - scripts/audit_neutrality.py … 候補を抜き出すだけで合否を出さない（人が判定する）。
// 使い方（リポジトリのルートで）：npm run check   （一部だけ：npm run check -- refs glossary）
import { spawnSync } from "node:child_process";
import { existsSync } from "node:fs";

const CHECKS = [
  { id: "refs", label: "入口の文書の参照切れ", cmd: "python", args: ["scripts/check_refs.py"] },
  { id: "glossary", label: "決めた訳語との食い違い", cmd: "node", args: ["scripts/check-glossary-terms.mjs"] },
  { id: "format-en", label: "英語版の数・日付の書き方", cmd: "node", args: ["scripts/check_format_en.mjs"] },
  { id: "types", label: "型（tsc）", cmd: "npx", args: ["tsc", "--noEmit"] },
  { id: "lint", label: "lint（eslint）", cmd: "npx", args: ["eslint"] },
];

const only = process.argv.slice(2);
const run = only.length ? CHECKS.filter((c) => only.includes(c.id)) : CHECKS;
const results = [];

for (const c of run) {
  const file = c.args.find((a) => a.startsWith("scripts/"));
  if (file && !existsSync(file)) {
    // 公開用リポジトリには載せない点検（scripts/check_refs.py）は、無ければ飛ばす
    console.log(`\n=== ${c.label}（${c.id}）：${file} が無いので飛ばす`);
    continue;
  }
  console.log(`\n=== ${c.label}（${c.id}）`);
  const t0 = Date.now();
  const r = spawnSync(c.cmd, c.args, {
    stdio: "inherit",
    shell: process.platform === "win32",
    env: { ...process.env, PYTHONUTF8: "1", PYTHONIOENCODING: "utf-8" },
  });
  const ok = r.status === 0;
  results.push({ ...c, ok, sec: Math.round((Date.now() - t0) / 1000) });
}

console.log("\n=== まとめ");
for (const r of results) console.log(`${r.ok ? "合格" : "失敗"}  ${r.label}（${r.id}・${r.sec}秒）`);
process.exit(results.every((r) => r.ok) ? 0 : 1);
