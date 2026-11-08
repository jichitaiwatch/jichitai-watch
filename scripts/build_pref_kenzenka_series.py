# -*- coding: utf-8 -*-
"""L-18：都道府県の健全化判断比率の10年度系列（実質公債費比率・将来負担比率）を生成する。

原資料: 総務省「健全化判断比率及び資金不足比率の概要」各年度（市町村版 data/m2_4_kenzenka_shichoson_multiyear.json と同じファイル）
  先頭シート（名称は年度で「1(1)」「県」「健全化（都道府県）」と変わる）の「(1) 都道府県」表。名称列の次の4列＝実質赤字比率・連結実質赤字比率・実質公債費比率・将来負担比率。
  年度ごとのファイルURLは m2_4_kenzenka_shichoson_multiyear.json の sources（role=gaiyou）を使う。
実質赤字比率・連結実質赤字比率は、原資料で赤字額がない場合「－」と表記される（＝赤字なし）。実測したところ 2015〜2024年度×47都道府県のすべてが「－」だったため、
数値の系列にはせず、coverage.deficit_all_dash に事実として記録する（数値が出た年度があれば止まる）。
使い方: python scripts/build_pref_kenzenka_series.py [--src DIR]   --src に fy2015.xls … があればそれを使い、無ければ取得して置く。出力: data/exp_pref_kenzenka.json（地域コード NN000）
"""
from __future__ import annotations

import datetime
import json
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PREFS = "北海道 青森県 岩手県 宮城県 秋田県 山形県 福島県 茨城県 栃木県 群馬県 埼玉県 千葉県 東京都 神奈川県 新潟県 富山県 石川県 福井県 山梨県 長野県 岐阜県 静岡県 愛知県 三重県 滋賀県 京都府 大阪府 兵庫県 奈良県 和歌山県 鳥取県 島根県 岡山県 広島県 山口県 徳島県 香川県 愛媛県 高知県 福岡県 佐賀県 長崎県 熊本県 大分県 宮崎県 鹿児島県 沖縄県".split()
CODE = {n: f"{i + 1:02d}" for i, n in enumerate(PREFS)}


def sources() -> list[dict]:
    d = json.loads((ROOT / "data" / "m2_4_kenzenka_shichoson_multiyear.json").read_text(encoding="utf-8"))
    return [s for s in d["sources"] if s["role"] == "gaiyou"]


def rows(path: Path) -> list[list]:
    """都道府県の表は、どの年度のファイルでも先頭のシート（名称は年度で「1(1)」「県」「健全化（都道府県）」と変わる）。47件が揃うかは呼び出し側で検査する。"""
    if path.suffix == ".xlsx":
        import openpyxl
        wb = openpyxl.load_workbook(path, data_only=True)
        return [list(r) for r in wb.worksheets[0].iter_rows(values_only=True)]
    import xlrd
    sh = xlrd.open_workbook(str(path)).sheet_by_index(0)
    return [sh.row_values(i) for i in range(sh.nrows)]


def main() -> None:
    src = Path(sys.argv[sys.argv.index("--src") + 1]) if "--src" in sys.argv else ROOT / "poc" / "recon-20261108-pref-kenzenka"
    src.mkdir(parents=True, exist_ok=True)
    series: dict[str, dict[str, list]] = {c: {"real_debt_service_pct": [], "future_burden_pct": []} for c in CODE.values()}
    urls = []
    for s in sources():
        fy, url = s["fy"], s["source_url"]
        path = src / f"fy{fy}{Path(url).suffix}"
        if not path.exists():
            urllib.request.urlretrieve(url, path)
        urls.append(url)
        seen: dict[str, list] = {}
        for r in rows(path):
            n = str(r[2]).strip() if len(r) > 2 and r[2] is not None else ""
            if n in CODE:
                seen[n] = r[4:8]
        if len(seen) != 47:
            raise SystemExit(f"{fy}: 都道府県が47件でない（{len(seen)}）")
        for n, v in seen.items():
            if any(isinstance(x, (int, float)) for x in v[:2]):
                raise SystemExit(f"{fy} {n}: 赤字比率に数値がある。deficit_all_dash の前提が崩れたので系列化を検討する")
            if not all(isinstance(x, (int, float)) for x in v[2:]):
                raise SystemExit(f"{fy} {n}: 実質公債費比率・将来負担比率が数値でない {v}")
            series[CODE[n]]["real_debt_service_pct"].append([fy, float(v[2])])
            series[CODE[n]]["future_burden_pct"].append([fy, float(v[3])])
    env = {
        "sources": ["総務省「健全化判断比率及び資金不足比率の概要」平成27〜令和6年度決算（シート「健全化（都道府県）」。市町村版と同じ年度別ファイル）"] + urls,
        "period": "決算年度 2015〜2024（平成27〜令和6年度）の10年度。単位は％",
        "updated": datetime.date.today().isoformat(),
        "notes": ["実質赤字比率・連結実質赤字比率は、原資料で赤字額がない場合「－」と表記される。2015〜2024年度の47都道府県すべてが「－」（赤字なし）だったため、系列にしていない。"],
        "series_items": ["real_debt_service_pct", "future_burden_pct"],
        "coverage": {"prefectures": 47, "deficit_all_dash": True},
        "data": [{"area_code": f"{c}000", "series": s} for c, s in sorted(series.items())],
    }
    (ROOT / "data" / "exp_pref_kenzenka.json").write_text(json.dumps(env, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("OK 47県 x", len(urls), "年度")


if __name__ == "__main__":
    main()
