# -*- coding: utf-8 -*-
"""鳥取31・島根32・高知39 の議長・副議長・会派・議事録を、Grok と Composer の独立出力から突合して確定CSVを書く。

入力: _ai-out/council-NN-{grok,composer}.csv ／ poc/recon-20261025-tottori-shimane-kochi/parsed/people-NN-*.json
出力: poc/recon-20261025-tottori-shimane-kochi/{tottori,shimane,kochi}-final.csv（gen_gikai_council.py の入力形式）
      poc/recon-20261025-tottori-shimane-kochi/pending-NN.csv（突合で決まらず、補い調査に回すもの）
規約（docs/automation-trial-20261019.md §7）:
  - 両者一致→採用。食い違い・片側のみは Claude が裁定（OVERRIDES）。裁定できないものは空欄にして pending に出す（D-25：推定で埋めない）。
  - 会派の人数の合計が議員定数（data/gikai_teiin_NN.json の現員・条例定数）と±1以内でなければ、片側だけの会派は採用しない。
  - 会派に属さない議員の表記は「会派に属さない議員」に統一（無所属・会派に属しない議員は同じ意味）。
使い方: python3 scripts/recon_council_final.py
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pref_args import ROOT, load_master_cities  # noqa: E402

AI = ROOT / "_ai-out"
OUT = ROOT / "poc" / "recon-20261025-tottori-shimane-kochi"
PARSED = OUT / "parsed"
PREFS = {"31": "tottori", "32": "shimane", "39": "kochi"}
NONE_NAME = "会派に属さない議員"
SYN = {"無所属": NONE_NAME, "会派に属しない議員": NONE_NAME, "会派に属さない議員": NONE_NAME}

# ---- Claude の裁定（根拠は備考に残す） ----
# 議長・副議長: code -> (議長, 副議長, 出典URL, 備考)  None は「突合の結果を使う」
CHAIR_OVERRIDES = {
    "312029": ("渡邉穣爾", "今城雅子", "https://www.city.yonago.lg.jp/2919.htm",
               "議長の字体は県の議長名簿（令和8年8月19日現在）の「渡邉」。市のページ（2026年7月13日）は新字体の表記で同一人物。"),
    "322067": ("岩崎勉", "飯橋由久", "https://www.city.yasugi.shimane.jp/gikai/gikainitsuite/giin/giin-50on.html",
               "令和7年11月の改選後の正副議長選出は日本海新聞（2025/11/08）の報道による。公式の発表ページは令和5年11月6日付で改選前のため使わない。"),
    "324418": ("本山修二", "杉本政輝", "https://www.town.shimane-kawamoto.lg.jp/gyosei/town_administration/kawamoto_council/4070",
               "令和8年7月31日の臨時会での選出は中国新聞（2026/7/31）の報道による。町の議員紹介（令和7年12月1日現在）は議長が植田昌平で、選出前の内容。"),
    "325261": (None, "吉田歳造", None,
               "副議長は町の公表資料（令和7年4月3日付）による。同日以降の変更は確認していない。"),
    "392120": ("村田珠美", "山崎晃子", "https://www.city.kami.lg.jp/site/gikai/giin.html",
               "議員任期2026年9月24日開始後の議員紹介（Grok）による。Composer の利根健二・山崎眞幹は改選前の内容と見られ、会派人数の合計も定数と合わない。"),
}
# 片側だけでも、日付が令和8年（2026）以降の公式ページが根拠のものは採用する
CHAIR_ONE_SIDED_OK = {"392081", "392103", "393011", "393878", "392090"}  # 392090 土佐清水: 市議選後（2026/9/14現在）の公式名簿を Composer が確認
# 会派: 公式ページの人数が定数と整合する片側だけの採用
COUNCIL_ONE_SIDED_OK = {"322067", "392065", "392081", "393860", "392120"}
COUNCIL_PREFER = {"392120": "grok", "322091": "grok"}


def norm_kaiha(s: str) -> list[tuple[str, int]]:
    out = []
    for part in filter(None, s.strip().split("；")):
        n, c = part.rsplit(":", 1)
        out.append((SYN.get(n.strip(), n.strip()), int(c)))
    return out


def kaiha_str(lst: list[tuple[str, int]]) -> str:
    return "；".join(f"{n}:{c}" for n, c in lst)


def load_council(pref: str, ai: str) -> dict[str, list[str]]:
    rows = list(csv.reader(open(AI / f"council-{pref}-{ai}.csv", encoding="utf-8-sig", newline="")))
    return {r[0]: r for r in rows[1:] if r and r[0]}


def read_people(pref: str, ai: str) -> list[dict]:
    """前回分（people-NN-*.json）に、補い調査（-f2.json）で氏名が出た行を重ねる（同じ AI・同じ団体コード・同じ役職は補いが置き換える）。"""
    base = json.load(open(PARSED / f"people-{pref}-{ai}.json", encoding="utf-8"))
    f2p = PARSED / f"people-{pref}-{ai}-f2.json"
    if f2p.exists():
        f2 = json.load(open(f2p, encoding="utf-8"))
        keys = {(r["code"], r["role"]) for r in f2}
        base = [r for r in base if (r["code"], r["role"]) not in keys] + f2
    return base


def load_people(pref: str, ai: str) -> dict[tuple[str, str], dict]:
    d = {}
    for r in read_people(pref, ai):
        if r["role"] in ("議長", "副議長"):
            d[(r["code"], r["role"])] = r
    return d


def teiin_of(pref: str) -> dict[str, tuple[int, int]]:
    d = json.load(open(ROOT / "data" / f"gikai_teiin_{pref}.json", encoding="utf-8"))["data"]
    return {r["area_code"]: (r["議員定数"], r["現員数"]) for r in d}


NAMEBOOK: dict[str, str] = {}


def build_namebook() -> None:
    for pref in PREFS:
        for ai in ("grok", "composer"):
            for r in read_people(pref, ai):
                if r["role"] in ("議長", "副議長") and r["sei"] and r["mei"] and (r["sei"] + r["mei"]) == r["name"]:
                    NAMEBOOK.setdefault(r["name"], f"{r['sei']} {r['mei']}")


def pretty(name: str, rec: dict | None = None) -> str:
    return NAMEBOOK.get(name, name)


F2_MINUTES = json.load(open(PARSED / "followup2-minutes.json", encoding="utf-8")) if (PARSED / "followup2-minutes.json").exists() else {}
F2_KAIHA = json.load(open(PARSED / "followup2-kaiha.json", encoding="utf-8")) if (PARSED / "followup2-kaiha.json").exists() else {}


def main() -> None:
    build_namebook()
    for pref, slug in PREFS.items():
        cities = load_master_cities(pref)
        teiin = teiin_of(pref)
        gc, cc = load_council(pref, "grok"), load_council(pref, "composer")
        gp, cp = load_people(pref, "grok"), load_people(pref, "composer")
        rows, pending = [], []
        for code, name in cities.items():
            g, c = gc.get(code), cc.get(code)
            note = []
            # ---- 議長・副議長 ----
            chair = vice = ""
            url = ""
            ov = CHAIR_OVERRIDES.get(code)
            names = {}
            for role in ("議長", "副議長"):
                a, b = gp.get((code, role)), cp.get((code, role))
                na, nb = (a or {}).get("name", ""), (b or {}).get("name", "")
                rec = a if na else b
                if na and na == nb:
                    names[role] = (na, rec)
                elif code in CHAIR_ONE_SIDED_OK and (na or nb) and not (na and nb):
                    names[role] = (na or nb, rec)
                else:
                    names[role] = ("", rec)
            if ov:
                ch, vi, u, n = ov
                if ch:
                    chair = ch
                if vi:
                    vice = vi
                url = u or ""
                note.append(n)
                if ch is None:
                    chair, _ = names["議長"]
                if not url:
                    url = (names["議長"][1] or {}).get("src_url", "")
            else:
                chair, vice = names["議長"][0], names["副議長"][0]
                url = (names["議長"][1] or {}).get("src_url", "")
            chair = pretty(chair) if chair else ""
            vice = pretty(vice) if vice else ""
            if not chair or not vice:
                pending.append((code, name, "議長・副議長", f"議長={chair or '空'} 副議長={vice or '空'}"))
            # ---- 会派 ----
            ka = ""
            kdate = ""
            kurl = ""
            la = norm_kaiha(g[2]) if g and g[2].strip() else []
            lb = norm_kaiha(c[2]) if c and c[2].strip() else []
            ds, gen = teiin.get(code, (None, None))

            def ok_total(lst: list[tuple[str, int]]) -> bool:
                t = sum(n for _, n in lst)
                return ds is not None and (abs(t - ds) <= 1 or abs(t - gen) <= 1)

            if la and lb and sorted(la) == sorted(lb):
                ka = kaiha_str(la)
                kdate = (g[3] or c[3]).strip()
                kurl = g[4] or c[4]
            elif code in COUNCIL_ONE_SIDED_OK or code in COUNCIL_PREFER:
                pick = COUNCIL_PREFER.get(code, "grok" if la else "composer")
                lst, row = (la, g) if pick == "grok" else (lb, c)
                if lst and ok_total(lst):
                    ka, kdate, kurl = kaiha_str(lst), row[3].strip(), row[4]
                else:
                    pending.append((code, name, "会派", f"人数合計が定数と合わない または 空 {lst}"))
            elif la or lb:
                pending.append((code, name, "会派", f"食い違い G={kaiha_str(la)} C={kaiha_str(lb)}"))
            if not ka and code in F2_KAIHA:
                o = F2_KAIHA[code]
                ka, kdate, kurl = o["会派一覧"], o["基準日"], o["URL"]
                pending[:] = [x for x in pending if not (x[0] == code and x[2] == "会派")]
                note.append("会派は補い調査で Grok と Composer が一致。")
            # ---- 議事録 ----
            fmt = sysn = murl = ""
            fa, fb = (g[5].strip() if g else ""), (c[5].strip() if c else "")
            if fa and fa == fb:
                fmt = fa
                src = g if g[7].strip() else c
                sysn, murl = src[6].strip(), src[7].strip()
            elif fa == "会議録検索システム" and g and ("開いた" in g[-1]) and g[7].strip():
                fmt, sysn, murl = fa, g[6].strip(), g[7].strip()
                note.append("会議録検索システムの画面は Grok が開いて確認（Composer は未確認）。")
            elif fa or fb:
                pending.append((code, name, "議事録", f"G={fa}:{g[7] if g else ''} C={fb}:{c[7] if c else ''}"))
            if not fmt and code in F2_MINUTES:
                o = F2_MINUTES[code]
                fmt, sysn, murl = o["形式"], o["システム名"], o["URL"]
                pending[:] = [x for x in pending if not (x[0] == code and x[2] == "議事録")]
                note.append("議事録: " + o["備考"])
            nodata = g and c and not la and not lb
            rows.append({
                "area_code": code, "団体名": name, "議長氏名": chair, "副議長氏名": vice, "正副議長_出典URL": url,
                "会派一覧": ka, "会派_基準日": kdate, "会派_出典URL": kurl,
                "議事録_公開形式": fmt, "議事録_システム名": sysn, "議事録_URL": murl, "備考": " ".join(note),
            })
        fn = OUT / f"{slug}-final.csv"
        with open(fn, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        with open(OUT / f"pending-{pref}.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["area_code", "団体名", "項目", "状況"])
            w.writerows(pending)
        print(pref, fn.name, len(rows), "pending", len(pending))


main()
