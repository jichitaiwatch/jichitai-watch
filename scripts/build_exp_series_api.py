# -*- coding: utf-8 -*-
"""L-18 拡充：e-Stat API（社会・人口統計体系 基礎データ・廃置分合処理済）から長期系列を作る。

作るもの（市区町村。県ごとに data/{basename}[_県コード].json。岐阜は接尾辞なし）:
  exp_machi_census   産業3区分（常住地）・単独世帯割合・課税対象所得（一人あたり）
  exp_iryo           医療機関数・医師数
  exp_kyoiku         幼稚園・小学校・中学校の数と園児・児童・生徒数
  exp_hoiku          保育所等の数（2022年と2023年は連続しない注記つき）

使い方:
  export ESTAT_APPID=...           # e-Stat のアプリケーションID（値はファイル・リポジトリに書かない）
  python scripts/build_exp_series_api.py                 # 既定＝対象12県すべて
  python scripts/build_exp_series_api.py --prefs 21,23   # 県を絞る

規律:
  - 値は推定で埋めない。API が値を返さない（'-'・'…'・欠）年は None のまま残す（D-25）。
  - 1団体あたりの系列は「その項目の最新から数えて10単位（10年・10回）」まで。
  - 自治体マスタの area_code（6桁）の先頭5桁が API の地域コード。マスタにあって API に無い団体は coverage に残す。
  - 比較値（全国平均・順位）は算出しない（集計段で付与）。
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pref_args import DEFAULT_PREF, ROOT, load_master_cities, out_path  # noqa: E402

ALL_PREFS = ["21", "22", "23", "24", "25", "30", "31", "32", "33", "34", "35", "39"]
MAX_UNITS = 10
TODAY = date.today().isoformat()
API = "https://api.e-stat.go.jp/rest/3.0/app/json"

# テーブル（statsDataId）: A 人口・世帯 / C 経済基盤 / E 教育 / F 労働 / I 健康・医療 / J 福祉・社会保障
T = {"A": "0000020201", "C": "0000020203", "E": "0000020205", "F": "0000020206", "I": "0000020209", "J": "0000020210"}

# 系列の定義: グループ → [(系列キー, テーブル, 項目コード)]
GROUPS: dict[str, list[tuple[str, str, str]]] = {
    "exp_machi_census": [
        ("industry_1st", "F", "F2201"), ("industry_2nd", "F", "F2211"), ("industry_3rd", "F", "F2221"),
        ("single_households", "A", "A810105"), ("general_households", "A", "A710101"),
        ("taxable_income_kjpy", "C", "C120110"), ("taxpayers", "C", "C120120"),
    ],
    "exp_iryo": [
        ("hospitals", "I", "I510120"), ("clinics", "I", "I5102"), ("dental_clinics", "I", "I5103"),
        ("doctors", "I", "I6100"),
    ],
    "exp_kyoiku": [
        ("kindergartens", "E", "E1101"), ("kindergarten_children", "E", "E1501"),
        ("elementary_schools", "E", "E2101"), ("elementary_pupils", "E", "E2501"),
        ("junior_high_schools", "E", "E3101"), ("junior_high_pupils", "E", "E3501"),
    ],
    "exp_hoiku": [
        ("nursery_old_def", "J", "J2503"), ("nursery_new_def", "J", "J250302"),
    ],
}

NOTES = {
    "exp_machi_census": [
        "出典：e-Stat 社会・人口統計体系 市区町村データ 基礎データ（廃置分合処理済＝合併前の値は現在の市区町村の範囲に合算済み）。",
        "産業3区分は国勢調査の『常住地による就業者数』（第1次・第2次・第3次）。現行の産業構成比カード（従業地ベース）とは基準が異なる。",
        "単独世帯割合 = 単独世帯数 ÷ 一般世帯数。一人あたり課税対象所得(万円) = 課税対象所得(百万円＝千円を百万円に丸めた値) × 100 ÷ 納税義務者数(人)（現行の課税対象所得カード data/m1_2c_taxable_income*.json と同一の算出式で、最新年の値が一致する）。原数値を併載（再計算可）。単位は表のメタ情報から実測してassertしている（千円・人）。",
    ],
    "exp_iryo": ["出典：e-Stat 社会・人口統計体系 基礎データ。医療機関数は毎年（10月1日現在）、医師数は隔年（12月31日現在）。"],
    "exp_kyoiku": ["出典：e-Stat 社会・人口統計体系 基礎データ（学校基本調査）。毎年（5月1日現在）。"],
    "exp_hoiku": [
        "出典：e-Stat 社会・人口統計体系 基礎データ（社会福祉施設等調査）。2017年まで（詳細票）と2018年以降（基本票）で系列が分かれる。",
        "令和5年（2023）調査から幼保連携型認定こども園が調査対象外となったため、2023年は2022年までと連続しない（出典：厚生労働省 令和5年社会福祉施設等調査の概況）。",
    ],
}


def api(path: str, params: dict) -> dict:
    app = os.environ.get("ESTAT_APPID")
    if not app:
        raise SystemExit("環境変数 ESTAT_APPID（e-Stat アプリケーションID）が必要")
    q = dict(params, appId=app)
    cmd = ["curl", "-sS", "-m", "300", "-G", f"{API}/{path}"]
    for k, v in q.items():
        cmd += ["--data-urlencode", f"{k}={v}"]
    out = subprocess.run(cmd, capture_output=True, check=True).stdout
    return json.loads(out)


# 単位の誤認（1/1000のずれ）を防ぐ。表のメタ情報の単位がこれと一致しなければ中断する（content-spec-v1.md §7.11の教訓）
EXPECT_UNIT = {"C120110": "千円", "C120120": "人", "F2201": "人", "F2211": "人", "F2221": "人",
               "A810105": "世帯", "A710101": "世帯", "I6100": "人"}

_meta_cache: dict[str, dict] = {}


def meta(table_key: str) -> dict:
    tid = T[table_key]
    if tid not in _meta_cache:
        d = api("getMetaInfo", {"statsDataId": tid})["GET_META_INFO"]
        if d["RESULT"]["STATUS"] != 0:
            raise SystemExit(f"getMetaInfo 失敗 {tid}: {d['RESULT']}")
        cls = {c["@id"]: (c["CLASS"] if isinstance(c["CLASS"], list) else [c["CLASS"]])
               for c in d["METADATA_INF"]["CLASS_INF"]["CLASS_OBJ"]}
        _meta_cache[tid] = cls
    return _meta_cache[tid]


def fetch_item(table_key: str, code: str, areas: list[str]) -> dict[str, dict[str, str | None]]:
    """項目1つ・地域の一覧 → {地域コード5桁: {年: 値文字列 or None}}。年は '2020' のような西暦4桁（年度も同様）。"""
    tid = T[table_key]
    m = meta(table_key)
    items = {x["@code"]: x for x in m["cat01"]}
    if code not in items:
        raise SystemExit(f"{tid} に項目 {code} が無い")
    want = EXPECT_UNIT.get(code)
    if want is not None and items[code].get("@unit") != want:
        raise SystemExit(f"単位が想定と違う {code}: {items[code].get('@unit')}（想定 {want}）")
    out: dict[str, dict[str, str | None]] = defaultdict(dict)
    CH = 100  # 1回あたりの地域数（APIの上限は cdArea 100個）
    for i in range(0, len(areas), CH):
        start = 1
        while True:
            d = api("getStatsData", {"statsDataId": tid, "cdCat01": code, "cdArea": ",".join(areas[i:i + CH]),
                                     "limit": 100000, "startPosition": start, "metaGetFlg": "N", "cntGetFlg": "N"})["GET_STATS_DATA"]
            if d["RESULT"]["STATUS"] not in (0, 1):  # 1 = 該当データなし
                raise SystemExit(f"getStatsData 失敗 {tid} {code}: {d['RESULT']}")
            if d["RESULT"]["STATUS"] == 1:
                break
            v = d["STATISTICAL_DATA"]["DATA_INF"].get("VALUE", [])
            v = v if isinstance(v, list) else [v]
            for x in v:
                y = re.match(r"(\d{4})", x["@time"])
                # 時間コードは '2020000000' のような形式。先頭4桁＝西暦
                year = y.group(1)
                s = x.get("$")
                out[x["@area"]][year] = s if (s is not None and re.fullmatch(r"-?\d+(\.\d+)?", s)) else None
            nxt = d["STATISTICAL_DATA"]["RESULT_INF"].get("NEXT_KEY")
            if not nxt:
                break
            start = nxt
    return out


def num(s: str | None):
    if s is None:
        return None
    f = float(s)
    return int(f) if f == int(f) else f


def last_units(points: dict[str, str | None]) -> list[tuple[int, object]]:
    """表にある年のうち最新から数えて MAX_UNITS 個（値が None の年も数える＝欠損を隠さない）。"""
    years = sorted(points)[-MAX_UNITS:]
    return [(int(y), num(points[y])) for y in years]


def build_group(gname: str, specs, prefs: list[str]):
    masters = {p: load_master_cities(p) for p in prefs}  # area6 → name
    area5_by_pref = {p: {a[:5]: a for a in masters[p]} for p in prefs}
    all_areas = sorted({a5 for p in prefs for a5 in area5_by_pref[p]})
    raw: dict[str, dict[str, dict]] = {}
    for key, tk, code in specs:
        raw[key] = fetch_item(tk, code, all_areas)
    for p in prefs:
        rows = []
        missing: list[str] = []
        for a5, a6 in sorted(area5_by_pref[p].items()):
            series = {}
            for key, _, _ in specs:
                pts = raw[key].get(a5)
                if pts:
                    series[key] = last_units(pts)
            if not series:
                missing.append(a6)
            rows.append({"area_code": a6, "name": masters[p][a6], "series": series})
        derive(gname, rows)
        res = {
            "sources": [{"source_url": "https://www.e-stat.go.jp/regional-statistics/ssdsview/municipality",
                         "api": "e-Stat API 3.0 getStatsData（statsDataId " + ",".join(sorted({T[tk] for _, tk, _ in specs})) + "）",
                         "fetched_at": TODAY}],
            "period": "系列（各項目の最新から10単位）",
            "updated": TODAY,
            "notes": NOTES[gname],
            "series_items": {key: {"table": T[tk], "code": code} for key, tk, code in specs},
            "coverage": {"municipalities": len(rows), "no_data": missing},
            "data": rows,
        }
        path = out_path(gname, p)
        path.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"  {path.relative_to(ROOT)}  団体{len(rows)}  データ無し{len(missing)}")


def derive(gname: str, rows: list[dict]) -> None:
    """派生値（原数値と同じ年のものだけ）。再計算できるよう原数値は残す。"""
    for r in rows:
        s = r["series"]
        if gname == "exp_machi_census":
            if "single_households" in s and "general_households" in s:
                g = dict(s["general_households"])
                s["single_household_ratio_pct"] = [
                    (y, None if (v is None or g.get(y) in (None, 0)) else round(v / g[y] * 100, 1))
                    for y, v in s["single_households"]
                ]
            if "taxable_income_kjpy" in s and "taxpayers" in s:
                tp = dict(s["taxpayers"])
                s["taxable_income_per_taxpayer_man"] = [
                    (y, None if (v is None or tp.get(y) in (None, 0)) else round(round(v / 1000) * 100 / tp[y], 1))
                    for y, v in s["taxable_income_kjpy"]
                ]
        if gname == "exp_hoiku" and "nursery_old_def" in s and "nursery_new_def" in s:
            # 2017年まで（詳細票）＋2018年以降（基本票）を年でつなぐ（最新から10年）。2022→2023は定義が連続しない（NOTES）
            merged = {y: v for y, v in s["nursery_old_def"]}
            merged.update({y: v for y, v in s["nursery_new_def"]})
            s["nursery_facilities"] = sorted(merged.items())[-MAX_UNITS:]


def main():
    prefs = ALL_PREFS
    if "--prefs" in sys.argv:
        prefs = sys.argv[sys.argv.index("--prefs") + 1].split(",")
    only = None
    if "--group" in sys.argv:
        only = sys.argv[sys.argv.index("--group") + 1]
    for g, specs in GROUPS.items():
        if only and g != only:
            continue
        print(g)
        build_group(g, specs, prefs)


if __name__ == "__main__":
    main()
