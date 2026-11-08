# -*- coding: utf-8 -*-
"""補い調査（followup2）の出力を、既存の突合処理が読める形に変換する（鳥取31・島根32・高知39）。

入力: _ai-out/followup2-{chairs,minutes,kaiha}-{grok,composer}.csv
出力（poc/recon-20261025-tottori-shimane-kochi/parsed/）:
  - people-NN-{grok,composer}-f2.json … 正副議長の補い結果（people-NN-*.json と同じ項目。名前が出ている行だけ。突合側で同じ AI の前回分を置き換える）
  - followup2-minutes.json … 議事録の公開形式を採用する団体 {code: {形式, システム名, URL, 備考}}
  - followup2-kaiha.json   … 会派を採用する団体 {code: {会派一覧, 基準日, URL}}
規約（docs/automation-trial-20261019.md §7）:
  - 議事録: 両者一致→採用。片側が空（開けなかった・年の一覧まででPDFか判別できなかった）で、もう片側が WebFetch 等で
    ページを開いて形式を確認し、形式が PDF／会議録検索システムのものは、その側を採用（公式ページの確認が根拠）。
    「その他」（議決一覧など会議録本文ではないもの）・メンテナンス中の画面から形式を推した主張は採用しない（D-25）。
  - 会派: 両者一致→採用。片側のみは、抜き書きに会派と人数が出ているときだけ（会派欄の見出しだけでは採用しない）。
  - 氏名の字体ゆれ（ALIAS）: 同一人物であることが両者の資料から明らか（姓と、名の読みが一致）なものだけ漢字表記に統一する。
使い方: python3 scripts/recon_followup2.py
"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AI = ROOT / "_ai-out"
OUT = ROOT / "poc" / "recon-20261025-tottori-shimane-kochi" / "parsed"
PREF = {"31": "31", "32": "32", "39": "39"}
# 393860 いの町: Grok は行政案内の「池沢 紀子（いけざわ のりこ）」、Composer はあいさつの「池沢 のりこ」。同一人物。
ALIAS = {("393860", "池沢のりこ"): "池沢紀子"}
RE_REIWA = re.compile(r"^令和(\d+|元)年(\d+)月(\d+)日$")


def iso(s: str) -> str:
    m = RE_REIWA.match((s or "").strip())
    if not m:
        return ""
    y = 1 if m.group(1) == "元" else int(m.group(1))
    return f"{2018 + y:04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"


def rows(kind: str, ai: str) -> list[dict]:
    return [r for r in csv.DictReader(open(AI / f"followup2-{kind}-{ai}.csv", encoding="utf-8-sig", newline="")) if r.get("団体コード")]


def chairs() -> None:
    for ai, label in (("grok", "Grok"), ("composer", "Composer")):
        by_pref: dict[str, list[dict]] = {p: [] for p in PREF}
        for r in rows("chairs", ai):
            name = r["氏名"].strip()
            if not name:
                continue
            code = r["団体コード"]
            name = ALIAS.get((code, name), name)
            sei, mei = r["姓"].strip(), r["名"].strip()
            if sei + mei != name:
                sei = mei = ""
            by_pref[code[:2]].append({
                "id": f"f2-{code}-{r['役職']}", "code": code, "org": r["団体名"], "role_raw": r["役職"], "role": r["役職"],
                "name": name, "sei": sei, "mei": mei, "sei_yomi": r["姓の読み"].strip(), "mei_yomi": r["名の読み"].strip(),
                "start_date": iso(r["就任日"]), "start_url": r["就任日_出典URL"].strip() if r["就任日_出典URL"].startswith("http") else "",
                "src_url": r["出典URL"].strip(), "page_date": r["ページの日付"].strip(),
                "excerpt": r["原文の抜き書き"].strip(), "note": r["備考"].strip(), "ai": label,
            })
        for p, lst in by_pref.items():
            json.dump(lst, open(OUT / f"people-{p}-{ai}-f2.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
            print("chairs", ai, p, len(lst))


def minutes() -> dict:
    g = {r["団体コード"]: r for r in rows("minutes", "grok")}
    c = {r["団体コード"]: r for r in rows("minutes", "composer")}
    res = {}
    for code in sorted(set(g) | set(c)):
        a, b = g.get(code, {}), c.get(code, {})
        fa, fb = a.get("議事録_公開形式", "").strip(), b.get("議事録_公開形式", "").strip()
        ua, ub = a.get("議事録_URL", "").strip(), b.get("議事録_URL", "").strip()
        if fa and fa == fb:
            res[code] = {"形式": fa, "システム名": (a["議事録_システム名"] or b["議事録_システム名"]).strip(),
                         "URL": ua or ub, "備考": "Grok と Composer が一致。"}
        elif not fa and fb in ("PDF", "会議録検索システム") and b.get("確かめ方", "").startswith("WebFetch"):
            # セッション固有のコードを含む URL（Search2.exe?Code=…）は使わず、Grok が開いた入口を使う
            url = ua if ("?Code=" in ub and ua) else ub
            res[code] = {"形式": fb, "システム名": b["議事録_システム名"].strip(), "URL": url,
                         "備考": "Composer が公式ページを開いて確認（Grok は開けず／形式を判別できず）。"}
            if code == "394289":  # 黒潮町: メンテナンス中の画面から形式を推した主張 → 採用しない
                del res[code]
    return res


def kaiha() -> dict:
    g = {r["団体コード"]: r for r in rows("kaiha", "grok")}
    c = {r["団体コード"]: r for r in rows("kaiha", "composer")}
    res = {}
    for code in sorted(set(g) | set(c)):
        a, b = g.get(code, {}), c.get(code, {})
        la, lb = a.get("会派一覧", "").strip(), b.get("会派一覧", "").strip()
        if la and la == lb:
            res[code] = {"会派一覧": la, "基準日": a["会派の基準日"].split("（")[0].strip(), "URL": a["会派_出典URL"].strip()}
    return res


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    chairs()
    m, k = minutes(), kaiha()
    json.dump(m, open(OUT / "followup2-minutes.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    json.dump(k, open(OUT / "followup2-kaiha.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("minutes 採用", len(m), "kaiha 採用", len(k))


main()
