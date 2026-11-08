# -*- coding: utf-8 -*-
"""L-18：議会費（総額と内訳）の10年度系列を市区町村別に生成する。

原資料: e-Stat「地方財政状況調査（市町村分）」年次別ファイルの表07・15・16・89（決算額・千円）。
  e-Stat の調査年は決算年度＋1（調査年2025＝令和6年度決算）。系列の年は決算年度（西暦）で出す。
  対象は平成27〜令和6年度（2015〜2024）の10年度。
内訳の定義（運営者の狙い＝「議会にかかる費用にどんなものがあり幾らくらいか、議員報酬の総額は」を概要で）:
  総額   ＝ 表07 歳出内訳及び財源内訳（その1）の議会費列・歳出合計（行25）
  議員報酬等 ＝ 表15 人件費の内訳 行1 の議員報酬等列
  職員給 ＝ 表16 職員給の状況 行1（職員給）の議会関係列（表07 議会費×うち職員給 と一致を確認）
  物件費 ＝ 表07 議会費×物件費（表89 物件費の内訳 行2「内訳・議会費」の計 と一致を確認）
  その他 ＝ 総額 − 議員報酬等 − 職員給 − 物件費（共済費・旅費以外の補助費等など。0以上を確認）
入力は --src に置いた <statInfId>.bin（xlsx）。ID は IDS。団体コードは6桁（先頭0は補う）。
使い方: python scripts/build_council_cost_series.py [--prefs 21,23,...] [--src DIR]  （既定は12県）
出力: data/exp_council_cost[_県コード].json
"""
from __future__ import annotations

import datetime
import json
import os
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pref_args import ROOT, load_master_cities, out_path  # noqa: E402

import openpyxl  # noqa: E402

ALL_PREFS = ["21", "22", "23", "24", "25", "30", "31", "32", "33", "34", "35", "39"]

# 調査年 → {表: [statInfId…]}（t07 は _1・_2 の2ファイル）
IDS = {
    2016: {"t07": ["000031560304", "000031560305"], "t15": "000031561377", "t16": "000031561378", "t89": "000031561380"},
    2017: {"t07": ["000031641211", "000031641212"], "t15": "000031641232", "t16": "000031641233", "t89": "000031641167"},
    2018: {"t07": ["000031771154", "000031771155"], "t15": "000031771175", "t16": "000031771176", "t89": "000031771178"},
    2019: {"t07": ["000031885615", "000031885616"], "t15": "000031885637", "t16": "000031885638", "t89": "000031885640"},
    2020: {"t07": ["000032091982", "000032091983"], "t15": "000032092003", "t16": "000032092004", "t89": "000032092006"},
    2021: {"t07": ["000032188703", "000032188704"], "t15": "000032188723", "t16": "000032188724", "t89": "000032188726"},
    2022: {"t07": ["000040044926", "000040044927"], "t15": "000040044946", "t16": "000040044947", "t89": "000040044949"},
    2023: {"t07": ["000040171707", "000040171708"], "t15": "000040171727", "t16": "000040171728", "t89": "000040171730"},
    2024: {"t07": ["000040231596", "000040231597"], "t15": "000040231616", "t16": "000040231617", "t89": "000040231619"},
    2025: {"t07": ["000040375643", "000040375644"], "t15": "000040375663", "t16": "000040375664", "t89": "000040375666"},
}
KEYS = ["council_total", "council_member_pay", "council_staff_pay", "council_supplies", "council_other"]


class Abort(SystemExit):
    pass


def read_table(src: Path, sid: str, tmp: Path, want: dict, codes: set):
    """want = {名前: (表番号, 行番号, 列見出しの末尾（'議会費' など）)} → {団体コード: {名前: 値}}。"""
    link = tmp / f"{sid}.xlsx"
    if not link.exists():
        os.symlink((src / f"{sid}.bin").resolve(), link)
    ws = openpyxl.load_workbook(link, read_only=True, data_only=True).worksheets[0]
    it = ws.iter_rows(values_only=True)
    head = [str(x).strip() if x is not None else "" for x in next(it)]
    cols = {}
    for name, (tbl, row, col_suffix, row_name) in want.items():
        c = [i for i, h in enumerate(head) if i >= 10 and re.fullmatch(r"\d+:" + col_suffix, h)]
        if len(c) != 1:
            raise Abort(f"{sid} 列「{col_suffix}」を1つに確定できない: {[head[i] for i in c]}")
        cols[name] = c[0]
    out = {}
    for r in it:
        code = str(r[2]).strip().zfill(6)
        if code not in codes:
            continue
        for name, (tbl, row, col_suffix, row_name) in want.items():
            if int(r[6]) == tbl and int(r[8]) == row:
                if str(r[9]).strip() != row_name:
                    raise Abort(f"{sid} {code} 行{row}の名称が想定外: {r[9]!r}（想定 {row_name!r}）")
                v = r[cols[name]]
                if isinstance(v, str) and re.fullmatch(r"-?\d+", v.strip()):
                    v = int(v.strip())  # 令和6年度の表は数値が文字列で入っている
                if v is None or isinstance(v, str):
                    raise Abort(f"{sid} {code} {name} の値が欠損/非数値: {v!r}")
                out.setdefault(code, {})[name] = int(v)
    return out


