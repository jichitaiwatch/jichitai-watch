# -*- coding: utf-8 -*-
"""鳥取31・島根32・高知39 の首長・正副議長の氏名の読みを、外部AI2系統の people-NN-*.csv から確定する（英語版 作業単位7）。

対象: data の現職（市町村長＝m2_1_chief_NN.json／知事＝pref_governor.json／正副議長＝gikai_council_NN.json・pref_assembly.json）
確定の条件（人手を挟まない規則）:
  - 姓の読み・名の読みの両方が、(a) 原文の抜き書き（ひらがな・カタカナ・空白の違いを無視）に現れる、かつ
    (b) 2系統が両方出しているときは同じ、のとき「確定」。
  - 補い調査（_ai-out/followup2-names-*.csv と followup2-chairs-*.csv）の結果も同じ規則で重ねる（補いは1回だけ）。
    補い後は「読みが抜き書きに出ている候補が全員同じ読み」を確定の条件とする（抜き書きに無い読みは根拠にしない）。
  - 上記を満たさない人は「確認できず」とし、input-followup2.csv に残す。英語版でも漢字のまま（D-25）。
出力: i18n/person-names/input-tottori-shimane-kochi.csv, readings-tottori-shimane-kochi.csv, input-followup2.csv
使い方: python3 scripts/build_person_readings_tsk.py
"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PARSED = ROOT / "poc" / "recon-20261025-tottori-shimane-kochi" / "parsed"
OUT = ROOT / "i18n" / "person-names"
PREFS = ("31", "32", "39")
WS = re.compile(r"[\s　・･]+")


def norm(s: str) -> str:
    return WS.sub("", s or "")


def hira(s: str) -> str:
    return "".join(chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c for c in norm(s))


def load_json(p):
    return json.load(open(ROOT / p, encoding="utf-8"))


def people_index(pref: str, ai: str) -> dict[tuple[str, str], dict]:
    d = {}
    for r in json.load(open(PARSED / f"people-{pref}-{ai}.json", encoding="utf-8")):
        d[(r["code"], norm(r["name"]))] = r
    return d


# 運営者が公式ページを目視して確かめた読み（2026-10-25）。(団体コード, 氏名) -> (姓の読み, 名の読み, 出典URL, 確かめ方)
OPERATOR_CONFIRMED = {
    ("392090", "山崎誠一"): ("やまさき", "せいいち", "https://www.city.tosashimizu.kochi.jp/fs/6/5/6/6/1/1/_/R8.9.14_giinmeibo.pdf", "運営者が市の議員名簿（令和8年9月14日現在）で目視：山崎 誠一（やまさき せいいち）第64代議長・市民クラブ"),
    ("392090", "吉村政朗"): ("よしむら", "せいろう", "https://www.city.tosashimizu.kochi.jp/fs/6/5/6/6/1/1/_/R8.9.14_giinmeibo.pdf", "運営者が市の議員名簿（令和8年9月14日現在）で目視：吉村 政朗（よしむら せいろう）第63代副議長・希望"),
    ("312029", "渡邉穣爾"): ("わたなべ", "じょうじ", "https://www.city.yonago.lg.jp/2919.htm", "運営者が市の議員紹介で目視：渡辺 穣爾（わたなべ じょうじ）議長（市の表記は渡辺、県の名簿は渡邉。同一人物）"),
}
KANA = re.compile(r"^[ぁ-ゟァ-ヿー]+$")


def load_f2_names() -> dict[tuple[str, str], list[dict]]:
    """補い調査（氏名の読み）。Grok の行は列が1つ多いことがあるので、位置7・8を読みとし、10列目以降をすべて抜き書き扱いにする。"""
    d: dict[tuple[str, str], list[dict]] = {}
    for ai, label in (("grok", "Grok"), ("composer", "Composer")):
        f = ROOT / "_ai-out" / f"followup2-names-{ai}.csv"
        if not f.exists():
            continue
        for r in list(csv.reader(open(f, encoding="utf-8-sig", newline="")))[1:]:
            if len(r) < 11 or not r[1]:
                continue
            sy, my = r[7].strip(), r[8].strip()
            d.setdefault((r[1], norm(r[4])), []).append({
                "sei": r[5].strip(), "mei": r[6].strip(),
                "sei_yomi": sy if KANA.match(sy) else "", "mei_yomi": my if KANA.match(my) else "",
                "excerpt": " ".join(c for c in r[10:] if c), "note": "", "src_url": r[9].strip(), "start_url": "", "ai": label,
            })
    return d


def load_f2_chairs() -> dict[tuple[str, str], list[dict]]:
    d: dict[tuple[str, str], list[dict]] = {}
    for pref in PREFS:
        for ai in ("grok", "composer"):
            f = PARSED / f"people-{pref}-{ai}-f2.json"
            if f.exists():
                for r in json.load(open(f, encoding="utf-8")):
                    d.setdefault((r["code"], norm(r["name"])), []).append(r)
    return d


def persons() -> list[tuple]:
    out = []
    gov = {r["pref_code"]: r for r in load_json("data/pref_governor.json")["data"]} if "data" in load_json("data/pref_governor.json") else {}
    pa = {r["pref_code"]: r for r in load_json("data/pref_assembly.json")["data"]}
    for pref in PREFS:
        pcode = {"31": "310000", "32": "320005", "39": "390003"}[pref]
        pname = {"31": "鳥取県", "32": "島根県", "39": "高知県"}[pref]
        if pref in gov:
            out.append((pcode, pname, "知事", gov[pref]["氏名"]))
        ch = pa[pref]["正副議長"]
        out.append((pcode, pname, "県議会議長", ch["議長氏名"]))
        out.append((pcode, pname, "県議会副議長", ch["副議長氏名"]))
        for r in load_json(f"data/m2_1_chief_{pref}.json")["data"]:
            out.append((r["area_code"], r["市区町村名"], "首長（市町村長）", r["氏名"]))
        for r in load_json(f"data/gikai_council_{pref}.json")["data"]:
            c = r["正副議長"]
            out.append((r["area_code"], r["市区町村名"], "議長", c["議長氏名"]))
            out.append((r["area_code"], r["市区町村名"], "副議長", c["副議長氏名"]))
    return [p for p in out if p[3]]


def main() -> None:
    idx = {pref: (people_index(pref, "grok"), people_index(pref, "composer")) for pref in PREFS}
    extra = load_f2_names()
    for k, v in load_f2_chairs().items():
        extra.setdefault(k, []).extend(v)
    inp, rd, fu = [], [], []
    for i, (code, org, role, name) in enumerate(persons(), 1):
        pref = code[:2]
        g, c = idx[pref]
        key = (code, norm(name))
        a, b = g.get(key), c.get(key)
        pid = f"tsk-{i:03d}"
        inp.append([pid, code, org, role, norm(name), ""])
        sei = mei = ""
        recs = [r for r in (a, b) if r] + extra.get(key, [])
        for r in recs:
            if r and r["sei"] and r["mei"] and r["sei"] + r["mei"] == norm(name):
                sei, mei = r["sei"], r["mei"]
                break
        if not sei and re.search(r"[\s　]", name):
            sei, mei = re.split(r"[\s　]+", name.strip(), maxsplit=1)
        status, how, src, sy, my = "確認できず", "", "", "", ""
        if sei and mei:
            cand = []
            for r in recs:
                if r and r["sei_yomi"] and r["mei_yomi"]:
                    exc = hira(r["excerpt"] + r["note"])
                    ok = hira(r["sei_yomi"]) in exc and hira(r["mei_yomi"]) in exc
                    cand.append((r, ok))
            reads = {(hira(r["sei_yomi"]), hira(r["mei_yomi"])) for r, _ in cand}
            reads_ok = {(hira(r["sei_yomi"]), hira(r["mei_yomi"])) for r, ok in cand if ok}
            if len(reads_ok) == 1:
                r = next(r for r, ok in cand if ok)
                sy, my = r["sei_yomi"], r["mei_yomi"]
                status, src = "確定", (r["src_url"] or r["start_url"])
                ais = sorted({x["ai"] or "?" for x, ok in cand if ok})
                how = "抜き書きに氏名と読み（" + "・".join(ais) + "）" + ("。2系統が一致" if len(ais) == 2 else "。片側のみ")
            elif len(reads_ok) > 1 or len(reads) > 1:
                how = "読みが食い違い"
            elif cand:
                how = "読みが抜き書きに無い"
            else:
                how = "読みが出ていない"
        else:
            how = "姓名の区切りを決められない"
        if (code, norm(name)) in OPERATOR_CONFIRMED and sei and mei:
            sy, my, src, how = OPERATOR_CONFIRMED[(code, norm(name))]
            status = "確定"
        rd.append([pid, code, org, role, norm(name), sei, mei, sy if status == "確定" else "", my if status == "確定" else "", status, src, how])
        if status != "確定":
            known = ""
            fu.append([pid, code, org, role, norm(name), sei, mei, how, (a or b or {}).get("src_url", "")])
    with open(OUT / "input-tottori-shimane-kochi.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f); w.writerow(["id", "団体コード", "団体名", "役職", "氏名（データの表記）", "参考URL（あれば）"]); w.writerows(inp)
    with open(OUT / "readings-tottori-shimane-kochi.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f); w.writerow(["id", "団体コード", "団体名", "役職", "氏名（データの表記）", "姓", "名", "姓の読み", "名の読み", "状態", "出典URL", "確かめ方"]); w.writerows(rd)
    with open(OUT / "input-followup2.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f); w.writerow(["id", "団体コード", "団体名", "役職", "氏名（データの表記）", "姓", "名", "前回の状況", "前回見た資料"]); w.writerows(fu)
    print("人数", len(inp), "確定", sum(1 for r in rd if r[9] == "確定"), "補い", len(fu))


main()
