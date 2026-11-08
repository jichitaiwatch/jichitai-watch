# -*- coding: utf-8 -*-
"""鳥取・島根・高知の介護保険の広域連合の構成市町村を M2 に入れ、マスタの介護保険者名を直す（2026-10-25）。
構成は各連合の公式の設立団体。マスタのうち M2 に単独の行が無い団体が、下の構成と過不足なく一致することを検算する（止まる）。
  python scripts/apply_kaigo_unions_31_32_39.py
"""
import json, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
UNIONS = {
    "31": {"南部箕蚊屋広域連合": ["南部町", "伯耆町", "日吉津村"]},
    "32": {"浜田地区広域行政組合": ["浜田市", "江津市"],
           "邑智郡総合事務組合": ["川本町", "美郷町", "邑南町"],
           "隠岐広域連合": ["海士町", "西ノ島町", "知夫村", "隠岐の島町"],
           "雲南広域連合": ["雲南市", "奥出雲町", "飯南町"]},
    "39": {"中芸広域連合": ["北川村", "奈半利町", "安田町", "田野町", "馬路村"]},
}
for c, un in UNIONS.items():
    p = ROOT / "data" / f"m2_kaigo_premium_{c}.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    master = json.loads((ROOT / "data" / f"municipality_master_{c}.json").read_text(encoding="utf-8"))["data"]
    cities = {r["city_name"] for r in master if r["city_name"]}
    m2names = {r["市区町村名"] for r in d["data"]}
    members = {m for v in un.values() for m in v}
    if set(un) - m2names or (cities - m2names) != members or members - cities:
        sys.exit(f"止めた：{c} の構成が M2 とマスタに合わない")
    for r in d["data"]:
        if r["市区町村名"] in un:
            r["構成市区町村"] = un[r["市区町村名"]]
    p.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    subprocess.run([sys.executable, str(ROOT / "scripts" / "gen_municipality_master.py"), "--pref", c, "--kaigo-only"], check=True)
print("ok")
