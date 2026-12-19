"""岐阜県議会の議決内容（HTML）と賛否内訳（PDF）を data/giketsu/21/210005.json に取り込む（2026-11-28）。

入力：scripts/giketsu/fetch_pref_gifu.py が人のPCで保存した html/・pdf/・fetch.log（第1引数＝そのフォルダ）。
出力：data/giketsu/21/210005.json（スキーマ giketsu-v0-draft。粒度＝議案×会派。県の資料は議員ごとではなく会派ごと）。
規則：
- 議案の一覧・区分・番号・件名は HTML の表から。区分の意味（全一＝全会一致 など）は、ページの表の見出し（caption）の定義の文言をそのまま使う。
- 賛成多数の議案の議決結果・議決日・会派ごとの○×は、区分欄のリンク先の賛否内訳PDF（文字つき）の表から。番号で行を引く。
- 会派ごとの○×は votes に会派名をキーとして入れる（○→賛成、×→反対、「棄権」→棄権、その他の記号は記号のまま＝推定しない）。
- 表の下の注記（※）は note にそのまま入れる。会派の所属議員（PDFの下の表）は session.group_members に入れる。
- 合わない点（番号がPDFに無い・会期名が違う）は止めずに一覧に出す。
使い方：python3 scripts/giketsu/gifu_pref_import.py <html/・pdf/・fetch.log のあるフォルダ>
"""
import json, re, sys, unicodedata, glob, os
from pathlib import Path
import pdfplumber

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data/giketsu/21/210005.json"
N = lambda s: unicodedata.normalize("NFKC", s or "").replace("​", "").strip()
ERA = {"平成": 1988, "令和": 2018}
VS = re.compile("[\U000E0100-\U000E01EF\uFE00-\uFE0F]")


def label_of(h1: str):
    z = N(h1)
    m = re.search(r"(平成|令和)(元|\d+)年第(\d+)回[^定臨]*(定例会|臨時会)", z)
    if not m:
        return None
    return f"{m.group(1)}{m.group(2)}年第{m.group(3)}回{m.group(4)}"


