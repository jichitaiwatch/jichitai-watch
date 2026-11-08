# -*- coding: utf-8 -*-
"""L-18：住民基本台帳ベースの10年系列（人口・世帯数・高齢化率・出生/死亡/転入/転出）を都道府県別に生成する。
市町村版 build_juki_series.py と同じ定義・同じ解決処理（列は見出しから解決・欠損は埋めない・D-25）を使う。

原資料（総務省「住民基本台帳に基づく人口、人口動態及び世帯数」【総計】都道府県別。e-Stat ファイル）:
  平成29年(2017)〜令和7年(2025)の1月1日現在＝e-Stat（IDS）。令和8年(2026)＝総務省サイト掲載ファイル（人口・動態 000892948、年齢階級別 000892949）。
入力は --src に置いた <statInfId>.bin と soumu_<番号>.xlsx。 使い方: python scripts/build_pref_juki_series.py [--src DIR]
出力: data/exp_pref_juki.json（地域コード NN000。47県）
"""
from __future__ import annotations

import datetime
import json
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_juki_series as bj  # noqa: E402
from pref_args import ROOT  # noqa: E402

KEYS = ["population", "households", "aging_rate_pct", "births", "deaths", "natural_change", "in_migration", "out_migration", "social_change"]


def main():
    argv = sys.argv[1:]
    src = Path(argv[argv.index("--src") + 1]) if "--src" in argv else ROOT / "poc" / "recon-20261108-pref-juki"
    ids = {int(k): (v["pop"], v["age"]) for k, v in json.loads((src / "ids.json").read_text(encoding="utf-8")).items()}
    ids[2026] = ("soumu_892948", "soumu_892949")

    def locate(fid: str) -> Path:
        if fid == "soumu_892948":
            return ROOT / "poc" / "recon-20261012-juki-r8" / "soumu_000892948_juki_pref_pop_hh_r8.xlsx"
        if fid == "soumu_892949":
            return src / "soumu_892949.xlsx"
        return src / f"{fid}.bin"

    prefs = [f"{i:02d}" for i in range(1, 48)]
    series = {k: {p: [] for p in prefs} for k in KEYS}
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        for y in sorted(ids):
            pop_id, age_id = ids[y]
            rows, _ = bj.open_rows(locate(pop_id), tmp)
            codes = {bj.norm(r[0]) for r in rows if re.fullmatch(r"\d{6}", bj.norm(r[0])) and bj.norm(r[0])[2:5] == "000"}
            if len(codes) != 47:
                raise bj.Abort(f"{y} 都道府県コードが47でない: {len(codes)}")
            pop, yrs, cols = bj.read_pop(locate(pop_id), "", codes, tmp)
            age, _ = bj.read_age(locate(age_id), codes, tmp)
            fy = sorted({bj.wareki_to_year(s) for s in yrs})
            if (y - 1) not in fy:
                raise bj.Abort(f"{y}年ファイルの動態対象年が {y-1} でない: {yrs}")
            for code in codes:
                p5 = code[:2]
                p = pop.get(code)
                if p:
                    series["population"][p5].append([y, p["pop"]])
                    series["households"][p5].append([y, p["hh"]])
                    fyr = y - 1
                    series["births"][p5].append([fyr, p["birth"]])
                    series["deaths"][p5].append([fyr, p["death"]])
                    series["natural_change"][p5].append([fyr, p["birth"] - p["death"]])
                    series["in_migration"][p5].append([fyr, p["in"]])
                    series["out_migration"][p5].append([fyr, p["out"]])
                    series["social_change"][p5].append([fyr, p["in"] - p["out"]])
                a = age.get(code)
                if a:
                    if p and a[0] != p["pop"]:
                        raise bj.Abort(f"{y} {code} 年齢別総数{a[0]}が人口{p['pop']}と不一致")
                    series["aging_rate_pct"][p5].append([y, round(a[1] * 100 / a[0], 2)])
            print(f"{y}: 人口・動態 {len(pop)} / 年齢 {len(age)} 県", flush=True)

    data = [{"area_code": f"{p}000", "series": {k: v[p] for k, v in series.items() if v[p]}} for p in prefs if any(v[p] for v in series.values())]
    env = {
        "sources": ["総務省「住民基本台帳に基づく人口、人口動態及び世帯数」【総計】都道府県別（人口・動態／年齢階級別）平成29年〜令和8年1月1日現在（e-Stat・総務省サイト）"],
        "period": "人口・世帯数・高齢化率は2017〜2026年の各1月1日現在。出生・死亡・転入・転出は2016〜2025年（各1〜12月）",
        "updated": datetime.date.today().isoformat(),
        "notes": [
            "高齢化率(％)＝65歳以上人口÷総数×100（5歳階級8列の合算、小数第2位）。",
            "自然増減＝出生−死亡、社会増減＝転入−転出（転入・転出は国内・国外の計）。原資料の自然増減数と出生−死亡の一致を全件確認。",
            "住民基本台帳（外国人住民を含む【総計】）に基づく。国勢調査の人口とは一致しない。",
        ],
        "series_items": KEYS,
        "coverage": {"prefectures": len(data)},
        "data": data,
    }
    path = ROOT / "data" / "exp_pref_juki.json"
    path.write_text(json.dumps(env, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{path.relative_to(ROOT)} 県{len(data)} 点数={sorted({len(d['series']['population']) for d in data})}")


if __name__ == "__main__":
    main()
