"""郡上市議会：画像のPDFの会期に、目視で転記した件名・番号・議決日・審議結果を入れる（2026-11-28）。

背景：画像のPDF（令和4年・令和6〜7年・令和8年第1回臨時会）は、記号を機械で分類し印字の賛成数・反対数で検算して取り込んだが、
件名などの文字は機械の読み取り（OCR）が崩れていて使えず、件名が空のままだった（title_ocr だけ）。
転記：data/giketsu/transcribe/212199/<会期名>.tsv（番号・件名・議決日・審議結果・賛成・反対・［機械の読み取りに無い行だけ］記号）。

突き合わせ（推定で合わせない）：
- 転記の行と既存の議案を、並びの順に、目視で読んだ印字の賛成数・反対数が既存の記号（○・×）の数と一致し、件名が機械の読みと似ている（似ている度合い0.3以上）ものどうしで対応させる（動的計画法）。似ていない対応は一覧に出し、目で確かめる。
- 対応した議案は、既存の記号の数（○・×）が転記の賛成数・反対数と一致することを確かめる。合わなければ止める。
- 既存に無い行（機械が行を読み落とした）は、目視で読んだ記号の列が必要。○・×の数が賛成数・反対数と一致しなければ止める。
- 既存の議案が転記のどの行にも対応しなければ止める。
使い方：python3 scripts/giketsu/gujo_transcribe_merge.py <会期名>…（引数なしなら転記のある全会期）
"""
import json, sys, difflib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
F = ROOT / "data/giketsu/21/212199.json"
TDIR = ROOT / "data/giketsu/transcribe/212199"
SYM = {"／": None, "○": "賛成", "×": "反対", "欠": "欠席", "退": "退席", "除": "除斥", "棄": "棄権", "－": "議長"}


def rows(path: Path):
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        c = line.split("\t") + [""] * 7
        out.append({"no": c[0], "title": c[1], "date": c[2], "result": c[3],
                    "yes": int(c[4]) if c[4] else None, "no_": int(c[5]) if c[5] else None, "marks": c[6].strip()})
    return out


def ival(x):
    try:
        return int(x)
    except (TypeError, ValueError):
        return None


def tally(votes):
    o = [v.get("orig") for v in votes.values()]
    return o.count("○"), o.count("×")


