# -*- coding: utf-8 -*-
"""L-18：森林環境譲与税の譲与額（市町村分）の年度別系列（令和元〜7年度の7年度）を市区町村別に生成する。

原資料: 総務省「森林環境譲与税 譲与額（都道府県別）」PDF（市町村別を含む）。年度 → main_content ファイルID:
  R1=000668662 R2=000743810 R3=000771643 R4=000874401 R5=000942800 R6=001001827 R7=001068288
各行は「県名 市町村名 9月期 3月期 小計（千円）」で、1行に左右2団体が並ぶ。9月期＋3月期＝小計を全行で確認し、
団体は「都道府県名＋団体名」で自治体マスタに突合する。原資料にない年度は出さない（令和4年度と5年度は原資料のとおり同額）。
10単位の原則に対し、制度が令和元年度開始のため7年度（欠損年を埋めない・D-25）。
使い方: python scripts/build_forest_tax_series.py --pdf-dir DIR [--prefs 21,23,...]   （DIR に <ID>.pdf）
出力: data/exp_forest_tax[_県コード].json（系列キー forest_tax_kjpy・単位千円）
"""
from __future__ import annotations

import datetime
import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pref_args import ROOT, load_master_cities, load_master_pref_name, out_path  # noqa: E402

ALL_PREFS = ["21", "22", "23", "24", "25", "30", "31", "32", "33", "34", "35", "39"]
FILES = {2019: "000668662", 2020: "000743810", 2021: "000771643", 2022: "000874401",
         2023: "000942800", 2024: "001001827", 2025: "001068288"}  # 年度（西暦）→ ファイルID
ROW = re.compile(r"(北海道|東京都|京都府|大阪府|[^\s\d,]{2,3}県)\s+([^\s\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)")


class Abort(SystemExit):
    pass


def nfkc(s):
    return unicodedata.normalize("NFKC", s)


def parse(pdf: Path):
    txt = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, check=True).stdout.decode("utf-8")
    out = {}
    for m in ROW.finditer(txt):
        pref, name, a, b, c = m.groups()
        a, b, c = (int(x.replace(",", "")) for x in (a, b, c))
        if a + b != c:
            raise Abort(f"{pdf.name} {pref}{name}: 9月期{a}+3月期{b}≠小計{c}")
        key = (nfkc(pref), nfkc(name))
        if key in out:
            raise Abort(f"{pdf.name} 団体が重複: {key}")
        out[key] = c
    return out


def main():
    argv = sys.argv[1:]
    pdfdir = Path(argv[argv.index("--pdf-dir") + 1])
    prefs = argv[argv.index("--prefs") + 1].split(",") if "--prefs" in argv else ALL_PREFS
    per_year = {y: parse(pdfdir / f"{fid}.pdf") for y, fid in FILES.items()}
    for y, d in per_year.items():
        print(f"令和{y-2018}年度: {len(d)}行", flush=True)
    for p in prefs:
        cities = load_master_cities(p)
        pn = nfkc(load_master_pref_name(p))
        data, nodata = [], []
        for code in sorted(cities):
            key = (pn, nfkc(cities[code]))
            pts = [[y, per_year[y][key]] for y in sorted(per_year) if key in per_year[y]]
            if pts:
                data.append({"area_code": code, "name": cities[code], "series": {"forest_tax_kjpy": pts}})
            else:
                nodata.append(code)
        env = {
            "sources": ["総務省「森林環境譲与税 譲与額（都道府県別）」令和元〜7年度（市町村分の譲与額。9月期＋3月期）"],
            "period": "令和元〜7年度（2019〜2025年度）の7年度。単位は千円",
            "updated": datetime.date.today().isoformat(),
            "notes": [
                "譲与額のみ。活用額・使途は年度ごとの別調査のため載せない。令和4年度と5年度は原資料のとおり同額。",
                "9月期＋3月期＝小計を全行で確認。原資料に団体がない年度は出さない（推定で埋めない）。",
            ],
            "series_items": ["forest_tax_kjpy"],
            "coverage": {"municipalities": len(data), "no_data": nodata},
            "data": data,
        }
        path = out_path("exp_forest_tax", p)
        path.write_text(json.dumps(env, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        lens = sorted({len(d["series"]["forest_tax_kjpy"]) for d in data})
        print(f"{path.relative_to(ROOT)} 団体{len(data)} データ無し{len(nodata)} {nodata[:5]} 点数={lens}")


if __name__ == "__main__":
    main()
