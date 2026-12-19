#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""議員の現員・会派・出典URLを、各議会の公式サイトの名簿にそろえる（2026-12-16 運営者の指示）。

何をするか（data/gikai_assembly.json・gikai_council_23/24.json・gikai_teiin_23/24.json・pref_assembly.json）
1. 会派に「いつの人数か」（基準日、無ければ確認日）と出典URLを付ける。
   岐阜＝data/kaiha_meibo/gifu-20261129.json（2系統一致の名簿）、愛知・三重＝poc/recon-20261018-gikai-aichi-mie/ の確定CSV。
2. 現員と会派の合計が食い違っていた議会は、2026-12-16 に公式サイトを開いて読み直した値（下の ROSTER）に直す。
3. 現員に「いつの人数か」を付ける。公式の名簿で人数が分かる議会は名簿の日付、分からない議会は総務省の令和7年4月1日現在。
   岐阜で名簿の無い町の現員は令和5年の資料の値だったので、令和7年4月1日現在の値に直す。
4. 正副議長・議事録公開に出典URL（公式サイト）を付ける。
推定で埋めない（D-25）。実行は1回だけでよいが、何度実行しても同じ結果になる。
"""
from __future__ import annotations
import csv, io, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
CHECKED = "2026-12-16"
NONE = "会派に属さない議員"
SOUMU_PAGE = "https://www.soumu.go.jp/senkyo/senkyo_s/data/syozoku/index.html"

# 2026-12-16 に公式サイトで読み直した議会。(基準日 or None, 出典, 現員, 会派の一覧 or None＝今の一覧のまま)
ROSTER: dict[str, tuple[str | None, str, int, list[tuple[str, int]] | None]] = {
    "232017": ("2026-07-16", "https://www.city.toyohashi.lg.jp/8130.htm", 35, None),
    "232033": ("2026-12-01", "https://www.city.ichinomiya.aichi.jp/shigikai/1010234/1066764.html", 37,
               [("令和会", 20), ("新流会", 6), ("公明党 一宮市議団", 5), ("日本共産党一宮市議団", 2), ("自由民主党一宮市議会", 1), ("一風会", 1), ("一宮市民の会", 1), ("一宮市議会 参政党", 1)]),
    "232068": ("2026-05-30", "https://www.city.kasugai.lg.jp/shisei/shigikai/giinmeibo.html", 32, None),
    # 会派のページの日付は令和7年5月14日のままだが、中身はその後に変わっているので、確認日で示す
    "232092": (None, "http://www.city.hekinan.aichi.jp/GIKAI/councilor/group.php", 21,
               [("心政会", 8), ("みらい市民クラブ", 5), ("公明党", 2), ("翔政会", 2), (NONE, 4)]),
    "232106": ("2026-08-07", "https://www.city.kariya.lg.jp/shigikai/giin/meibo/1001344.html", 27,
               [("自民クラブ", 9), ("市民クラブ", 4), ("公明クラブ", 3), ("清風クラブ", 3), ("無所属議員の会", 2), ("日本共産党議員団", 1), ("にじいろの会", 1), ("参政党", 1), ("日本維新の会刈谷市議団", 1), ("会派を離脱中（議長・副議長）", 2)]),
    "232190": ("2026-10-05", "https://www.city.komaki.aichi.jp/material/files/group/60/R81005kaihabetumeibo.pdf", 25, None),
    "232203": ("2026-09-30", "https://www.city.inazawa.aichi.jp/0000003627.html", 24, None),
    "232254": ("2026-08-26", "https://www.city.chiryu.aichi.jp/soshiki/gikai/giji/gyomu/9/16723.html", 20, None),
    "232271": ("2026-05-22", "https://www.city.takahama.lg.jp/site/gikai/26376.html", 13, None),
    "232327": ("2026-05-12", "https://www.city.aisai.lg.jp/0000018230.html", 18, None),
    "232378": ("2026-05-29", "https://www.city.ama.aichi.jp/gikai/1003923.html", 21, None),
    "232386": ("2026-11-12", "https://www.city.nagakute.lg.jp/soshiki/gikai/gijika/1/1/1502.html", 15, None),
    "234478": ("2026-04-17", "https://www.town.taketoyo.lg.jp/gikai/1002800/1002820.html", 16, None),
    "242012": ("2026-11-24", "https://www.gikai.city.tsu.mie.jp/htm/shoukai.htm", 30, None),
    "242039": ("2026-12-07", "https://www.city.ise.mie.jp/gikai/giin/1005266.html", 24,
               [("未来創成", 7), ("勢風会", 5), ("政友会", 4), ("ネクスト", 3), ("公明党", 2), ("市民の声", 1), ("みらいをつくる会", 1), ("日本共産党", 1)]),
    "242047": ("2026-08-17", "https://www.city.matsusaka.mie.jp/uploaded/attachment/106770.pdf", 24, None),
    "242055": ("2026-12-07", "https://www.city.kuwana.lg.jp/gikai/giinjouhou/kaihameibo.html", 24,
               [("結", 6), ("絆", 4), ("フォーラム新桑名", 3), ("公明党桑名市議員団", 2), ("未来", 2), ("葵の会", 2), ("市民の声 桑名", 2), (NONE, 3)]),
    "242071": ("2026-11-16", "https://www.city.suzuka.lg.jp/gikai/1007639/1007640.html", 25,
               [("新緑風会", 7), ("自由民主党鈴鹿市議団", 5), ("市民の声", 5), ("公明党", 3), ("諸派（鈴和）", 2), ("諸派（日本共産党）", 2), (NONE, 1)]),
    "242080": ("2026-04-30", "https://www.city.nabari.lg.jp/s077/150/100/060/R8kaihameibo2.pdf", 18, None),
    "242152": ("2026-12-04", "https://www.city.shima.mie.jp/shimashigikai/5296.html", 16, None),
    "242161": ("2026-11-13", "https://www.city.iga.lg.jp/0000000111.html", 21,
               [("風と大地", 2), ("きみと伊賀", 2), ("草の根運動いが市議会議員団", 3), ("公明党", 3), ("市民の風", 2), ("新政会", 3), ("故郷伊賀", 2), (NONE, 4)]),
}

# 公式サイトで交代を確かめた正副議長（(氏名, 就任日 or None, 出典)。就任日の記載が無いものは None）
CHAIRS: dict[str, dict[str, tuple[str, str | None, str]]] = {
    "242039": {"議長": ("𠮷岡 勝裕", None, "https://www.city.ise.mie.jp/gikai/giin/1005266.html"),
               "副議長": ("中村 功", None, "https://www.city.ise.mie.jp/gikai/giin/1005266.html")},
    "242055": {"議長": ("松田 正美", "2026-12-07", "https://www.city.kuwana.lg.jp/gikai/giinjouhou/aisatsu.html"),
               "副議長": ("水谷 憲治", None, "https://www.city.kuwana.lg.jp/gikai/giinjouhou/giinmeibo.html")},
    "242152": {"議長": ("濱口 卓", "2025-11-04", "https://www.city.shima.mie.jp/shimashigikai/5296.html"),
               "副議長": ("井上 幹夫", "2026-11-02", "https://www.city.shima.mie.jp/shimashigikai/5296.html")},
    "242161": {"議長": ("桃井 弘子", "2026-11-13", "https://www.city.iga.lg.jp/0000009040.html"),
               "副議長": ("北山 太加視", "2026-11-13", "https://www.city.iga.lg.jp/0000009040.html")},
}

PREF = {
    "21": ("2026-05-01", "https://www.pref.gifu.lg.jp/site/gikai/13308.html", 45, None),
    "23": ("2026-11-09", "https://www.pref.aichi.jp/site/gikai/giin-kaiha.html", 97,
           "自由民主党愛知県議員団:53;あいち民主県議団:26;公明党愛知県議員団:4;減税日本愛知県議員団:4;無所属（県政自民クラブ）:1;無所属（日本共産党愛知県議会議員団）:1;無所属:8（令和8年11月9日更新・欠員5）"),
    "24": ("2026-11-16", "https://www.pref.mie.lg.jp/KENGIKAI/89263000001_00001.htm", 47,
           "新政みえ:18;自由民主党:16;自民党県議団:5;草莽:3;公明党:2;日本共産党:1;参政党:1;無所属:1（令和8年11月16日現在・欠員1）"),
}


def parse_date(s: str | None) -> str | None:
    if not s:
        return None
    s = s.translate(str.maketrans("０１２３４５６７８９", "0123456789"))
    m = re.search(r"令和\s*(\d+|元)年\s*(\d+)月\s*(\d+)日", s)
    if m:
        y = 1 if m[1] == "元" else int(m[1])
        return f"{2018 + y}-{int(m[2]):02d}-{int(m[3]):02d}"
    m = re.search(r"(20\d\d)年\s*(\d+)月\s*(\d+)日", s)
    return f"{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}" if m else None


def load(name: str):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def save(name: str, obj) -> None:
    p = DATA / name
    raw = p.read_bytes()
    text = json.dumps(obj, ensure_ascii=False, indent=2)
    if raw.endswith(b"\n"):
        text += "\n"
    if b"\r\n" in raw:
        text = text.replace("\n", "\r\n")
    with io.open(p, "w", encoding="utf-8", newline="") as fh:
        fh.write(text)


def when(d: str | None, checked: str, url: str) -> dict:
    return {"日付": d, "種別": "時点", "出典": url} if d else {"日付": checked, "種別": "確認", "出典": url}


def total(k: dict) -> int:
    return sum(e["人数"] for e in (k.get("会派一覧") or []))


def first_url(u) -> str | None:
    for x in (u if isinstance(u, list) else [u]):
        if isinstance(x, str) and x.startswith("http"):
            return x
    return None


def soumu_r7(pref: str) -> dict[str, tuple[int, int]]:
    """総務省の令和7年4月1日現在の（条例定数, 現員）。"""
    out = {}
    for l in (ROOT / "poc/recon-20260828/3-2/001062130_giin_teisuu_r7.txt").read_text(encoding="utf-8").split("\n"):
        m = re.match(rf"\s*{pref}\s+(\S+?[市町村])\s+(\d+)\s+(\d+)\s", l)
        if m:
            out[m[1]] = (int(m[2]), int(m[3]))
    return out


def apply_chairs(r: dict) -> None:
    c = CHAIRS.get(r["area_code"])
    if not c:
        return
    q = r["正副議長"]
    for role in ("議長", "副議長"):
        name, since, url = c[role]
        q[f"{role}氏名"], q[f"{role}就任日"], q[f"{role}就任日_出典"] = name, since, url
    q["就任日_基準日"] = CHECKED
    q["出典"] = c["議長"][2]


def put_roster(r: dict, code: str, k: dict) -> tuple[int, dict]:
    d, url, genin, lst = ROSTER[code]
    if lst:
        k["会派一覧"] = [{"会派名": n, "人数": c} for n, c in lst]
    k["時点"] = when(d, CHECKED, url)
    assert total(k) == genin, (code, total(k), genin)
    return genin, when(d, CHECKED, url)


def gifu() -> None:
    j = load("gikai_assembly.json")
    meibo = {s["area_code"]: s for s in load("kaiha_meibo/gifu-20261129.json")["snapshots"]}
    led: dict[tuple[str, str], str] = {}
    for f in ("ledger-batch2.csv", "ledger-batch2-redo32.csv"):
        for x in csv.DictReader(open(ROOT / "poc/recon-20260828-b2" / f, encoding="utf-8-sig")):
            if x["source_page"].startswith("http"):
                led[(x["団体コード"], x["項目ID"])] = x["source_page"]
    r7 = soumu_r7("岐阜県")
    for r in j["data"]:
        code, name = r["area_code"], r["市区町村名"]
        c5 = code[:5]
        k, q, g = r["会派"], r["正副議長"], r["議事録公開"]
        s = meibo.get(code)
        before = (r["現員数"], json.dumps(k.get("会派一覧"), ensure_ascii=False))
        if s and s["status"] == "有" and s["groups"]:
            d = parse_date((s.get("as_of") or [None])[0])
            url = s["sources"][0]
            n = sum(len(x["members"]) for x in s["groups"])
            if k["status"] != "無":  # 「会派はありません」と公式に書いている議会（飛騨市）は「無」のまま
                new = [(NONE if x["group"] in ("―", "無", "会派に属さない") else x["group"], len(x["members"])) for x in s["groups"]]
                old = [(e["会派名"], e["人数"]) for e in (k.get("会派一覧") or [])]
                if sorted(new) != sorted(old):
                    k["会派一覧"] = [{"会派名": a, "人数": b} for a, b in new]
                k["status"] = "有"
                k.pop("参考メモ", None)
                k["時点"] = when(d, s["confirmed_at"], url)
            if not d or d >= "2025-04-01":  # 総務省の令和7年4月1日現在より古い名簿は、現員には使わない
                r["現員数"], r["現員_時点"] = n, when(d, s["confirmed_at"], url)
        if "時点" not in k:
            u = led.get((c5, "3-2"))
            k["時点"] = when(None, "2026-08-29", u) if u else None
        if "現員_時点" not in r:
            teisu, genin = r7[name]
            assert teisu == r["議員定数"], (name, teisu)
            r["現員数"], r["現員_時点"] = genin, when("2025-04-01", "", SOUMU_PAGE)
        q["出典"] = q.get("議長就任日_出典") or led.get((c5, "3-1"))
        g["出典"] = first_url(g.get("url")) or led.get((c5, "3-4"))
        after = (r["現員数"], json.dumps(k.get("会派一覧"), ensure_ascii=False))
        if before != after:
            log = r.setdefault("data_correction_log", [])
            line = f"2026-12-16 現員・会派を公式の名簿（または総務省の令和7年4月1日現在）に合わせて直した。直す前の現員は{before[0]}人。詳細＝scripts/refresh_giin_kaiha_20261216.py"
            if not any(isinstance(x, str) and x.startswith("2026-12-16") for x in log):
                log.append(line)
            print("岐阜", name, before[0], "→", r["現員数"], "" if before[1] == after[1] else "会派も更新")
    j["updated"] = CHECKED
    save("gikai_assembly.json", j)


def aichi_mie(p: str) -> None:
    cj, tj = load(f"gikai_council_{p}.json"), load(f"gikai_teiin_{p}.json")
    teiin = {r["area_code"]: r for r in tj["data"]}
    src = {}
    for f in sorted((ROOT / "poc/recon-20261018-gikai-aichi-mie").glob("*final.csv")):
        for x in csv.DictReader(open(f, encoding="utf-8-sig")):
            src[x["area_code"]] = x
    for r in cj["data"]:
        code = r["area_code"]
        x, t, k = src[code], teiin[code], r["会派"]
        r["正副議長"]["出典"] = x["正副議長_出典URL"] or r["正副議長"].get("議長就任日_出典")
        apply_chairs(r)
        if r["議事録公開"]:
            r["議事録公開"]["出典"] = first_url(r["議事録公開"].get("url"))
        before = t["現員数"]
        if code in ROSTER:
            t["現員数"], t["現員_時点"] = put_roster(r, code, k)
        else:
            url = x["会派_出典URL"]
            k["時点"] = when(parse_date(x["会派_基準日"]), "2026-10-18", url) if url.startswith("http") else None
            if k["status"] == "有" and total(k) == t["現員数"] and k["時点"] and k["時点"]["日付"] >= "2025-04-01":
                t["現員_時点"] = dict(k["時点"])
            else:
                t["現員_時点"] = when("2025-04-01", "", SOUMU_PAGE)
                if k["status"] == "有":
                    print("※合計が違うまま", p, r["市区町村名"], t["現員数"], total(k))
        assert t["現員数"] <= t["議員定数"], code
        if before != t["現員数"]:
            print(p, r["市区町村名"], before, "→", t["現員数"])
    note = "2026-12-16：現員と会派の合計が違っていた議会を公式サイトで読み直し、現員・会派に「いつの人数か」と出典URLを付けた（scripts/refresh_giin_kaiha_20261216.py）。"
    for d in (cj, tj):
        if note not in d["notes"]:
            d["notes"].append(note)
        d["updated"] = CHECKED
    save(f"gikai_council_{p}.json", cj)
    save(f"gikai_teiin_{p}.json", tj)


def pref() -> None:
    j = load("pref_assembly.json")
    for r in j["data"]:
        if r["pref_code"] not in PREF:
            continue
        d, url, genin, kaiha = PREF[r["pref_code"]]
        if kaiha:
            r["会派"]["会派一覧_grok"] = kaiha
            r["会派"]["出典_grok"] = url
        n = sum(int(x) for x in re.findall(r":(\d+)", r["会派"]["会派一覧_grok"]))
        assert n == genin, (r["pref_name"], n)
        print(r["pref_name"], r["現員数"], "→", genin)
        r["現員数"] = genin
        r["現員_時点"] = when(d, "", url)
        r["会派"]["時点"] = when(d, "", url)
    s = j["sources"][0]
    s["source_page_url"] = "https://www.soumu.go.jp/main_sosiki/jichi_gyousei/bunken/geppou62_00003.html"
    save("pref_assembly.json", j)


if __name__ == "__main__":
    gifu()
    aichi_mie("23")
    aichi_mie("24")
    pref()
