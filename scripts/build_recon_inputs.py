# -*- coding: utf-8 -*-
"""県を加える回の、外部AI（Grok・Composer）向けの調査入力CSVを作る（県引数。D-17）。

鳥取・島根・高知の回（poc/recon-20261025-tottori-shimane-kochi/）で手で作った入力と同じ形を、機械で作る。
入力: data/municipality_master_NN.json・data/m2_1_chief_NN.json・data/pref_governor.json・data/pref_assembly.json
      data/municipality_kana.json（県の6桁コード）・data/forest_tax_r6_trial.json・<--out>/pref-base.json
出力（<--out>/）:
  input-people-NN.csv  … 知事・県議会の正副議長・各市町村の首長と正副議長（1人1行）
  input-council-NN.csv … 県議会と各市町村議会（1議会1行）
  input-forest.csv     … 県（県自身）と各市町村の令和6年度の譲与額（円）・使途公表URL
政令指定都市の区は議会・首長を持たないので入れない（市の行で答える）。
  python scripts/build_recon_inputs.py --pref 22 25 30 --prefix sz sg wk --out poc/recon-20261026-shizuoka-shiga-wakayama
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(p: str):
    return json.loads((ROOT / p).read_text(encoding="utf-8"))


def norm(s: str | None) -> str:
    return (s or "").replace(" ", "").replace("　", "")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pref", nargs="+", required=True)
    ap.add_argument("--prefix", nargs="+", required=True, help="県ごとの id の接頭辞（--pref と同じ順）")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    if len(a.pref) != len(a.prefix):
        raise SystemExit("--pref と --prefix の数が合わない")
    out = ROOT / a.out
    out.mkdir(parents=True, exist_ok=True)
    kana = load("data/municipality_kana.json")["data"]
    pcode6 = {r["pref_code"]: r["area_code"] for r in kana if r["level"] == "prefecture"}
    gov = {r["pref_code"]: r for r in load("data/pref_governor.json")["data"]}
    asm = {r["pref_code"]: r for r in load("data/pref_assembly.json")["data"]}
    forest = {r["area_code"]: r for r in load("data/forest_tax_r6_trial.json")["data"]}
    pbase = json.loads((out / "pref-base.json").read_text(encoding="utf-8"))
    frows, fi = [], 0
    for pref, px in zip(a.pref, a.prefix):
        master = [r for r in load(f"data/municipality_master_{pref}.json")["data"] if r["city_name"]]
        chief = {r["area_code"]: r for r in load(f"data/m2_1_chief_{pref}.json")["data"]}
        pname = master[0]["pref_name"]
        p6 = pcode6[pref]
        rows, n = [], 0

        def add(code, org, role, name, ref):
            nonlocal n
            n += 1
            rows.append([f"{px}-{n:03d}", code, org, role, name, ref])

        g = gov.get(pref) or {}
        kai = g.get("回") or g.get("期")
        add(p6, pname, "知事", norm(g.get("氏名")),
            f"データ上の当選年月日 {g.get('当選年月日')}" + (f"・{kai}期" if kai else "") if g.get("氏名") else "データに無い")
        ch = (asm.get(pref) or {}).get("正副議長") or {}
        add(p6, pname, "県議会議長", norm(ch.get("議長氏名")), "データ上の氏名（参考。現職か確かめる）" if ch.get("議長氏名") else "データに無い")
        add(p6, pname, "県議会副議長", norm(ch.get("副議長氏名")), "データ上の氏名（参考。現職か確かめる）" if ch.get("副議長氏名") else "データに無い")
        for m in master:
            c = chief.get(m["area_code"]) or {}
            add(m["area_code"], m["city_name"], "首長", norm(c.get("氏名")),
                f"データ上の当選年月日 {c.get('当選年月日')}・{c.get('回')}回" if c.get("氏名") else "データに無い")
            add(m["area_code"], m["city_name"], "議長", "", "データに無い")
            add(m["area_code"], m["city_name"], "副議長", "", "データに無い")
        with open(out / f"input-people-{pref}.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["id", "団体コード", "団体名", "役職", "氏名（データの表記）", "参考（データ上の当選日など）"])
            w.writerows(rows)
        with open(out / f"input-council-{pref}.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["団体コード", "団体名"])
            w.writerow([p6, f"{pname}議会"])
            for m in master:
                w.writerow([m["area_code"], f"{m['city_name']}議会"])
        pb = pbase[pref]
        fi += 1
        frows.append([f"fr-{fi:03d}", pref, f"{pname}（県自身）", pb["jouyo_yen"], pb.get("shito_url") or ""])
        for m in master:
            fr = forest[m["area_code"]]
            fi += 1
            frows.append([f"fr-{fi:03d}", m["area_code"], m["city_name"], fr["jouyo_total_sen"] * 1000, fr.get("shito_url") or ""])
        print(pref, pname, "人", len(rows), "議会", len(master) + 1)
    with open(out / "input-forest.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "団体コード", "団体名", "令和6年度の譲与額_円（総務省）", "使途公表のURL（林野庁一覧）"])
        w.writerows(frows)
    print("森林", len(frows))


main()