def cells(tr):
    return [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", c)).replace("​", "").strip() for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]


def parse_html(path, base_url):
    s = open(path, encoding="utf-8", errors="ignore").read()
    h1 = re.search(r"<h1[^>]*>(.*?)</h1>", s, re.S)
    label = label_of(re.sub(r"<[^>]+>", "", h1.group(1))) if h1 else None
    items, section, block, lastdef, prevdefs = [], None, None, "", {}
    # 表の前後の見出し（知事提出議案・請願・議員発案）と caption を順に拾う
    for m in re.finditer(r"<table.*?</table>|<(?:p|h[1-6])[^>]*>.*?</(?:p|h[1-6])>", s, re.S):
        chunk = m.group(0)
        if not chunk.startswith("<table"):
            t = N(re.sub(r"<[^>]+>", "", chunk))
            mm = re.match(r"\d\)\s*(知事提出議案|請願|議員発案)", t)
            if mm:
                section = mm.group(1)
            if re.search(r"区分[欄覧]?[／/]|賛多[：:]", t):
                lastdef = t  # 表の見出し（caption）が無いページは、表の前の段落に区分の定義がある
            continue
        cap = re.search(r"<caption[^>]*>(.*?)</caption>", chunk, re.S)
        capt = N(re.sub(r"<[^>]+>", "", cap.group(1))) if cap else lastdef
        defs = {}
        for k, v in re.findall(r"(全[一ー]|賛多|継続|否決|承認)[：:]([^、】（]+(?:（認定）)?)", capt):
            defs[k.replace("ー", "一")] = re.sub(r"[(（]※賛否内訳あり[)）]", "", v).strip()
        if not defs:  # caption が「継続審査」だけの表は、直前の表の区分の定義を引き継ぐ。caption の語は表のまとまりの名前として残す
            defs = prevdefs
        else:
            prevdefs = defs
        block = capt if capt and not re.search(r"区分|賛多", capt) else None
        for tr in re.findall(r"<tr.*?</tr>", chunk, re.S):
            c = cells(tr)
            raw = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
            if len(c) == 1:
                block = c[0]; continue
            if len(c) != 3 or c[0] in ("区分", ""):
                continue
            ku = re.sub(r"\s*\[PDF.*", "", c[0]).replace("\n", " ")
            note_ku = ""
            mm = re.match(r"(全[一ー]|賛多|継続|否決|承認)(.*)", N(ku))
            if not mm:
                print("  区分が読めない", label, c); continue
            kk, rest = mm.group(1).replace("ー", "一"), mm.group(2).strip()
            pdf = re.search(r'href="[^"]*/(\d+)\.pdf"', raw[0])
            no = re.sub(r"\s*\[PDF.*", "", c[1]); title = re.sub(r"\s*\[PDF.*", "", c[2]).strip()
            items.append({"section": section, "block": block, "kubun": kk, "kubun_rest": rest, "no": N(no).replace(" ", ""), "title": title.replace("　", "　"),
                          "pdf": pdf.group(1) if pdf else None, "defs": defs, "caption": capt})
    return label, items


def parse_pdf(path):
    with pdfplumber.open(path) as p:
        pg = p.pages[0]
        tabs = pg.find_tables()
        vt = rt = None
        for t in tabs:
            ex = t.extract()
            h = (ex[0][0] or "") if ex and ex[0] else ""
            if "番号" in h and "議案" in h: vt = (t, ex)
            elif h == "会派等": rt = (t, ex)
        if not vt or not rt:
            return None
        head = N((pg.extract_text() or "").split("\n")[0])
        ex = vt[1]
        ncol = len(ex[0]) - 4
        rost = []
        for r in rt[1][1:]:
            nm = N(r[0]); cnt = re.match(r"\d+", N(r[1])); names = [VS.sub("", N(x)) for x in re.sub(r"\s*\n\s*", "", r[2] or "").split("、") if N(x)]  # 異体字選択子（辻󠄀など）は外す。同じ名簿が会期内の資料ごとに別になるのを防ぐ
            rost.append({"group": nm, "count": int(cnt.group(0)) if cnt else None, "names": names})
        # 表と名簿のあいだの注記
        gap = pg.crop((0, vt[0].bbox[3], pg.width, rt[0].bbox[1])).extract_text() or ""
        gap = "\n".join(l for l in gap.split("\n") if l.strip() and "会派等所属議員" not in l and not set(l.strip()) <= set("-ー・. "))
        # 表の上の注記（令和8年第1回・第3回の「（注）○月○日…」。資料の文言のまま。▲▲は資料の記入漏れの形）
        above = pg.extract_text() or ""
        above = "\n".join(l.strip() for l in above.split("\n") if re.match(r"\s*（注）", l))  # 表の枠の中に入っている注記もある
        if above:
            gap = (above + "\n" + gap) if gap.strip() else above
        rows = {}
        for r in ex[1:]:
            no = re.sub(r"\s+", "", N(r[0] or "")).replace("第第", "第")  # 資料の番号欄に「第」が重なる行がある
            if not no: continue
            rows[no] = {"title": re.sub(r"\s+", "", N(r[1])), "date": re.sub(r"\s+", "", N(r[2])), "result": re.sub(r"\s+", "", N(r[3])), "cells": [re.sub(r"\s+", "", N(c)) for c in r[4:]]}
        # 表の罫線が途切れて、表の枠の下にはみ出した行（令和4年第4回の議第120号など）を、語の位置から読む
        extra_top = vt[0].bbox[3]
        gapw = [w for w in pg.extract_words() if extra_top - 1 <= w["top"] < rt[0].bbox[1] - 4]
        if gapw:
            xs = [c for c in vt[0].rows[0].cells if c]
            cols = [(c[0], c[2]) for c in xs]
            def col_of(w):
                cx = (w["x0"] + w["x1"]) / 2
                for i, (a, b) in enumerate(cols):
                    if a - 1 <= cx <= b + 1: return i
                return None
            for nw in [w for w in gapw if col_of(w) == 0 and re.search(r"\d+号", w["text"])]:
                band = [w for w in gapw if abs(w["top"] - nw["top"]) < 16 and w["top"] < nw["top"] + 16]
                grp = {}
                for w in sorted(band, key=lambda w: (round(w["top"]), w["x0"])):
                    i = col_of(w)
                    if i is not None: grp.setdefault(i, []).append(w["text"])
                no = re.sub(r"\s+", "", N("".join(grp.get(0, [])))).replace("第第", "第")
                if no and no not in rows and len(cols) == ncol + 4:
                    rows[no] = {"title": re.sub(r"\s+", "", N("".join(grp.get(1, [])))), "date": re.sub(r"\s+", "", N("".join(grp.get(2, [])))),
                                "result": re.sub(r"\s+", "", N("".join(grp.get(3, [])))), "cells": [re.sub(r"\s+", "", N("".join(grp.get(4 + k, [])))) for k in range(ncol)], "from_words": True}
            if any(r.get("from_words") for r in rows.values()):
                gap = "\n".join(l for l in gap.split("\n") if not re.search(r"\d+号|R\d|[〇○×]", l))
        return {"head": head, "roster": rost, "rows": rows, "note": N(gap), "ncol": ncol}


def main(d):
    d = Path(d)
    urls = {}
    for l in open(d / "fetch.log", encoding="utf-8"):
        m = re.match(r"OK (\S+) ", l)
        if m: urls[re.search(r"/(\d+)\.html", m.group(1)).group(1)] = m.group(1)
    pdfs = {}
    for f in glob.glob(str(d / "pdf/*.pdf")):
        r = parse_pdf(f)
        if r: pdfs[Path(f).stem] = r
    print("賛否内訳PDF", len(pdfs))
    sessions, problems = [], []
    for f in sorted(glob.glob(str(d / "html/*.html"))):
        pid = re.search(r"_(\d+)\.html", f).group(1)
        label, items = parse_html(f, urls.get(pid))
        if not label: problems.append(f"会期名が読めない {f}"); continue
        out, roster_used = [], {}
        for it in items:
            o = {"no": it["no"], "title": it["title"], "kubun": it["kubun"]}
            if it["section"]: o["section"] = it["section"]
            if it["block"]: o["block"] = it["block"]
            if it["kubun_rest"]: o["kubun_note"] = it["kubun_rest"]
            defn = it["defs"].get(it["kubun"])
            o["result_orig"] = defn
            if it["pdf"]:
                p = pdfs.get(it["pdf"])
                if not p:
                    problems.append(f"{label} {it['no']} PDF {it['pdf']} が賛否内訳の形でない"); out.append(o); continue
                r = p["rows"].get(it["no"])
                if not r:  # 番号の無い議案（継続案件など）は、PDFの番号欄が「―」。件名で引く
                    tt = re.sub(r"\s+", "", N(it["title"]))
                    hit = [v for k, v in p["rows"].items() if not re.search(r"\d", k) and re.sub(r"\s+", "", v["title"]) == tt]
                    r = hit[0] if len(hit) == 1 else None
                if not r:
                    problems.append(f"{label} {it['no']} 番号がPDF {it['pdf']} に無い"); out.append(o); continue
                if p["ncol"] != len(p["roster"]):
                    problems.append(f"{label} PDF {it['pdf']} 列数{p['ncol']}と名簿{len(p['roster'])}が合わない")
                o["result_orig"] = r["result"]; o["date"] = r["date"]
                votes = {}
                for g, c in zip(p["roster"], r["cells"]):
                    v = c.replace("〇", "○")
                    votes[g["group"]] = {"orig": c, "std": {"○": "賛成", "×": "反対", "棄権": "棄権"}.get(v)}
                    if not c: problems.append(f"{label} {it['no']} {g['group']} 空欄")
                o["votes"] = votes
                if p["note"]: o["note"] = p["note"]
                if re.sub(r"\s+", "", r["title"]) != re.sub(r"\s+", "", N(it["title"])):
                    o["title_pdf"] = r["title"]
                    o["note"] = (o.get("note", "") + "\n" if o.get("note") else "") + f"賛否内訳（PDF）の件名の表記：{r['title']}"
                roster_used[it["pdf"]] = p["roster"]
            out.append(o)
        # 会期の会派と所属議員（賛否内訳PDFのうち最後のもの。PDFごとに違えば全部記録）
        gm = []
        seen = set()
        for k, rost in roster_used.items():
            key = json.dumps(rost, ensure_ascii=False, sort_keys=True)
            if key not in seen: seen.add(key); gm.append(rost)
        pages = [pdfs[i["pdf"]] for i in items if i["pdf"] and i["pdf"] in pdfs]
        sessions.append({"label": label, "source": {"kind": "議決内容のページ＋賛否内訳PDF", "url": urls.get(pid), "fetched_at": "2026-11-28"},
                         "group_members": gm[-1] if gm else None, "group_members_variants": len(gm), "items": out})
    sessions.sort(key=lambda s: (ERA[s["label"][:2]] + (1 if s["label"][2] == "元" else int(re.match(r"\d+", s["label"][2:]).group(0))), int(re.search(r"第(\d+)回", s["label"]).group(1))))
    data = {"area_code": "210005", "council": "岐阜県議会", "schema": "giketsu-v0-draft", "granularity": "議案×会派（会派ごとの賛否。議員ごとの記録なし）",
            "roster_verified": False, "ocr": False,
            "vote_object": "議決結果（資料の凡例：○＝議決結果に賛成、×＝議決結果に反対）",
            "legend_note": "県議会の「議案等の議決内容」ページと、賛成多数の議案の賛否内訳（PDF）から。○：議決結果に賛成、×：議決結果に反対。全会一致の議案（区分「全一」）は会派ごとの記録なし。賛否内訳は会派ごと（無所属は1人ごと）で、会派内の議員ごとの賛否は資料に無い。",
            "sessions": sessions}
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    n = sum(len(s["items"]) for s in sessions)
    nv = sum(1 for s in sessions for i in s["items"] if "votes" in i)
    print(f"会期 {len(sessions)}・議案 {n}・会派別の賛否あり {nv}")
    print("\n".join(problems) or "合わない点なし")


if __name__ == "__main__":
    main(sys.argv[1])
