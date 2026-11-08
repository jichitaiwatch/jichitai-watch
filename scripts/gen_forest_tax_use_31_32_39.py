#!/usr/bin/env python3
"""森林環境譲与税の使途（令和6年度）: 鳥取31・島根32・高知39 の最終データを作る（試作 D-24）。

入力: _ai-out/shinrin-tsk-{grok,composer}.csv（独立・相互に非参照）／ data/forest_tax_r6_trial.json（総務省の譲与額）
      poc/recon-20261025-tottori-shimane-kochi/pref-base.json（県分の譲与額）
裁定規約（docs/automation-trial-20261019.md §7 の6）:
  - 両者の活用額・基金積立額が一致 → 採用。
  - 食い違い → Grok を採用する。理由: Composer の活用額は、基金積立・他の財源・基金残高・当初予算を含めた値になっている行が多く
    （例: Composer の活用額＝Grok の活用額＋基金積立額）、Grok は各行の備考に列の対応と合計の導出を書いている。
    Grok の読み取り自体が確定できない行（OV）だけ、読み取れた値を備考に残して値を空にする。
  - 片側だけが空 → 読み取れた側を採用。両側とも空 → 未取得（D-25）。
  - 活用額＋基金積立額が譲与額に一致 → 整合。一致しない → 不一致（資料の値のまま、推定で直さない）。
出力: data/forest_tax_use_r6_trial_{31,32,39}.json（市町村）, data/forest_tax_use_r6_trial_pref_{31,32,39}.json（県）
実行: python3 scripts/gen_forest_tax_use_31_32_39.py
"""
import csv
import json
import os
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AIOUT = os.path.join(ROOT, "_ai-out")
BASE = os.path.join(ROOT, "poc", "recon-20261025-tottori-shimane-kochi")
UPDATED = "2026-10-25"

NOTES = (
    "試作（D-24）。公開しない。各自治体の使途公表（令和6年度）を読み取った値。jouyo_yenは総務省PDF。"
    "katsuyo_yenは基金積立を除く事業への充当額（basisが事業費の団体は財源内訳が無い）。"
    "kikin_tsumitate_yenは基金への積立額。check=整合は活用額＋基金積立額が譲与額に一致、不一致は資料の値のまま（推定で直さない）、"
    "確定できないは機械で数値の対応を決められなかったもの（値は空・読み取れた数値を備考に）、未取得は機械で探して到達できなかったもの。"
    "基金残高・未執行額は載せない（L-8裁定）。 main_usesは金額の大きい順に最大3件で、基金への積立も使途として含める（2026-10-17 運営者裁定）。"
    "読み取りは外部AI2系統（Grok・Composer、相互に非参照）で行い、食い違いの行は Claude が両者の備考と整合を照らして裁定した（2026-10-25）。"
)
PREF_NOTES = (
    "都道府県版（県自身が受け取った譲与税）。area_code は都道府県2桁。各県の令和6年度の使途公表を読み取った値。"
    "基金残高・未執行額は載せない。main_usesは金額の大きい順に最大3件で、基金への積立も使途として含める。"
)
PREF_NAMES = {"31": "鳥取県", "32": "島根県", "39": "高知県"}
N_AGREE = "外部AI2系統（Grok・Composer）が一致"
N_GROK = ("外部AIの2系統の値が食い違い、Grokの値を採用。Composerの活用額は基金積立・他の財源・基金残高・当初予算などを含めた値になっていた"
          "（Grokは備考に列の対応と合計の導出を残している）。公式資料での個別照合は未実施")
N_GROK_ONLY = "外部AIのGrokのみが読み取り（Composerは未取得）。公式資料での個別照合は未実施"

# Grok の読み取り自体を確定できない行
OV = {
    "325261": dict(check="確定できない",
                   note="Grokは令和6年度の決算状況PDFの譲与税の列の合計675千円と読み、Composerは同じPDFの表見出しが令和5年度で1,350千円と読んだ。"
                        "年度の対応を機械で決められないため値は空（補い調査に回す）"),
}


def load(ai):
    with open(os.path.join(AIOUT, f"shinrin-tsk-{ai}.csv"), encoding="utf-8-sig", newline="") as f:
        return {r["団体コード"]: r for r in csv.DictReader(f)}


