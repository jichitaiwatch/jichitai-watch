"""岐阜市議会：会派の略称の欄に賛否の記号がつながって入った4会期を直す（2026-11-28）。

原因：縦書きの会派の略称と、その下の賛否の記号を、1つの文字列として読んだ。
直し方：文字列の先頭の「記号でない文字」を略称とし、その会期のPDFの凡例（「自民：自民岐阜 市民：…」）で正式名称に引く。
条件：略称が凡例にある（または「-」＝会派の記載なし）こと。満たさない会期は直さず止める（推定で埋めない＝D-25）。
使い方：python3 scripts/giketsu/gifu_group_fix.py <PDFのあるフォルダ>
"""
import json, re, sys, collections
from pathlib import Path
import pdfplumber

F = Path(__file__).resolve().parents[2] / "data/giketsu/21/212016.json"
SYM = set("〇○×－-ー―欠退除棄0123456789")

def legend(pdf: Path) -> dict:
    with pdfplumber.open(pdf) as p:
        text = "\n".join(pg.extract_text() or "" for pg in p.pages[:1])
    line = next(l for l in text.splitlines() if "：" in l and "自民" in l)
    return dict(re.findall(r"(\S+?)：(\S+)", line))

def main(pdfdir: str):
    d = json.loads(F.read_text(encoding="utf-8"))
    fixed = []
    for s in d["sessions"]:
        if not any(any(c in (m.get("group") or "") for c in "〇○×－欠") for m in s["members"]):
            continue
        lg = legend(Path(pdfdir) / s["source"]["file"])
        new = []
        for m in s["members"]:
            raw = m.get("group_abbr") or ""
            ab = ""
            for c in raw:
                if c in SYM and not (c == "-" and ab == ""):
                    break
                ab += c
                if ab == "-":
                    break
            if ab == "-":
                new.append(("-", "会派の記載なし"))
            elif ab in lg:
                new.append((ab, lg[ab]))
            else:
                sys.exit(f"止める：{s['label']} 議席{m['seat']} 略称「{ab}」が凡例 {lg} に無い")
        for m, (ab, g) in zip(s["members"], new):
            m["group_abbr"], m["group"] = ab, g
        fixed.append((s["label"], dict(collections.Counter(g for _, g in new))))
    F.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for f in fixed:
        print(f)

if __name__ == "__main__":
    main(sys.argv[1])
