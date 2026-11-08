# -*- coding: utf-8 -*-
"""L-18：都道府県の財政の10年度系列（歳入・歳出総額、民生費・教育費・土木費・普通建設事業費）を生成する。

原資料: e-Stat「地方財政状況調査（都道府県分）」年次別ファイル（決算額・千円）。調査年＝決算年度＋1。系列の年は決算年度（西暦）。対象 2015〜2024年度。
  歳入総額・歳出総額   ＝ 表02 決算収支の状況 行01（当年度）
  民生費・土木費・教育費 ＝ 表07 歳出内訳及び財源内訳（その2・その4・その5）の各「総額」列・行「歳出合計」
  普通建設事業費       ＝ 表07（その7）「歳出合計」列・行「普通建設事業費」
  検算：表07（その7）歳出合計×歳出合計 ＝ 表02 歳出総額
人口あたり（円/人）は出さない（単年カードの住民基本台帳人口とずれるため。金額のみ）。
使い方: python scripts/build_pref_finance_series.py [--src DIR]    出力: data/exp_pref_finance.json（地域コード NN000）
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
from pref_args import ROOT  # noqa: E402

import openpyxl  # noqa: E402

IDS = json.loads((Path(__file__).resolve().parent / "pref_finance_ids.json").read_text(encoding="utf-8"))
KEYS = ["revenue_total", "expenditure_total", "welfare", "education", "civil_eng", "ordinary_construction"]


class Abort(SystemExit):
    pass


def read_table(src: Path, sid: str, tmp: Path, want: dict) -> dict:
    """want = {名前: (表番号, 行番号 or None, 行名称 or None, 列見出しの正規表現)} → {県コード2桁: {名前: 値}}。"""
    link = tmp / f"{sid}.xlsx"
    if not link.exists():
        os.symlink((src / f"{sid}.bin").resolve(), link)
    ws = openpyxl.load_workbook(link, read_only=True, data_only=True).worksheets[0]
    it = ws.iter_rows(values_only=True)
    head = [str(x).strip() if x is not None else "" for x in next(it)]
    cols = {}
    for name, (tbl, rno, rname, col_re) in want.items():
        c = [i for i, h in enumerate(head) if i >= 10 and re.fullmatch(r"\d+:" + col_re, h)]
        if len(c) != 1:
            raise Abort(f"{sid} 列「{col_re}」を1つに確定できない: {[head[i] for i in c]}")
        cols[name] = c[0]
    out: dict = {}
    for r in it:
        if r[6] is None or not re.fullmatch(r"\d+", str(r[6]).strip()):
            continue
        pref = str(r[2]).strip().zfill(6)[:2]
        for name, (tbl, rno, rname, col_re) in want.items():
            if (tbl is None or int(r[6]) == tbl) and (rno is None or int(r[8]) == rno) and (rname is None or str(r[9]).strip() == rname):
                v = r[cols[name]]
                if isinstance(v, str) and re.fullmatch(r"-?\d+", v.strip()):
                    v = int(v.strip())
                if v is None or isinstance(v, str):
                    raise Abort(f"{sid} {pref} {name} の値が欠損/非数値: {v!r}")
                if name in out.get(pref, {}):
                    raise Abort(f"{sid} {pref} {name} が重複")
                out.setdefault(pref, {})[name] = int(v)
    return out


def main():
    argv = sys.argv[1:]
    src = Path(argv[argv.index("--src") + 1]) if "--src" in argv else ROOT / "poc" / "recon-20261108-pref-council-cost"
    prefs = [f"{i:02d}" for i in range(1, 48)]
    series = {p: {k: [] for k in KEYS} for p in prefs}
    viol = []
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        for ys in sorted(IDS, key=int):
            fy = int(ys) - 1
            ids = IDS[ys]
            t02 = read_table(src, ids["t02"], tmp, {"rev": (2, 1, None, "歳入総額"), "exp": (2, 1, None, "歳出総額")})
            w2 = read_table(src, ids["t07_2"], tmp, {"welfare": (None, None, "歳出合計", "民生費・総額")})
            w4 = read_table(src, ids["t07_4"], tmp, {"civil": (None, None, "歳出合計", "土木費・総額")})
            w5 = read_table(src, ids["t07_5"], tmp, {"edu": (None, None, "歳出合計", "教育費・総額")})
            w7 = read_table(src, ids["t07_7"], tmp, {"total": (None, None, "歳出合計", "歳出合計"), "ordinary": (None, None, "普通建設事業費", "歳出合計")})
            n = 0
            for p in prefs:
                if not all(p in t for t in (t02, w2, w4, w5, w7)):
                    viol.append((fy, p, "原資料に県なし"))
                    continue
                if t02[p]["exp"] != w7[p]["total"]:
                    viol.append((fy, p, "表02歳出総額≠表07歳出合計", t02[p]["exp"], w7[p]["total"]))
                    continue
                s = series[p]
                s["revenue_total"].append([fy, t02[p]["rev"]])
                s["expenditure_total"].append([fy, t02[p]["exp"]])
                s["welfare"].append([fy, w2[p]["welfare"]])
                s["education"].append([fy, w5[p]["edu"]])
                s["civil_eng"].append([fy, w4[p]["civil"]])
                s["ordinary_construction"].append([fy, w7[p]["ordinary"]])
                n += 1
            print(f"FY{fy}: {n}県 / 検算違反累計{len(viol)}", flush=True)
    for v in viol:
        print("除外", v)

    # 人口あたり（円/人）は出さない：県庁ページの単年カードは住民基本台帳人口で割っており、ここで使える10年分の人口（千人単位の推計）で割ると
    # 同じ年でも値が約2%ずれて、カードと推移で食い違う（岐阜県2024年度 民生費 70,903円/人 と 72,209円/人）。金額（千円）だけを出す。
    data = [{"area_code": f"{p}000", "series": {k: v for k, v in series[p].items() if v}} for p in prefs if any(series[p].values())]
    env = {
        "sources": ["総務省「地方財政状況調査（都道府県分）」表02・表07 平成27〜令和6年度決算（e-Stat。調査年＝決算年度＋1）"],
        "period": "決算年度 2015〜2024（平成27〜令和6年度）の10年度。金額は千円",
        "updated": datetime.date.today().isoformat(),
        "notes": [
            "歳入・歳出総額＝表02（普通会計）。民生費・教育費・土木費＝表07の各総額、普通建設事業費＝表07の性質別。表07の歳出合計＝表02の歳出総額を全県・全年度で確認。",
            *([f"原資料の表どうしが合わない・県が無い年度は出さない：{[(v[0], v[1]) for v in viol]}"] if viol else []),
        ],
        "series_items": KEYS,
        "coverage": {"prefectures": len(data)},
        "data": data,
    }
    path = ROOT / "data" / "exp_pref_finance.json"
    path.write_text(json.dumps(env, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    lens = sorted({len(d["series"]["expenditure_total"]) for d in data})
    print(f"{path.relative_to(ROOT)} 県{len(data)} 系列点数={lens}")


if __name__ == "__main__":
    main()
