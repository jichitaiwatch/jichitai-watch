# -*- coding: utf-8 -*-
"""L-18：住民基本台帳ベースの10年系列（人口・世帯数・高齢化率・出生/死亡/転入/転出）を市区町村別に生成する。

原資料（総務省「住民基本台帳に基づく人口、人口動態及び世帯数」【総計】市区町村別。e-Stat ファイル）:
  - 人口、人口動態及び世帯数 … 各年1月1日現在の人口・世帯数 ＋ 前年1〜12月の動態（出生・死亡・転入・転出）
  - 年齢階級別人口 … 各年1月1日現在
  平成29年(2017)〜令和8年(2026)の10時点。令和8年は総務省サイト掲載ファイル（poc/recon-20261012-juki-r8）。
入力ファイルは --src で指定したディレクトリ（既定: poc/recon-20261105-juki-10y）に置く。名前は <statInfId>.bin（拡張子は中身で判別）。
列は決め打ちせずヘッダ文字列から解決し、解決できなければ中断する。欠損は埋めない（D-25）。
団体の対象と名前はマスタの市区町村行（scripts/pref_args.py）。年ごとに無い団体はその年を出さない。

使い方: python scripts/build_juki_series.py [--pref 21] [--src DIR]   # --pref 省略は岐阜
出力: data/exp_juki[_県コード].json（scripts/build_exp_series_api.py と同じ封筒）
"""
from __future__ import annotations

import datetime
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pref_args import ROOT, load_master_cities, load_master_pref_name, out_path, parse_pref  # noqa: E402

import openpyxl  # noqa: E402
import xlrd  # noqa: E402

# 1月1日時点の年 → (人口・動態ファイル, 年齢階級別ファイル)。ファイル名は <id>.bin、R8 だけ総務省サイト掲載の既存ファイル
FILES = {
    2017: ("000031598538", "000031598539"),
    2018: ("000031736913", "000031736914"),
    2019: ("000031843908", "000031843909"),
    2020: ("000031971203", "000031971230"),
    2021: ("000040306659", "000040306661"),
    2022: ("000032224636", "000032224637"),
    2023: ("000040306647", "000040306648"),
    2024: ("000040306672", "000040306674"),
    2025: ("000040306653", "000040306654"),
    2026: ("R8_POP", "R8_AGE"),
}
R8_PATHS = {
    "R8_POP": ROOT / "poc/recon-20261012-juki-r8/soumu_000892952_juki_shichoson_pop_hh_r8.xlsx",
    "R8_AGE": ROOT / "poc/recon-20261012-juki-r8/soumu_000892953_juki_shichoson_age_r8.xlsx",
}


class Abort(SystemExit):
    pass


def open_rows(path: Path, tmp: Path):
    """先頭シートの全行を二次元リストで返す（xls/xlsx を中身で判別）。"""
    head = path.read_bytes()[:4]
    if head[:2] == b"PK":
        p = tmp / (path.stem + ".xlsx")
        shutil.copy(path, p)
        ws = openpyxl.load_workbook(p, data_only=True, read_only=True).worksheets[0]
        return [list(r) for r in ws.iter_rows(values_only=True)], ws.title
    sh = xlrd.open_workbook(str(path)).sheet_by_index(0)
    return [[sh.cell_value(r, c) if c < sh.ncols else None for c in range(sh.ncols)] for r in range(sh.nrows)], sh.name


def norm(x) -> str:
    return re.sub(r"[\s　*＊]", "", str(x)) if x is not None else ""


def header_end(rows):
    """データ開始行（団体コードが6桁数字の行、または2列目が「合計」の行）。"""
    for i, r in enumerate(rows[:15]):
        if re.fullmatch(r"\d{6}", norm(r[0])) or norm(r[1] if len(r) > 1 else "") == "合計":
            return i
    raise Abort("データ開始行が見つからない")


def header_grid(rows, end):
    """見出し行（0..end-1）を列ごとに結合セル扱い（右へ引き継ぎ）で並べる。"""
    ncol = max(len(r) for r in rows[:end])
    grid = []
    for r in rows[:end]:
        cur, line = "", []
        for c in range(ncol):
            v = norm(r[c]) if c < len(r) else ""
            if v:
                cur = v
            line.append(cur)
        grid.append(line)
    return grid