def merge(label: str, d: dict):
    s = next(x for x in d["sessions"] if x["label"] == label)
    if not any("title_ocr" in it for it in s["items"]):
        print(f"{label}: 転記済み（何もしない）")
        return
    T = rows(TDIR / f"{label}.tsv")
    old = s["items"]
    n, m = len(T), len(old)
    NEG = -1e9
    # 動的計画法：対応（印字の数が一致する場合だけ）＝件名の似ている度合い、飛ばし＝0
    sc = [[0.0] * (m + 1) for _ in range(n + 1)]
    bk = [[None] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        for j in range(m + 1):
            if i == 0 and j == 0:
                continue
            best, how = NEG, None
            if i > 0 and sc[i - 1][j] > best:
                best, how = sc[i - 1][j], "t"  # 転記の行だけ（機械が読み落とした行）
            if j > 0 and sc[i][j - 1] - 5 > best:
                best, how = sc[i][j - 1] - 5, "o"  # 既存だけ（許さない。後で止める）
            if i > 0 and j > 0:
                t, o = T[i - 1], old[j - 1]
                # 目視で読んだ印字の賛成数・反対数が、既存の記号（○・×）の数と一致するものだけ（報告など採決の無い行は 0・0）
                if (t["yes"] or 0, t["no_"] or 0) == tally(o.get("votes") or {}):
                    # 機械の読みは欄がずれていることがあるので、番号の欄と件名の欄をつないで比べる
                    ocr = (o.get("no_ocr") or "") + (o.get("title_ocr") or "")
                    r = difflib.SequenceMatcher(None, t["title"], ocr).ratio()
                    # 似ている度合いの高い対応ほど選ばれる。機械の読みが崩れて似ていない行（0.3未満）は、
                    # 前後の対応に挟まれて他に行き場がないときだけ対応し、後で一覧に出して目で確かめる
                    if sc[i - 1][j - 1] + r + 0.3 > best:
                        best, how = sc[i - 1][j - 1] + r + 0.3, "m"
            sc[i][j], bk[i][j] = best, how
    i, j, pairs = n, m, []
    while i or j:
        h = bk[i][j]
        if h == "m":
            pairs.append((i - 1, j - 1)); i -= 1; j -= 1
        elif h == "t":
            pairs.append((i - 1, None)); i -= 1
        else:
            sys.exit(f"止める：{label} 既存の議案 {j-1}（{old[j-1].get('title_ocr','')[:30]}）が転記のどの行にも対応しない")
    pairs.reverse()
    for ti, oj in pairs:
        if oj is not None:
            o = old[oj]
            r = difflib.SequenceMatcher(None, T[ti]["title"], (o.get("no_ocr") or "") + (o.get("title_ocr") or "")).ratio()
            if r < 0.3:
                print(f"  要確認（似ていない対応 {r:.2f}）：{T[ti]['no']} ← 機械の読み「{(o.get('no_ocr') or '')}{(o.get('title_ocr') or '')}」")
    keys = list(old[0]["votes"].keys()) if old and old[0].get("votes") else [str(k) for k in range(len(s.get("members", [])))]
    new_items, added = [], 0
    for ti, oj in pairs:
        t = T[ti]
        if oj is not None:
            it = dict(old[oj])
            y, x = tally(it.get("votes") or {})
            if t["yes"] is not None and (y, x) != (t["yes"], t["no_"]):
                sys.exit(f"止める：{label} {t['no']} 記号の数 {y}/{x} と印字 {t['yes']}/{t['no_']} が合わない")
            if t["marks"]:
                sys.exit(f"止める：{label} {t['no']} は既存に対応したのに記号の列が書かれている（転記の誤り）")
        else:
            mk = list(t["marks"])
            if len(mk) != len(keys):
                sys.exit(f"止める：{label} {t['no']} は機械の読み取りに無い行。記号の列（{len(keys)}字）が要る（今 {len(mk)}字）")
            votes = {k: {"orig": c, "std": SYM.get(c)} for k, c in zip(keys, mk)}
            y, x = tally(votes)
            if t["yes"] is not None and (y, x) != (t["yes"], t["no_"]):
                sys.exit(f"止める：{label} {t['no']} 目視の記号 {y}/{x} と印字 {t['yes']}/{t['no_']} が合わない")
            cnt = {}
            for v in votes.values():
                k = v["std"] or ("斜線" if v["orig"] == "／" else "?")
                cnt[k] = cnt.get(k, 0) + 1
            it = {"printed_yes": t["yes"], "printed_no": t["no_"], "counts": cnt, "votes": votes, "check": None,
                  "votes_basis": "機械の読み取りが行を読み落としたため、記号を目視で転記（2026-11-28）"}
            added += 1
        for k in ("no_ocr", "title_ocr", "date_ocr", "result_ocr"):
            it.pop(k, None)
        it.pop("ocr", None)
        out = {"no": t["no"], "title": t["title"], "date": t["date"], "result_orig": t["result"]}
        # 印字の賛成数・反対数は目視の値にする（機械の読みは誤りがある）
        it["printed_yes"] = None if t["yes"] is None else str(t["yes"])
        it["printed_no"] = None if t["no_"] is None else str(t["no_"])
        out.update({k: v for k, v in it.items() if k not in out})
        out["text_basis"] = "件名・番号・議決日・審議結果は画像を目視で転記（2026-11-28）"
        new_items.append(out)
    s["items"] = new_items
    print(f"{label}: 転記 {n} 行・既存 {m} 件 → {len(new_items)} 件（目視で記号を補った行 {added}）")


def main(labels):
    d = json.loads(F.read_text(encoding="utf-8"))
    if not labels:
        labels = sorted(p.stem for p in TDIR.glob("*.tsv"))
    for lb in labels:
        merge(lb, d)
    F.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1:])
