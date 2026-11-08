# -*- coding: utf-8 -*-
"""L-18：都道府県の議会費（総額と内訳）の10年度系列を生成する（市町村版 build_council_cost_series.py と同じ定義）。

原資料: e-Stat「地方財政状況調査（都道府県分）」年次別ファイルの表07（その1）・表16・表91（決算額・千円）。
  e-Stat の調査年は決算年度＋1（調査年2025＝令和6年度決算）。系列の年は決算年度（西暦）で出す。対象は平成27〜令和6年度（2015〜2024）。
内訳の定義（市町村と同じ）:
  総額       ＝ 表07（その1）議会費列・行「歳出合計」
  議員報酬等 ＝ 表16 人件費の状況 行「決算額」の議員報酬等列（平成27年度は「議員報酬手当」）
  職員給     ＝ 表91 職員給の状況 行「職員給」の議会関係列（表07 議会費×うち職員給 と一致を確認）
  物件費     ＝ 表07 議会費×物件費
  その他     ＝ 総額 − 議員報酬等 − 職員給 − 物件費（補助費等・共済費など。0以上を確認）
入力は --src に置いた <statInfId>.bin（xlsx）。ID は IDS。団体コードは6桁（先頭2桁＝県コード）。
使い方: python scripts/build_pref_council_cost_series.py [--src DIR]    出力: data/exp_pref_council_cost.json（地域コード NN000）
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

IDS = {
    2016: {"t07": "000031560228", "t16": "000031560237", "t91": "000031560242"},
    2017: {"t07": "000031644740", "t16": "000031644749", "t91": "000031644834"},
    2018: {"t07": "000031769432", "t16": "000031769441", "t91": "000031769446"},
    2019: {"t07": "000031885760", "t16": "000031885770", "t91": "000031885775"},
    2020: {"t07": "000032091870", "t16": "000032091880", "t91": "000032091885"},
    2021: {"t07": "000032188832", "t16": "000032188842", "t91": "000032188847"},
    2022: {"t07": "000040045066", "t16": "000040045076", "t91": "000040045081"},
    2023: {"t07": "000040171280", "t16": "000040171290", "t91": "000040171295"},
    2024: {"t07": "000040231724", "t16": "000040231734", "t91": "000040231739"},
    2025: {"t07": "000040374264", "t16": "000040374294", "t91": "000040374299"},
}
KEYS = ["council_total", "council_member_pay", "council_staff_pay", "council_supplies", "council_other"]


class Abort(SystemExit):
    pass


def read_table(src: Path, sid: str, tmp: Path, want: dict) -> dict:
    """want = {名前: (表番号, 行名称, 列見出しの末尾の正規表現)} → {県コード2桁: {名前: 値}}（団体コードの先頭2桁）。"""
    link = tmp / f"{sid}.xlsx"
    if not link.exists():
        os.symlink((src / f"{sid}.bin").resolve(), link)
    ws = openpyxl.load_workbook(link, read_only=True, data_only=True).worksheets[0]
    it = ws.iter_rows(values_only=True)
    head = [str(x).strip() if x is not None else "" for x in next(it)]
    cols = {}
    for name, (tbl, row_name, col_re, *_r) in want.items():
        c = [i for i, h in enumerate(head) if i >= 10 and re.fullmatch(r"\d+:" + col_re, h)]
        if len(c) != 1:
            raise Abort(f"{sid} 列「{col_re}」を1つに確定できない: {[head[i] for i in c]}")
        cols[name] = c[0]
    out: dict = {}
    for r in it:
        if r[6] is None or not re.fullmatch(r"\d+", str(r[6]).strip()):
            continue  # 見出し行の重複など
        code = str(r[2]).strip().zfill(6)
        pref = code[:2]
        for name, (tbl, row_name, col_re, *rn) in want.items():
            if int(r[6]) == tbl and str(r[9]).strip() == row_name and (not rn or int(r[8]) == rn[0]):
                v = r[cols[name]]
                if isinstance(v, str) and re.fullmatch(r"-?\d+", v.strip()):
                    v = int(v.strip())
                if v is None or isinstance(v, str):
                    raise Abort(f"{sid} {code} {name} の値が欠損/非数値: {v!r}")
                if name in out.get(pref, {}):
                    raise Abort(f"{sid} {code} {name} が重複")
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
        for ys in sorted(IDS):
            fy = ys - 1
            ids = IDS[ys]
            t07 = read_table(src, ids["t07"], tmp, {
                "jinkenhi": (7, "人件費", "議会費"), "shokuinkyu07": (7, "うち職員給", "議会費"),
                "bukkenhi": (7, "物件費", "議会費"), "total": (7, "歳出合計", "議会費")})
            t16 = read_table(src, ids["t16"], tmp, {"member": (16, "決算額", "議員報酬(?:等|手当)", 1)})
            t91 = read_table(src, ids["t91"], tmp, {"staff": (91, "職員給", "議会関係", 1)})
            n = 0
            for p in prefs:
                if not all(p in t for t in (t07, t16, t91)):
                    viol.append((fy, p, ["原資料に団体なし"]))
                    continue
                a, m, s = t07[p], t16[p], t91[p]
                total, member, staff, supplies = a["total"], m["member"], s["staff"], a["bukkenhi"]
                other = total - member - staff - supplies
                bad = []
                if staff != a["shokuinkyu07"]:
                    bad.append("表91議会関係≠表07うち職員給")
                if a["jinkenhi"] < member + staff:
                    bad.append("人件費<議員報酬等+職員給")
                if other < 0:
                    bad.append("その他<0")
                series[p]["council_total"].append([fy, total])
                if bad:
                    viol.append((fy, p, bad, total, member, staff, supplies))
                    continue
                series[p]["council_member_pay"].append([fy, member])
                series[p]["council_staff_pay"].append([fy, staff])
                series[p]["council_supplies"].append([fy, supplies])
                series[p]["council_other"].append([fy, other])
                n += 1
            print(f"FY{fy}: {n}県 / 検算違反累計{len(viol)}", flush=True)
    for v in viol:
        print("内訳なし（総額のみ／なし）", v)

    data = [{"area_code": f"{p}000", "series": {k: v for k, v in series[p].items() if v}} for p in prefs if series[p]["council_total"]]
    skipped: dict = {}
    for v in viol:
        skipped.setdefault(v[1], []).append(v[0])
    env = {
        "sources": ["総務省「地方財政状況調査（都道府県分）」表07（その1）・表16・表91 平成27〜令和6年度決算（e-Stat。調査年＝決算年度＋1）"],
        "period": "決算年度 2015〜2024（平成27〜令和6年度）の10年度。単位は千円",
        "updated": datetime.date.today().isoformat(),
        "notes": [
            "総額＝議会費（表07 歳出合計）。議員報酬等＝表16、職員給＝表91 議会関係、物件費＝表07、その他＝総額−上の3つ（補助費等・共済費など）。",
            "検算：表91議会関係＝表07うち職員給、人件費≧議員報酬等＋職員給、その他≧0を全県・全年度で確認（下記の例外を除き一致）。平成27年度は表16の列名が「議員報酬手当」。",
            *([f"原資料の表どうしが整合しない県・年度は内訳を出さず総額のみ：" + "、".join(f"県コード{c}・{'・'.join(str(y) for y in sorted(ys))}年度" for c, ys in sorted(skipped.items()))] if skipped else []),
        ],
        "series_items": KEYS,
        "coverage": {"prefectures": len(data)},
        "data": data,
    }
    path = ROOT / "data" / "exp_pref_council_cost.json"
    path.write_text(json.dumps(env, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    lens = sorted({len(d["series"]["council_total"]) for d in data})
    print(f"{path.relative_to(ROOT)} 県{len(data)} 系列点数={lens}")


if __name__ == "__main__":
    main()