def num(v):
    v = (v or "").strip()
    return int(v) if v.isdigit() else None


def uses_of(row):
    out = []
    for m in (row.get("使途一覧") or "").split("；"):
        if ":" not in m:
            continue
        name, amt = m.rsplit(":", 1)
        if amt.strip().isdigit() and int(amt) > 0:
            out.append({"name": name.strip(), "yen": int(amt)})
    return out


def main_uses(uses, kikin):
    xs = list(uses)
    if kikin:
        xs.append({"name": "基金への積立", "yen": kikin})
    xs.sort(key=lambda x: -x["yen"])
    return xs[:3]


def build(code, jouyo, g, c, kind):
    gr, cr = g[code], c[code]
    name = (gr["団体名"] or cr["団体名"]).replace("（県自身）", "")
    url = (gr["出典URL"] or cr["出典URL"]).split(" / ")[0]
    ov = OV.get(code)
    base = dict(area_code=code, city_name=name, jouyo_yen=jouyo, source_url=url)
    if ov:
        return dict(base, katsuyo_yen=None, katsuyo_basis=None, kikin_tsumitate_yen=None, main_uses=[], check=ov["check"], note=ov["note"])
    gK, cK = num(gr["活用額_円"]), num(cr["活用額_円"])
    gB, cB = num(gr["基金積立額_円"]), num(cr["基金積立額_円"])
    if gK is None and cK is None:
        return dict(base, katsuyo_yen=None, katsuyo_basis=None, kikin_tsumitate_yen=None, main_uses=[], check="未取得",
                    note="機械で探して令和6年度の使途の数値に届かなかった（外部AI2系統とも。公表PDFの取得制限・令和7年度分のみ掲載などの事情を備考に確認）")
    if gK is not None and cK is None:
        K, B, src, note = gK, gB, gr, N_GROK_ONLY
    elif gK is None:
        K, B, src, note = cK, cB, cr, "外部AIのComposerのみが読み取り（Grokは未取得）。公式資料での個別照合は未実施"
    elif (gK, gB or 0) == (cK, cB or 0):
        K, B, src, note = gK, gB, gr, N_AGREE
    else:
        K, B, src, note = gK, gB, gr, N_GROK
    basis = (src["活用額の根拠区分"] or "").strip() or (gr["活用額の根拠区分"] or cr["活用額の根拠区分"]).strip()
    uses = uses_of(src) or uses_of(gr) or uses_of(cr)
    total = K + (B or 0)
    check = "整合" if jouyo is not None and total == jouyo else "不一致（資料の値のまま）"
    if kind == "pref":
        note = N_AGREE if (gK, gB or 0) == (cK, cB or 0) else note
    return dict(base, katsuyo_yen=K, katsuyo_basis=basis, kikin_tsumitate_yen=B, main_uses=main_uses(uses, B), check=check, note=note)


def main():
    g, c = load("grok"), load("composer")
    with open(os.path.join(ROOT, "data", "forest_tax_r6_trial.json"), encoding="utf-8") as f:
        sou = json.load(f)["data"]
    jouyo = {r["area_code"]: r["jouyo_total_sen"] * 1000 for r in sou}
    with open(os.path.join(BASE, "pref-base.json"), encoding="utf-8") as f:
        pbase = json.load(f)
    for pc in ("31", "32", "39"):
        codes = sorted(k for k in c if len(k) == 6 and k[:2] == pc)
        rows = [build(k, jouyo[k], g, c, "city") for k in codes]
        prow = [build(pc, pbase[pc]["jouyo_yen"], g, c, "pref")]
        prow[0]["city_name"] = PREF_NAMES[pc]
        for kind, data, notes in (("", rows, NOTES), ("pref_", prow, PREF_NOTES)):
            ds = {"updated": UPDATED, "fiscal_year": "令和6年度", "unit": "円", "notes": notes, "data": data}
            p = os.path.join(ROOT, "data", f"forest_tax_use_r6_trial_{kind}{pc}.json")
            with open(p, "w", encoding="utf-8") as f:
                json.dump(ds, f, ensure_ascii=False, indent=1)
                f.write("\n")
            print(os.path.basename(p), len(data), dict(Counter(r["check"] for r in data)))


if __name__ == "__main__":
    main()
