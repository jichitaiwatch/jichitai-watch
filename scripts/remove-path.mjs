// scripts/remove-path.mjs — ファイル・フォルダを確実に消す共通部品（ビルドの道具が使う）。
//
// 理由（2026-12-14 確認・docs/launch-backlog.md L-19）：この作業場所の PC の Node（v24.11.1）では、
// 名前に日本語を含むフォルダの中で fs.rmSync が「成功」と返すのに、実際にはファイルもフォルダも消さない。
// fs.unlinkSync（ファイル）と fs.rmdirSync（空のフォルダ）は消せるので、1つずつ消す。
// 消したあとに残っていないかを確かめ、残っていれば止める（黙って失敗させない）。
import { chmodSync, existsSync, lstatSync, readdirSync, rmdirSync, unlinkSync } from "node:fs";
import { join } from "node:path";

function removeEntry(p) {
  let st;
  try {
    st = lstatSync(p);
  } catch (e) {
    if (e.code === "ENOENT") return; // 無ければ何もしない（rmSync の force と同じ）
    throw e;
  }
  if (st.isDirectory() && !st.isSymbolicLink()) {
    for (const name of readdirSync(p)) removeEntry(join(p, name));
    rmdirSync(p);
    return;
  }
  try {
    unlinkSync(p);
  } catch (e) {
    // 読み取り専用のファイルは書き込みを許してから消す。フォルダへのリンクは rmdir で外す
    if (e.code === "EPERM" && !st.isSymbolicLink()) {
      chmodSync(p, 0o666);
      unlinkSync(p);
    } else if (st.isSymbolicLink()) {
      rmdirSync(p);
    } else {
      throw e;
    }
  }
}

/** p（ファイルでもフォルダでもよい）を中身ごと消す。無ければ何もしない。消えなければ例外で止める */
export function removePath(p) {
  removeEntry(p);
  if (existsSync(p)) throw new Error(`[remove-path] 消せませんでした：${p}`);
}
