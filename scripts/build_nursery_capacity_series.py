# -*- coding: utf-8 -*-
"""L-18：保育所等の利用定員（令和6・7・8年度の各4月1日）を市区町村別に生成する（3時点）。

原資料: こども家庭庁「保育所等関連状況取りまとめ」の参考資料「定員の状況」シート（市区町村別・市区町村からの報告に基づく）。
  令和5年度以前は市区町村別の定員表がないため、取れた3時点だけを出す（欠損年は出さない・D-25）。
定義: 利用定員数＝保育所＋幼保連携型認定こども園＋幼稚園型認定こども園等＋地域型保育事業（「合計」の先頭4列）。
  特例保育等・企業主導型保育事業・地方単独事業は含めない。根拠＝令和6年度の資料3（岐阜市の利用定員数 6,496）が
  この4列の合計と一致することを確認（特例保育等・企業主導型を含めると一致しない）。
団体は「都道府県名＋市区町村名」で自治体マスタに突合（原資料に団体コードがない）。突合できない団体があれば中断。
使い方: python scripts/build_nursery_capacity_series.py --r6 PATH --r7 PATH --r8 PATH [--prefs 21,23,...]
出力: data/exp_nursery_capacity[_県コード].json（系列キー nursery_capacity・単位 人）
"""
from __future__ import annotations

import datetime
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pref_args import ROOT, load_master_cities, load_master_pref_name, out_path  # noqa: E402

import openpyxl  # noqa: E402

ALL_PREFS = ["21", "22", "23", "24", "25", "30", "31", "32", "33", "34", "35", "39"]
TYPES = ["保育所", "幼保連携型認定こども園", "幼稚園型認定こども園", "地域型保育事業"]  # 見出しの先頭一致


class Abort(SystemExit):
    pass


def nfkc(s):
    return unicodedata.normalize("NFKC", str(s)).replace("\n", "").replace(" ", "").strip()


def read(path: Path):
    ws = openpyxl.load_workbook(path, read_only=True, data_only=True)["定員の状況"]
    rows = list(ws.iter_rows(values_only=True))
    hi = next(i for i, r in enumerate(rows[:15]) if r and "都道府県" in [nfkc(x) for x in r if x] and "市区町村" in [nfkc(x) for x in r if x])
    top, hdr = rows[hi - 1], rows[hi]
    c_pref = [nfkc(x) for x in hdr].index("都道府県")
    c_city = [nfkc(x) for x in hdr].index("市区町村")
    c0 = next(i for i, x in enumerate(top) if x and nfkc(x) == "合計")
    for k, t in enumerate(TYPES):
        if not nfkc(hdr[c0 + k]).startswith(t):
            raise Abort(f"{path.name} 合計の{k+1}列目の見出しが想定外: {hdr[c0 + k]!r}（想定 {t}）")
    out = {}
    for r in rows[hi + 1:]:
        if not r or not r[c_city]:
            continue
        key = (nfkc(r[c_pref]), nfkc(r[c_city]))
        vals = r[c0:c0 + 4]
        try:
            v = sum(int(float(str(x).replace(",", ""))) for x in vals)
        except ValueError:
            continue  # 非数値は出さない
        if key in out:
            raise Abort(f"{path.name} 団体が重複: {key}")
        out[key] = v
    return out


def main():
    argv = sys.argv[1:]
    arg = lambda k: Path(argv[argv.index(k) + 1])
    prefs = argv[argv.index("--prefs") + 1].split(",") if "--prefs" in argv else ALL_PREFS
    per_year = {2024: read(arg("--r6")), 2025: read(arg("--r7")), 2026: read(arg("--r8"))}
    for y, d in per_year.items():
        print(f"{y}-04-01: {len(d)}団体", flush=True)
    for p in prefs:
        cities = load_master_cities(p)
        pn = nfkc(load_master_pref_name(p))
        data, nodata, partial = [], [], []
        for code in sorted(cities):
            key = (pn, nfkc(cities[code]))
            pts = [[y, per_year[y][key]] for y in sorted(per_year) if key in per_year[y]]
            if not pts:
                nodata.append(code)
                continue
            if len(pts) < 3:
                partial.append((cities[code], [q[0] for q in pts]))
            data.append({"area_code": code, "name": cities[code], "series": {"nursery_capacity": pts}})
        print(f"{p}: 一部の年だけ {partial}")
        env = {
            "sources": ["こども家庭庁「保育所等関連状況取りまとめ」参考資料「定員の状況」（市区町村別）令和6・7・8年度（各4月1日現在）"],
            "period": "2024・2025・2026年の各4月1日現在の3時点（令和5年度以前は市区町村別の定員表がない）。単位は人",
            "updated": datetime.date.today().isoformat(),
            "notes": [
                "利用定員＝保育所・幼保連携型認定こども園・幼稚園型認定こども園等・地域型保育事業の合計。特例保育等・企業主導型保育事業・地方単独事業は含めない（令和6年度の資料3の利用定員数と一致する定義）。",
                "市区町村からの報告に基づく。令和5年度以前は市区町村別の定員表が公表されていないため系列は3時点。",
            ],
            "series_items": ["nursery_capacity"],
            "coverage": {"municipalities": len(data), "no_data": nodata},
            "data": data,
        }
        path = out_path("exp_nursery_capacity", p)
        path.write_text(json.dumps(env, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"{path.relative_to(ROOT)} 団体{len(data)} データ無し{len(nodata)} {nodata[:5]}")


if __name__ == "__main__":
    main()
