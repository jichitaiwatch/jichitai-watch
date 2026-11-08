# -*- coding: utf-8 -*-
"""L-18：都道府県版「くらし」3枚（看護・消防と救急・警察と安全）の実数系列を e-Stat API から作る。

出典: e-Stat 社会・人口統計体系 都道府県データ 基礎データ（statsDataId 0000010101＝A 人口・世帯、0000010109＝I 健康・医療、
  0000010111＝K 安全）。47都道府県と全国。値は推定で埋めない（'-'・欠は None のまま・D-25）。
各項目は「その項目の最新から数えて10単位（毎年の項目は10年、隔年の項目は10回＝18年）」。
人口あたり（10万人あたり）は同じ年の総人口（A1101）で割った派生値で、人口のある年だけ出す（原数値と人口は併載・再計算可）。
単位は表のメタ情報から実測して assert する（content-spec §7.11 の教訓）。
使い方: ESTAT_APPID=... python scripts/build_exp_pref_series_api.py     出力: data/exp_pref_kurashi.json
"""
from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_exp_series_api import MAX_UNITS, TODAY, api, last_units, num  # noqa: E402
from pref_args import ROOT  # noqa: E402

TABLES = {"A": "0000010101", "I": "0000010109", "K": "0000010111"}
# (系列キー, テーブル, 項目コード, 想定単位, 人口あたり派生を作るか)
ITEMS = [
    ("population", "A", "A1101", "人", False),
    # 看護（医療施設に従事する看護師・准看護師、保健師）
    ("nurses_medical", "I", "I6401", "人", True), ("assistant_nurses_medical", "I", "I6501", "人", True),
    ("public_health_nurses", "I", "I6801", "人", True),
    # 消防と救急
    ("fire_stations", "K", "K1101", "署", False), ("fire_corps_units", "K", "K1104", "団", False),
    ("ambulances", "K", "K1209", "台", True), ("ambulance_dispatches", "K", "K1210", "件", True),
    ("building_fires", "K", "K2102", "件", True), ("fire_casualties", "K", "K2109", "人", True),
    ("fire_damage_kjpy", "K", "K2105", "千円", False),
    # 警察と安全
    ("police_officers", "K", "K4102", "人", True), ("criminal_offenses_known", "K", "K4201", "件", True),
    ("traffic_accidents", "K", "K3101", "件", True), ("traffic_casualties", "K", "K3102", "人", True),
]
_meta: dict[str, dict] = {}


def meta(tid):
    if tid not in _meta:
        d = api("getMetaInfo", {"statsDataId": tid})["GET_META_INFO"]
        if d["RESULT"]["STATUS"] != 0:
            raise SystemExit(f"getMetaInfo 失敗 {tid}: {d['RESULT']}")
        _meta[tid] = {c["@id"]: (c["CLASS"] if isinstance(c["CLASS"], list) else [c["CLASS"]])
                      for c in d["METADATA_INF"]["CLASS_INF"]["CLASS_OBJ"]}
    return _meta[tid]


def fetch(tk, code, unit, areas):
    tid = TABLES[tk]
    it = {x["@code"]: x for x in meta(tid)["cat01"]}
    if code not in it:
        raise SystemExit(f"{tid} に {code} が無い")
    if it[code].get("@unit") != unit:
        raise SystemExit(f"単位が想定と違う {code}: {it[code].get('@unit')}（想定 {unit}）")
    out = defaultdict(dict)
    start = 1
    while True:
        d = api("getStatsData", {"statsDataId": tid, "cdCat01": code, "cdArea": ",".join(areas),
                                 "limit": 100000, "startPosition": start, "metaGetFlg": "N", "cntGetFlg": "N"})["GET_STATS_DATA"]
        if d["RESULT"]["STATUS"] == 1:
            break
        if d["RESULT"]["STATUS"] != 0:
            raise SystemExit(f"getStatsData 失敗 {tid} {code}: {d['RESULT']}")
        v = d["STATISTICAL_DATA"]["DATA_INF"].get("VALUE", [])
        v = v if isinstance(v, list) else [v]
        for x in v:
            s = x.get("$")
            out[x["@area"]][re.match(r"(\d{4})", x["@time"]).group(1)] = s if (s is not None and re.fullmatch(r"-?\d+(\.\d+)?", s)) else None
        nxt = d["STATISTICAL_DATA"]["RESULT_INF"].get("NEXT_KEY")
        if not nxt:
            break
        start = nxt
    return out


def main():
    areas_meta = {c["@code"]: c["@name"] for c in meta(TABLES["K"])["area"]}
    areas = sorted(a for a in areas_meta if a == "00000" or (re.fullmatch(r"\d{2}000", a) and 1 <= int(a[:2]) <= 47))
    if len(areas) != 48:
        raise SystemExit(f"地域が47県＋全国でない: {len(areas)}")
    raw = {}
    for key, tk, code, unit, _ in ITEMS:
        raw[key] = fetch(tk, code, unit, areas)
        print(key, code, "取得", len(raw[key]), "地域", flush=True)
    rows = []
    for a in areas:
        s = {}
        for key, _, _, _, per in ITEMS:
            pts = raw[key].get(a)
            if pts:
                s[key] = last_units(pts)
        pop = {y: v for y, v in (raw["population"].get(a) or {}).items() if v is not None}
        for key, _, _, _, per in ITEMS:
            if per and key in s:
                s[key + "_per100k"] = [[y, round(v * 100000 / float(pop[str(y)]), 2)] for y, v in s[key]
                                       if v is not None and str(y) in pop]
        s["population_same_years"] = {k: [[y, num(pop[str(y)])] for y, _ in s[k] if str(y) in pop]
                                      for k in s if not k.endswith("_per100k") and k != "population" and not k.startswith("population")}
        rows.append({"area_code": a, "name": areas_meta[a], "series": s})
    res = {
        "sources": [{"source_url": "https://www.e-stat.go.jp/regional-statistics/ssdsview/prefecture",
                     "api": "e-Stat API 3.0 getStatsData（statsDataId " + ",".join(TABLES.values()) + "）", "fetched_at": TODAY}],
        "period": f"系列（各項目の最新から{MAX_UNITS}単位。隔年の項目は10回）",
        "updated": TODAY,
        "notes": [
            "出典：e-Stat 社会・人口統計体系 都道府県データ 基礎データ。実数は表の値のまま、10万人あたりは同じ年の総人口（A1101）で割った派生値（人口のある年のみ）。",
            "刑法犯は『認知件数』（警察が把握した件数で、発生件数そのものではない）。",
            "総人口（A1101）は千人単位に丸められた推計人口（例 1,916,000）のため、10万人あたりは概数。",
            "看護師・准看護師は医療施設に従事する人数（隔年）、保健師は保健師数（隔年）。",
        ],
        "series_items": {k: {"table": TABLES[tk], "code": c, "unit": u} for k, tk, c, u, _ in ITEMS},
        "data": rows,
    }
    path = ROOT / "data" / "exp_pref_kurashi.json"
    path.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(path.relative_to(ROOT), "地域", len(rows))


if __name__ == "__main__":
    main()