def main():
    argv = sys.argv[1:]
    prefs = argv[argv.index("--prefs") + 1].split(",") if "--prefs" in argv else ALL_PREFS
    src = Path(argv[argv.index("--src") + 1]) if "--src" in argv else ROOT / "poc" / "recon-20261108-council-cost"
    cities = {}
    by_pref = {}
    for p in prefs:
        by_pref[p] = load_master_cities(p)
        cities.update(by_pref[p])
    codes = set(cities)

    series = {c: {k: [] for k in KEYS} for c in codes}
    viol = []
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        for ys in sorted(IDS):
            fy = ys - 1
            ids = IDS[ys]
            t07a = read_table(src, ids["t07"][0], tmp, {
                "jinkenhi": (7, 1, "議会費", "人件費"), "shokuinkyu07": (7, 2, "議会費", "うち職員給"),
                "bukkenhi": (7, 3, "議会費", "物件費")}, codes)
            t07b = read_table(src, ids["t07"][1], tmp, {"total": (7, 25, "議会費", "歳出合計")}, codes)
            t15 = read_table(src, ids["t15"], tmp, {"member": (15, 1, "議員報酬(?:等|手当)", "決算額")}, codes)  # 平成27年度（調査年2016）の列名は「議員報酬手当」
            t16 = read_table(src, ids["t16"], tmp, {"staff": (16, 1, "議会関係", "職員給")}, codes)
            t89 = read_table(src, ids["t89"], tmp, {"bukken89": (89, 2, "計", "内訳・議会費")}, codes)
            n = 0
            for code in codes:
                if not all(code in t for t in (t07a, t07b, t15, t16, t89)):
                    continue  # その年の原資料に団体が無い（合併・設置など）。埋めない
                a, b, m, s, k = t07a[code], t07b[code], t15[code], t16[code], t89[code]
                total, member, staff, supplies = b["total"], m["member"], s["staff"], a["bukkenhi"]
                other = total - member - staff - supplies
                bad = []
                if staff != a["shokuinkyu07"]:
                    bad.append("表16議会関係≠表07うち職員給")
                if supplies != k["bukken89"]:
                    bad.append("表07物件費≠表89議会費計")
                if a["jinkenhi"] < member + staff:
                    bad.append("人件費<議員報酬等+職員給")
                if other < 0:
                    bad.append("その他<0")
                sr = series[code]
                sr["council_total"].append([fy, total])
                if bad:
                    # 原資料の表どうしが整合しない団体・年度は、内訳を出さず総額だけにする（推定で補正しない・D-25）
                    viol.append((fy, code, cities[code], bad, total, member, staff, supplies))
                    continue
                sr["council_member_pay"].append([fy, member])
                sr["council_staff_pay"].append([fy, staff])
                sr["council_supplies"].append([fy, supplies])
                sr["council_other"].append([fy, other])
                n += 1
            print(f"FY{fy}: {n}団体 / 検算違反累計{len(viol)}", flush=True)

    for v in viol:
        print("内訳なし（総額のみ）", v)
    skipped = {}
    for fy, code, name, bad, *_ in viol:
        skipped.setdefault(code, []).append(fy)

    for p in prefs:
        data, no_data = [], []
        for code in sorted(by_pref[p]):
            s = {k: v for k, v in series[code].items() if v}
            if not s:
                no_data.append(code)
                continue
            data.append({"area_code": code, "name": cities[code], "series": s})
        env = {
            "sources": ["総務省「地方財政状況調査（市町村分）」表07・表15・表16・表89 平成27〜令和6年度決算（e-Stat。調査年＝決算年度＋1）"],
            "period": "決算年度 2015〜2024（平成27〜令和6年度）の10年度。単位は千円",
            "updated": datetime.date.today().isoformat(),
            "notes": [
                "総額＝議会費（表07 歳出合計）。議員報酬等＝表15、職員給＝表16 議会関係、物件費＝表07（表89と一致）、その他＝総額−上の3つ。",
                "検算：表16議会関係＝表07うち職員給、表07物件費＝表89議会費計、人件費≧議員報酬等＋職員給、その他≧0を全団体・全年度で確認（上記の例外を除き一致）。平成27年度は表15の列名が「議員報酬手当」（以降は「議員報酬等」）。",
                *([f"原資料の表どうしが整合しない団体・年度は内訳（議員報酬等・職員給・物件費・その他）を出さず総額のみ：" + "、".join(f"{cities[c]}{'・'.join(str(y) for y in sorted(ys))}年度" for c, ys in sorted(skipped.items()) if c in by_pref[p]) + "（表07の議会費の人件費が、表15の議員報酬等と表16の議会関係職員給の合計を下回る、など）。"] if any(c in by_pref[p] for c in skipped) else []),
                "団体が原資料にない年度は出さない（推定で埋めない）。市町村合併などで団体コードが変わった場合は系列が連続しない。",
            ],
            "series_items": KEYS,
            "coverage": {"municipalities": len(data), "no_data": no_data},
            "data": data,
        }
        path = out_path("exp_council_cost", p)
        path.write_text(json.dumps(env, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        lens = sorted({len(d["series"]["council_total"]) for d in data})
        print(f"{path.relative_to(ROOT)} 団体{len(data)} データ無し{len(no_data)} 系列点数={lens}")


if __name__ == "__main__":
    main()