def to_num(v, where):
    if v is None or v == "":
        raise Abort(f"欠損/空セル: {where}")
    if isinstance(v, str):
        s = v.replace(",", "").strip()
        if s in ("-", "－", "…", "x", "X"):
            raise Abort(f"非数値セル({v}): {where}")
        v = float(s)
    return v


def resolve_pop_cols(rows):
    end = header_end(rows)
    grid = header_grid(rows, end)
    li = end - 1
    while norm(rows[li][3]) in ("人", "世帯", "％", "%", ""):  # 令和3年以降は見出しの下に単位行（人・世帯）がある
        li -= 1
    last_row = [norm(x) for x in rows[li]]
    cols = {}
    for c in range(len(grid[0])):
        labels = {g[c] for g in grid}
        last = last_row[c] if c < len(last_row) else ""
        if last == "計" and "人口" in labels:
            cols.setdefault("pop", c)
        if "世帯数" in labels and (last in ("世帯数", "") or last == "世帯数"):
            cols.setdefault("hh", c)
        for key, lab in (("in", "転入者数（計）"), ("birth", "出生者数"), ("out", "転出者数（計）"), ("death", "死亡者数")):
            if last == lab:
                cols.setdefault(key, c)
        if any(l.startswith("自然増減") for l in labels):
            cols.setdefault("nat", c)
    need = {"pop", "hh", "in", "birth", "out", "death"}
    if not need <= set(cols):
        raise Abort(f"人口・動態の列を解決できない: {sorted(need - set(cols))} 解決済み={cols}")
    return end, cols, grid


def flow_year_label(grid):
    """見出しにある和暦年（人口の年と動態の年の2種）。"""
    return sorted({l for g in grid for l in g if re.fullmatch(r"(平成|令和)(\d+|元)年", l)})


def wareki_to_year(s):
    m = re.fullmatch(r"(平成|令和)(\d+|元)年", s)
    n = 1 if m.group(2) == "元" else int(m.group(2))
    return (1988 if m.group(1) == "平成" else 2018) + n


def read_pop(path, pref_name, codes, tmp):
    rows, title = open_rows(path, tmp)
    hi, c, grid = resolve_pop_cols(rows)
    yrs = flow_year_label(grid)
    out = {}
    for r in rows[hi:]:
        code = norm(r[0])
        if code not in codes:
            continue
        w = f"{path.name} {code}"
        pop = int(to_num(r[c["pop"]], w + " 人口"))
        hh = int(to_num(r[c["hh"]], w + " 世帯数"))
        rec = {
            "pop": pop, "hh": hh,
            "in": int(to_num(r[c["in"]], w + " 転入")), "out": int(to_num(r[c["out"]], w + " 転出")),
            "birth": int(to_num(r[c["birth"]], w + " 出生")), "death": int(to_num(r[c["death"]], w + " 死亡")),
        }
        if "nat" in c:  # 原資料の自然増減数＝出生−死亡 を突合
            nat = int(to_num(r[c["nat"]], w + " 自然増減"))
            if nat != rec["birth"] - rec["death"]:
                raise Abort(f"自然増減が出生-死亡と不一致: {w} {nat} vs {rec['birth'] - rec['death']}")
        out[code] = rec
    return out, yrs, c


def resolve_age_cols(rows):
    end = header_end(rows)
    # 見出し行のうち年齢階級（総数・0～4歳…）が並ぶ行と、「性別」の列を探す
    ai = next((i for i in range(end) if "総数" in [norm(x) for x in rows[i]]), None)
    if ai is None:
        raise Abort("年齢階級の見出し行（総数）が見つからない")
    hdr = [norm(x) for x in rows[ai]]
    c_total = hdr.index("総数")
    c_sex = next((c for i in range(end) for c, x in enumerate(rows[i]) if norm(x) == "性別"), None)
    if c_sex is None:
        raise Abort("性別列が見つからない")
    over = []
    for c, lab in enumerate(hdr):
        m = re.match(r"(\d+)", lab)
        if m and int(m.group(1)) >= 65:
            over.append((c, lab))
    if len(over) != 8:
        raise Abort(f"65歳以上の列が8列ではない: {over}")
    return end, c_sex, c_total, over


