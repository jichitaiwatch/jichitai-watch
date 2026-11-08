# -*- coding: utf-8 -*-
"""鳥取31・島根32・高知39 の正副議長の就任日を data/gikai_council_NN.json と data/pref_assembly.json に書く。

規約（apply_gichou_shunin.py と同じ）: Grok と Composer が同じ日付を出し、かつ確定した氏名と同じ人物のときだけ採用。
片方だけ・食い違いは null（確認できず）。日付の出典は Grok 側の就任日_出典URL（無ければ出典URL）。
島根県の副議長氏名が pref_assembly.json で空だったため、両者一致の氏名（吉田雅紀）を補う。
使い方: python3 scripts/apply_shunin_31_32_39.py
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PARSED = ROOT / "poc" / "recon-20261025-tottori-shimane-kochi" / "parsed"
TODAY = date.today().isoformat()


def load_people(pref: str, ai: str) -> dict:
    """前回分に、補い調査（recon_followup2.py が書く -f2.json）で氏名が出た行を重ねる（同じ AI・団体・役職は補いが置き換える）。"""
    base = json.load(open(PARSED / f"people-{pref}-{ai}.json", encoding="utf-8"))
    f2p = PARSED / f"people-{pref}-{ai}-f2.json"
    if f2p.exists():
        f2 = json.load(open(f2p, encoding="utf-8"))
        keys = {(r["code"], r["role"]) for r in f2}
        base = [r for r in base if (r["code"], r["role"]) not in keys] + f2
    return {(r["code"], r["role"]): r for r in base if r["role"] in ("議長", "副議長")}


def n(s: str) -> str:
    return (s or "").replace(" ", "").replace("　", "")


def agreed(g: dict, c: dict, key: tuple, adopted: str):
    a, b = g.get(key), c.get(key)
    if not a or not b or not adopted:
        return None
    if n(a["name"]) != n(adopted) or n(b["name"]) != n(adopted):
        return None
    if a["start_date"] and a["start_date"] == b["start_date"]:
        return a["start_date"], (a["start_url"] or a["src_url"])
    return None


def set_dates(ch: dict, code: str, g: dict, c: dict) -> tuple[int, int]:
    got = {}
    for role, nm in (("議長", "議長氏名"), ("副議長", "副議長氏名")):
        k = agreed(g, c, (code, role), ch.get(nm) or "")
        got[role] = k
        ch[f"{role}就任日"] = k[0] if k else None
        ch[f"{role}就任日_出典"] = k[1] if k else None
    ch["就任日_基準日"] = TODAY
    return int(bool(got["議長"])), int(bool(got["副議長"]))


def main() -> None:
    pa_path = ROOT / "data" / "pref_assembly.json"
    pa = json.load(open(pa_path, encoding="utf-8"))
    for pref in ("31", "32", "39"):
        g, c = load_people(pref, "grok"), load_people(pref, "composer")
        p = ROOT / "data" / f"gikai_council_{pref}.json"
        ds = json.load(open(p, encoding="utf-8"))
        tot = [0, 0]
        for r in ds["data"]:
            a, b = set_dates(r["正副議長"], r["area_code"], g, c)
            tot[0] += a
            tot[1] += b
        ds["updated"] = TODAY
        srcs = ds.setdefault("sources", [])
        note = "正副議長の就任日（外部AI2系統の一致分のみ。片方だけの日付は採用せず『確認できず』）"
        if not any(s.get("role") == note for s in srcs):
            srcs.append({"role": note, "source_url": "docs/automation-trial-20261019.md", "fetched_at": TODAY})
        json.dump(ds, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        # 県議会
        rec = [r for r in pa["data"] if r["pref_code"] == pref][0]
        key = next(k[0] for k, v in g.items() if v["org"] == rec["pref_name"])  # 県の団体コード（310000・320005・390003）
        if not rec["正副議長"].get("副議長氏名"):
            vb = g.get((key, "副議長")), c.get((key, "副議長"))
            if vb[0] and vb[1] and n(vb[0]["name"]) == n(vb[1]["name"]):
                rec["正副議長"]["副議長氏名"] = vb[0]["name"]
                rec.setdefault("data_correction_log", []).append(
                    f"{TODAY} 副議長氏名が空だったため、Grok と Composer が一致した氏名で補った（{vb[0]['src_url']}）。")
        pt = set_dates(rec["正副議長"], key, g, c)
        print(pref, "市町村 議長/副議長 就任日あり:", tot, "県:", pt)
    with open(pa_path, "w", encoding="utf-8") as f:
        json.dump(pa, f, ensure_ascii=False, indent=2)
        f.write("\n")


main()
