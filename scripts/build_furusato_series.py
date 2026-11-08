# -*- coding: utf-8 -*-
"""L-18：ふるさと納税の受入額・受入件数の10年度系列（平成28〜令和7年度）を市区町村別に生成する。

原資料: 総務省「各団体のふるさと納税受入額及び受入件数の推移（平成20年度〜令和7年度）」（main_content/001084990.xlsx、
  シート「各団体一覧」、金額＝千円・件数＝件）。団体は「都道府県名＋団体名」で自治体マスタに突合する（突合できない団体があれば中断）。
欠損セル（空・「-」など）はその年度を出さない（推定で埋めない・D-25）。
使い方: python scripts/build_furusato_series.py --xlsx PATH [--prefs 21,23,...]
出力: data/exp_furusato[_県コード].json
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
SOURCE_URL = "https://www.soumu.go.jp/main_content/001084990.xlsx"
FY_FROM, FY_TO = 2016, 2025  # 平成28〜令和7年度の10年度


class Abort(SystemExit):
    pass


def wareki(s: str) -> int:
    s = unicodedata.normalize("NFKC", str(s)).replace(" ", "")
    m = re.fullmatch(r"(平成|令和)(\d+|元)年度", s)
    if not m:
        raise Abort(f"年度見出しを解釈できない: {s!r}")
    n = 1 if m.group(2) == "元" else int(m.group(2))
    return (1988 if m.group(1) == "平成" else 2018) + n


def num(v):
    if v is None or v == "":
        return None
    if isinstance(v, (int, float)):
        return v
    s = str(v).replace(",", "").strip()
    return float(s) if re.fullmatch(r"-?\d+(\.\d+)?", s) else None


def clean(x: float):
    return int(x) if float(x).is_integer() else round(x, 3)


def main():
    argv = sys.argv[1:]
    xlsx = Path(argv[argv.index("--xlsx") + 1])
    prefs = argv[argv.index("--prefs") + 1].split(",") if "--prefs" in argv else ALL_PREFS
    rows = list(openpyxl.load_workbook(xlsx, read_only=True, data_only=True).worksheets[0].iter_rows(values_only=True))
    hi = next(i for i, r in enumerate(rows[:10]) if r and str(r[0]).strip() == "団体名")
    ycol = {}
    for c, v in enumerate(rows[hi]):
        if v and re.search(r"年度", str(v)):
            ycol[wareki(v)] = c  # 金額の列。件数は次の列
    sub = [str(x).strip() if x else "" for x in rows[hi + 2]]
    for y, c in ycol.items():
        if sub[c] != "金額" or sub[c + 1] != "件数":
            raise Abort(f"{y}年度の列が 金額/件数 の並びでない: {sub[c]},{sub[c+1]}")
    idx = {}
    for r in rows[hi + 3:]:
        if r and r[0] and r[1]:
            key = (unicodedata.normalize("NFKC", str(r[0])).strip(), unicodedata.normalize("NFKC", str(r[1])).strip())
            if key in idx:
                raise Abort(f"団体が重複: {key}")
            idx[key] = r
    for p in prefs:
        cities = load_master_cities(p)
        pn = unicodedata.normalize("NFKC", load_master_pref_name(p))
        data, nodata, miss = [], [], []
        for code in sorted(cities):
            r = idx.get((pn, unicodedata.normalize("NFKC", cities[code])))
            if r is None:
                miss.append(cities[code])
                continue
            amt, cnt = [], []
            for y in range(FY_FROM, FY_TO + 1):
                a, n = num(r[ycol[y]]), num(r[ycol[y] + 1])
                if a is not None:
                    amt.append([y, clean(a)])
                if n is not None:
                    cnt.append([y, clean(n)])
            s = {k: v for k, v in (("furusato_amount_kjpy", amt), ("furusato_count", cnt)) if v}
            if s:
                data.append({"area_code": code, "name": cities[code], "series": s})
            else:
                nodata.append(code)
        if miss:
            raise Abort(f"{p}: 原資料に突合できない団体 {miss}")
        env = {
            "sources": [f"総務省「各団体のふるさと納税受入額及び受入件数の推移（平成20年度〜令和7年度）」 {SOURCE_URL}"],
            "period": "平成28〜令和7年度（2016〜2025年度）の10年度。金額は千円、件数は件",
            "updated": datetime.date.today().isoformat(),
            "notes": ["受入額・件数とも原資料のまま（加工なし）。空欄・非数値のセルはその年度を出さない。"],
            "series_items": ["furusato_amount_kjpy", "furusato_count"],
            "coverage": {"municipalities": len(data), "no_data": nodata},
            "data": data,
        }
        path = out_path("exp_furusato", p)
        path.write_text(json.dumps(env, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        lens = sorted({len(d["series"].get("furusato_amount_kjpy", [])) for d in data})
        print(f"{path.relative_to(ROOT)} 団体{len(data)} データ無し{len(nodata)} 金額の点数={lens}")


if __name__ == "__main__":
    main()
