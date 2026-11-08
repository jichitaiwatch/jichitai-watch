# -*- coding: utf-8 -*-
"""森林環境譲与税の土台（譲与額・使途公表URL）に鳥取31・島根32・高知39を足す（2026-10-25）。
入力: data/cache/soumu_001001827_forest_jouyo_r6.pdf（総務省・令和6年度の譲与額）
      data/cache/rinya_kankyouzei_jouyozei-12.xlsx（林野庁・使途公表URL一覧。令和8年3月25日時点）
      data/municipality_master_{31,32,39}.json
出力: data/forest_tax_r6_trial.json に行を足す（既にある県の行は触らない）／poc/recon-20261025-tottori-shimane-kochi/pref-base.json（県分の譲与額と県の公表URL）
検算: 県ごとの市町村計が PDF の県計と一致しないと止まる。団体名はマスタと過不足なく一致しないと止まる。
  python scripts/gen_forest_tax_base_31_32_39.py
"""
import json, re, subprocess, sys
from pathlib import Path
import openpyxl
ROOT = Path(__file__).resolve().parents[1]
PREFS = {"31": "鳥取県", "32": "島根県", "39": "高知県"}
txt = subprocess.run(["pdftotext", "-layout", str(ROOT / "data/cache/soumu_001001827_forest_jouyo_r6.pdf"), "-"], capture_output=True, text=True, check=True).stdout
num = lambda s: int(s.replace(",", ""))
pref_rows = {}
for m in re.finditer(r"^\s*(鳥取県|島根県|高知県)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s*$", txt, re.M):
    pref_rows[m.group(1)] = dict(pref_sen=num(m.group(4)), city_total_sen=num(m.group(7)))
city_rows = {}
for m in re.finditer(r"(鳥取県|島根県|高知県)\s+(\S+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)(?=\s|$)", txt):
    if re.fullmatch(r"[\d,]+", m.group(2)): continue
    city_rows[(m.group(1), m.group(2))] = (num(m.group(3)), num(m.group(4)), num(m.group(5)))
wb = openpyxl.load_workbook(ROOT / "data/cache/rinya_kankyouzei_jouyozei-12.xlsx", read_only=True)
urls = {}
for r in wb["国HP掲載（市町村）"].iter_rows(min_row=5, values_only=True):
    if r[0] in PREFS.values() and r[1]: urls[(r[0], r[1])] = r[2]
purls = {r[0]: r[1] for r in wb["国HP掲載（都道府県）"].iter_rows(min_row=5, values_only=True) if r[0] in PREFS.values()}
p = ROOT / "data/forest_tax_r6_trial.json"
d = json.loads(p.read_text(encoding="utf-8"))
have = {r["area_code"] for r in d["data"]}
out_pref = {}
for c, pn in PREFS.items():
    master = [r for r in json.loads((ROOT / f"data/municipality_master_{c}.json").read_text(encoding="utf-8"))["data"] if r["city_name"]]
    names = {r["city_name"] for r in master}
    got = {n for (pf, n) in city_rows if pf == pn}
    if names != got: sys.exit(f"止めた：{pn} の団体名が PDF とマスタで合わない {sorted(names ^ got)}")
    tot = sum(city_rows[(pn, r["city_name"])][2] for r in master)
    if tot != pref_rows[pn]["city_total_sen"]: sys.exit(f"止めた：{pn} 市町村計 {tot} ≠ PDF {pref_rows[pn]['city_total_sen']}")
    for r in master:
        if r["area_code"] in have: continue
        a, b, t = city_rows[(pn, r["city_name"])]
        if a + b != t: sys.exit(f"止めた：{r['city_name']} 9月分+3月分≠計")
        d["data"].append(dict(area_code=r["area_code"], pref_name=pn, city_name=r["city_name"], jouyo_sep_sen=a, jouyo_mar_sen=b, jouyo_total_sen=t, shito_url=urls.get((pn, r["city_name"])), shito_note=None))
    out_pref[c] = dict(pref_name=pn, jouyo_yen=pref_rows[pn]["pref_sen"] * 1000, shito_url=purls.get(pn))
    print(pn, len(master), "団体 市町村計", tot, "千円（PDFの県計と一致）県分", pref_rows[pn]["pref_sen"], "千円")
d["notes"].append("2026-10-25 鳥取(31)・島根(32)・高知(39)の73団体を追加（総務省PDFの市区町村別の行。県ごとの市町村計と一致を確認＝鳥取684,256・島根1,009,253・高知2,039,536 千円。使途公表URLは林野庁Excelの令和8年3月25日時点）。")
p.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
o = ROOT / "poc/recon-20261025-shinrin-tottori-shimane-kochi"; o.mkdir(parents=True, exist_ok=True)
(o / "pref-base.json").write_text(json.dumps(out_pref, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("ok", len(d["data"]))
