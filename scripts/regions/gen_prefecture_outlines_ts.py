"""design/prefecture-outlines/prefecture-outlines.json から lib/prefecture-outlines.ts を作る（2026-12-14 UI改修）。

使い方：python -I scripts/regions/gen_prefecture_outlines_ts.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
d = json.loads((ROOT / "design/prefecture-outlines/prefecture-outlines.json").read_text(encoding="utf-8"))
lines = [
    "// lib/prefecture-outlines.ts — 生成物。手で直さない（scripts/regions/gen_prefecture_outlines_ts.py）。",
    "// 元：design/prefecture-outlines/prefecture-outlines.json（国土地理院「地球地図日本」〈dataofjapan/land 経由〉を自治体Watchが加工。出典は /data）。",
    "// 県ページ・トップの県カードの小さな県の形に使う（2026-12-14 UI改修）。キーは県コード2桁。サーバー側でだけ読む。",
    "export const PREFECTURE_OUTLINES: Record<string, { viewBox: string; d: string }> = {",
]
for name, v in sorted(d.items(), key=lambda kv: kv[1]["id"]):
    lines.append(f'  "{v["id"]:02d}": {{ viewBox: "{v["viewBox"]}", d: "{v["path"]}" }}, // {name}')
lines.append("};")
(ROOT / "lib/prefecture-outlines.ts").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
