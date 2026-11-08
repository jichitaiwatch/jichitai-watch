# -*- coding: utf-8 -*-
"""県を加える回で、Claude の作業場所から届かない政府サイトの元ファイルを、運営者の PC でまとめて取って1つの zip にする。

位置づけ: docs/automation-trial-20261019.md §7（2026-10-25 の段取りの改訂）。運営者の操作を「1行のコマンド＋zip の添付」の1回にする。
対象（どれも全国分のファイル。県ごとに変わらない）:
  - 総務省 決算状況調（市町村・FY2015〜2024）60 本と健全化判断比率の概要 10 本（scripts/fetch_multiyear_kessan.py と同じ名前で data/cache へ）
  - 厚労省 介護保険料の基準額一覧（scripts/m2_kaigo_premium.py と同じ data/cache/m2_001253800.xlsx）
  - 総務省 森林環境譲与税の譲与額（令和6年度・PDF）と林野庁 使途公表URL一覧（Excel）
すでに data/cache にあるファイルは取り直さない（前の回の取得物をそのまま使う）。
出力: _ai-out/pc-sources.zip（_ai-out/ は git の管理外）。

  python scripts/pc_bundle_sources.py
"""
from __future__ import annotations

import importlib.util
import sys
import time
import zipfile
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data" / "cache"
OUT = ROOT / "_ai-out" / "pc-sources.zip"
UA = {"User-Agent": "Mozilla/5.0 (jichitai-watch source bundler)"}

EXTRA = [
    # (保存名, URL)
    ("m2_001253800.xlsx", "https://www.mhlw.go.jp/content/12303500/001253800.xlsx"),
    ("soumu_001001827_forest_jouyo_r6.pdf", "https://www.soumu.go.jp/main_content/001001827.pdf"),
    ("rinya_kankyouzei_jouyozei-12.xlsx", "https://www.rinya.maff.go.jp/j/keikaku/kankyouzei/attach/xls/kankyouzei_jouyozei-12.xlsx"),
]


def fetch(url: str, dest: Path) -> None:
    if dest.exists() and dest.stat().st_size > 0:
        print(f"  [済] {dest.name}")
        return
    print(f"  [取得] {dest.name} ...", end=" ", flush=True)
    r = requests.get(url, timeout=180, headers=UA)
    r.raise_for_status()
    dest.write_bytes(r.content)
    print(f"{len(r.content):,} バイト")
    time.sleep(0.5)


def main() -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    print("1/3 決算状況調・健全化判断比率（総務省）")
    spec = importlib.util.spec_from_file_location("fmk", ROOT / "scripts" / "fetch_multiyear_kessan.py")
    fmk = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(fmk)
    fmk.main()

    print("2/3 介護保険料・森林環境譲与税")
    for name, url in EXTRA:
        fetch(url, CACHE / name)

    print("3/3 zip にまとめる")
    files = sorted(CACHE.glob("kessan_fy*_*.*")) + sorted(CACHE.glob("kenzenka_fy*_gaiyou.*"))
    files += [CACHE / name for name, _ in EXTRA]
    missing = [p.name for p in files if not p.exists()]
    if missing:
        raise SystemExit(f"止めた：無いファイル {missing}")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        for p in files:
            z.write(p, arcname=p.name)
    print(f"できた：{OUT}（{len(files)} ファイル・{OUT.stat().st_size:,} バイト）")
    if len(files) != 73:
        print(f"注意：ファイル数が 73 ではない（{len(files)}）。そのまま添付してよい（Claude が中身を確かめる）")


if __name__ == "__main__":
    sys.exit(main())
