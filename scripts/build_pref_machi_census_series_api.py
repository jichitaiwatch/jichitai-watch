# -*- coding: utf-8 -*-
"""L-18：都道府県版「まち」の国勢調査・課税系列（産業3区分・単独世帯割合・1人あたり課税対象所得）を e-Stat API から作る。
出典: e-Stat 社会・人口統計体系 都道府県データ 基礎データ（A 人口・世帯 0000010101、C 経済基盤 0000010103、F 労働 0000010106）。
市町村版（build_exp_series_api.py の exp_machi_census）と同じ項目・同じ算出式。各項目は最新から10単位。値は推定で埋めない（D-25）。
使い方: ESTAT_APPID=... python scripts/build_pref_machi_census_series_api.py     出力: data/exp_pref_machi_census.json
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_exp_pref_series_api as bp  # noqa: E402
from build_exp_series_api import TODAY, last_units  # noqa: E402
from pref_args import ROOT  # noqa: E402

bp.TABLES.update({"C": "0000010103", "F": "0000010106"})
ITEMS = [
    ("industry_1st", "F", "F2201", "人"), ("industry_2nd", "F", "F2211", "人"), ("industry_3rd", "F", "F2221", "人"),
    ("single_households", "A", "A810105", "世帯"), ("general_households", "A", "A710101", "世帯"),
    ("taxable_income_kjpy", "C", "C120110", "千円"), ("taxpayers", "C", "C120120", "人"),
]


def main():
    areas_meta = {c["@code"]: c["@name"] for c in bp.meta(bp.TABLES["K"])["area"]}
    areas = sorted(a for a in areas_meta if re.fullmatch(r"\d{2}000", a) and 1 <= int(a[:2]) <= 47)
    if len(areas) != 47:
        raise SystemExit(f"地域が47県でない: {len(areas)}")
    raw = {}
    for key, tk, code, unit in ITEMS:
        raw[key] = bp.fetch(tk, code, unit, areas)
        print(key, code, "取得", len(raw[key]), "地域", flush=True)
    rows = []
    for a in areas:
        s = {}
        for key, *_ in ITEMS:
            pts = raw[key].get(a)
            if pts:
                s[key] = [list(p) for p in last_units(pts)]
        if "single_households" in s and "general_households" in s:
            g = dict((y, v) for y, v in s["general_households"])
            s["single_household_ratio_pct"] = [[y, None if (v is None or g.get(y) in (None, 0)) else round(v / g[y] * 100, 1)] for y, v in s["single_households"]]
        if "taxable_income_kjpy" in s and "taxpayers" in s:
            tp = dict((y, v) for y, v in s["taxpayers"])
            s["taxable_income_per_taxpayer_man"] = [[y, None if (v is None or tp.get(y) in (None, 0)) else round(round(v / 1000) * 100 / tp[y], 1)] for y, v in s["taxable_income_kjpy"]]
        rows.append({"area_code": a, "name": areas_meta[a], "series": s})
    res = {
        "sources": [{"source_url": "https://www.e-stat.go.jp/regional-statistics/ssdsview/prefecture",
                     "api": "e-Stat API 3.0 getStatsData（statsDataId " + ",".join(bp.TABLES[k] for k in ("A", "C", "F")) + "）", "fetched_at": TODAY}],
        "period": "系列（各項目の最新から10単位）",
        "updated": TODAY,
        "notes": [
            "出典：e-Stat 社会・人口統計体系 都道府県データ 基礎データ。産業3区分は国勢調査の『常住地による就業者数』（第1次・第2次・第3次）。",
            "単独世帯割合 = 単独世帯数 ÷ 一般世帯数。一人あたり課税対象所得(万円) = 課税対象所得(百万円＝千円を百万円に丸めた値) × 100 ÷ 納税義務者数(人)（市町村版・都道府県版の課税対象所得カードと同一の算出式）。原数値を併載（再計算可）。単位は表のメタ情報から実測してassertしている。",
        ],
        "series_items": {k: {"table": bp.TABLES[tk], "code": c, "unit": u} for k, tk, c, u in ITEMS},
        "data": rows,
    }
    path = ROOT / "data" / "exp_pref_machi_census.json"
    path.write_text(json.dumps(res, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(path.relative_to(ROOT), "地域", len(rows))


if __name__ == "__main__":
    main()
