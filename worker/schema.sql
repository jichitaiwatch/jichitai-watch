-- 計測の D1 の表（docs/measurement-plan.md §3-6）。個々の操作・IP・ブラウザの情報は持たない。
-- 適用：npx wrangler d1 execute <DB名> --file worker/schema.sql（手元の試験は --local）

-- 操作の回数：日（日本時間）×操作×ページのパス×自治体コード（検索の選択のときだけ。ほかは空）ごとの件数
CREATE TABLE IF NOT EXISTS action_counts (
  day    TEXT    NOT NULL,
  action TEXT    NOT NULL,
  path   TEXT    NOT NULL,
  code   TEXT    NOT NULL DEFAULT '',
  n      INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (day, action, path, code)
);

-- 投稿ごとの専用URL（/r/<投稿ID>/…）が使われた回数：日×投稿IDごとの件数
CREATE TABLE IF NOT EXISTS link_counts (
  day  TEXT    NOT NULL,
  post TEXT    NOT NULL,
  n    INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (day, post)
);

-- 任意のアンケート：回答日・見ていたページの都道府県コード・問1〜3（選択肢の番号。答えない問いは NULL）
-- 回答から3年で Worker の定期処理が消す
CREATE TABLE IF NOT EXISTS survey (
  id   INTEGER PRIMARY KEY,
  day  TEXT    NOT NULL,
  pref TEXT    NOT NULL,
  q1   INTEGER,
  q2   INTEGER,
  q3   INTEGER
);
CREATE INDEX IF NOT EXISTS survey_day ON survey (day);
