"""森林環境譲与税：出典のリンク先を、PDFなどのファイルから「そのファイルを載せている公式ページ」に替える（2026-12-16 運営者指示）。

入力（recon/20261017-forest-tax/source-pages-20261216.json）は、譲与税の調査で記録した公式ページ（shito_url）と、ファイルのURLから分かるページ番号を、
1件ずつ開いて確かめた結果。愛知の市町村はブラウザで開いて、ページにそのファイルへのリンクがあることを確かめた。
source_url（値を読んだファイル）はそのまま残し、source_page_url を足す。ページが見つからないものは足さない（画面はファイルへのリンクのまま）。
"""
import json, pathlib, re

ROOT = pathlib.Path(__file__).resolve().parent.parent
isfile = lambda u: bool(re.search(r"\.(pdf|xlsx?|docx?)($|\?)", u or "", re.I))
pages = {}
for r in json.loads((ROOT / "recon/20261017-forest-tax/source-pages-20261216.json").read_text(encoding="utf-8")):
    if r["check"] in ("ok", "確認", "遮断") and r["page"] and not isfile(r["page"]):
        pages[r["area_code"]] = r["page"]
# ブラウザで開いて直したもの（移転先・PDFの置き場所から分かったページ）
pages.update({
    "232025": "https://www.city.okazaki.lg.jp/shisei/yosan/1006101/1010956.html",
    "232041": "https://www.city.seto.aichi.jp/docs/2010/11/10/03822/",
    "232190": "https://www.city.komaki.aichi.jp/admin/soshiki/chiikikassei/nousei/3/1/rinmu/31394.html",
    "232211": "https://www.city.shinshiro.lg.jp/sangyo/nogyo-ringyo/ringyo/shinrinzoyo.html",
    "232246": "https://www.city.chita.lg.jp/docs/2023111300034/",
    "234419": "https://www.town.agui.lg.jp/0000005253.html",
    "23": "https://www.pref.aichi.jp/soshiki/rinmu/r6jyouyozeisito.html",
})
# 開いたページに、譲与税の使途の資料へのリンクが見当たらなかったもの（ファイルへのリンクのまま）
for code in ("232149", "232271"):
    pages.pop(code, None)

left = []
for name in ("21", "23", "24", "pref_21", "pref_23", "pref_24"):
    p = ROOT / f"data/forest_tax_use_r6_trial_{name}.json"
    raw = p.read_bytes().decode("utf-8")
    d = json.loads(raw)
    n = 0
    for r in d["data"]:
        r.pop("source_page_url", None)
        if isfile(r["source_url"]) and r["area_code"] in pages:
            r["source_page_url"] = pages[r["area_code"]]
            n += 1
        elif isfile(r["source_url"]):
            left.append(r["city_name"])
    out = json.dumps(d, ensure_ascii=False, indent=1) + ("\n" if raw.endswith("\n") else "")
    p.write_bytes((out.replace("\n", "\r\n") if "\r\n" in raw else out).encode("utf-8"))
    print(name, n)
print("ファイルのまま：", len(left), left)