def read_age(path, codes, tmp):
    rows, _ = open_rows(path, tmp)
    hi, c_sex, c_total, over = resolve_age_cols(rows)
    out = {}
    for r in rows[hi:]:
        code = norm(r[0])
        if code not in codes or norm(r[c_sex]) != "計":
            continue
        w = f"{path.name} {code}"
        tot = int(to_num(r[c_total], w + " 総数"))
        o65 = sum(int(to_num(r[c], f"{w} {lab}")) for c, lab in over)
        out[code] = (tot, o65)
    return out, [lab for _, lab in over]


def main():
    argv = sys.argv[1:]
    pref = parse_pref(argv)
    src = Path(argv[argv.index("--src") + 1]) if "--src" in argv else ROOT / "poc" / "recon-20261105-juki-10y"
    cities = load_master_cities(pref)
    pref_name = load_master_pref_name(pref)
    codes = set(cities)

    def locate(fid):
        return R8_PATHS[fid] if fid in R8_PATHS else src / f"{fid}.bin"

    series = {k: {c: [] for c in codes} for k in (
        "population", "households", "aging_rate_pct", "births", "deaths", "natural_change",
        "in_migration", "out_migration", "social_change")}
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        for y in sorted(FILES):
            pop_id, age_id = FILES[y]
            pop, yrs, cols = read_pop(locate(pop_id), pref_name, codes, tmp)
            age, over_labels = read_age(locate(age_id), codes, tmp)
            # 流量の対象年＝1月1日の年−1（見出しの和暦と突合）
            fy = sorted({wareki_to_year(s) for s in yrs})
            if (y - 1) not in fy:
                raise Abort(f"{y}年ファイルの動態対象年が {y-1} でない: {yrs}")
            for code in codes:
                p = pop.get(code)
                if p:
                    series["population"][code].append([y, p["pop"]])
                    series["households"][code].append([y, p["hh"]])
                    fyr = y - 1
                    series["births"][code].append([fyr, p["birth"]])
                    series["deaths"][code].append([fyr, p["death"]])
                    series["natural_change"][code].append([fyr, p["birth"] - p["death"]])
                    series["in_migration"][code].append([fyr, p["in"]])
                    series["out_migration"][code].append([fyr, p["out"]])
                    series["social_change"][code].append([fyr, p["in"] - p["out"]])
                a = age.get(code)
                if a:
                    if p and a[0] != p["pop"]:
                        raise Abort(f"{y} {code} 年齢別総数{a[0]}が人口{p['pop']}と不一致")
                    series["aging_rate_pct"][code].append([y, round(a[1] * 100 / a[0], 2)])
            print(f"{y}: 人口・動態 {len(pop)} / 年齢 {len(age)} 団体  列={cols}", flush=True)

    data = []
    no_data = []
    for code in sorted(codes):
        s = {k: v[code] for k, v in series.items() if v[code]}
        if not s:
            no_data.append(code)
            continue
        data.append({"area_code": code, "name": cities[code], "series": s})
    env = {
        "sources": [
            "総務省「住民基本台帳に基づく人口、人口動態及び世帯数」【総計】市区町村別（人口・動態／年齢階級別）平成29年〜令和8年1月1日現在（e-Stat・総務省サイト）",
        ],
        "period": "人口・世帯数・高齢化率は2017〜2026年の各1月1日現在。出生・死亡・転入・転出は2016〜2025年（各1〜12月）",
        "updated": datetime.date.today().isoformat(),
        "notes": [
            "高齢化率(％)＝65歳以上人口÷総数×100（5歳階級8列の合算、小数第2位）。",
            "自然増減＝出生−死亡、社会増減＝転入−転出（転入・転出は国内・国外の計）。原資料の自然増減数と出生−死亡の一致を全件確認。",
            "住民基本台帳（外国人住民を含む【総計】）に基づく。国勢調査の人口とは一致しない。",
            "その年の原資料に団体が無い場合はその年を出さない（推定で埋めない）。",
        ],
        "series_items": list(series),
        "coverage": {"municipalities": len(data), "no_data": no_data},
        "data": data,
    }
    p = out_path("exp_juki", pref)
    p.write_text(json.dumps(env, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{p.relative_to(ROOT)} 団体{len(data)} データ無し{len(no_data)}")


if __name__ == "__main__":
    main()
