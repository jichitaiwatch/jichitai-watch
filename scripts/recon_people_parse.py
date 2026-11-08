# -*- coding: utf-8 -*-
"""外部AI（Grok / Composer）の people-NN-*.csv は列がずれる行があるため、列の位置ではなく中身の型で読み直す。

出力: poc/recon-20261025-tottori-shimane-kochi/parsed/people-{NN}-{grok|composer}.json（id をキーにした正規化レコード）
使い方: python scripts/recon_people_parse.py
"""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "_ai-out"
OUT = ROOT / "poc" / "recon-20261025-tottori-shimane-kochi" / "parsed"

RE_ISO = re.compile(r"^\d{4}[-/]\d{1,2}[-/]\d{1,2}$")
RE_KANA = re.compile(r"^[ぁ-ゟー・ ]+$")
RE_INT = re.compile(r"^\d{1,3}(,\d{3})*$|^\d+$")
RE_PCT = re.compile(r"^\d{1,3}(\.\d+)?%?$")
RE_PAGEDATE = re.compile(r"^(記載なし|(令和|平成)[\d０-９元]+年.*|\d{4}[年/-].*|R\d.*)$")
PARTIES = ("無所属", "自由民主党", "公明党", "日本共産党", "立憲民主党", "国民民主党", "日本維新の会", "参政党", "れいわ新選組", "社会民主党", "諸派")
ROLE_MAP = {"知事": "首長", "市長": "首長", "町長": "首長", "村長": "首長", "県議会議長": "議長", "県議会副議長": "副議長"}


def norm_date(s: str) -> str:
    y, m, d = re.split(r"[-/]", s)
    return f"{int(y):04d}-{int(m):02d}-{int(d):02d}"


def parse_row(row: list[str]) -> dict:
    r = [c.strip() for c in row]
    rec = {
        "id": r[0], "code": r[1], "org": r[2], "role_raw": r[3],
        "role": ROLE_MAP.get(r[3], r[3]), "name": r[4], "sei": "", "mei": "",
        "sei_yomi": "", "mei_yomi": "", "incumbent": "", "start_date": "", "start_url": "",
        "elect_date": "", "wins": "", "votes": "", "turnout": "", "electorate": "",
        "party": "", "uncontested": "", "term_end": "", "src_url": "", "page_date": "",
        "excerpt": "", "note": "", "ai": "",
    }
    rest = [c for c in r[5:] if c != ""]
    # 末尾の備考・抜き書き・ページの日付・出典URL（AI接頭辞だけのセルは捨てる）
    notes = []
    while rest and (rest[-1].startswith("担当AI") or len(notes) < 1 and False):
        notes.insert(0, rest.pop())
    # 備考が分割されている行（備考本文＋AI接頭辞）に備える
    tail_text = []
    # URL以降を末尾部とみなす（最後のURLの位置）
    last_url = max((i for i, c in enumerate(rest) if c.startswith("http")), default=-1)
    head = rest[: last_url + 1] if last_url >= 0 else rest
    tail = rest[last_url + 1 :] if last_url >= 0 else []
    # head の最後の URL は出典URL。それ以前は就任日_出典URL か 出典URL（議長行は両方同じことが多い）
    urls = [c for c in head if c.startswith("http")]
    nonurl = [c for c in head if not c.startswith("http")]
    # 末尾部に 出典URL が無い行（URLが head 内の就任日_出典URLだけ）もあるので、役職で振り分け
    if urls:
        rec["src_url"] = urls[-1]
        if len(urls) >= 2:
            rec["start_url"] = urls[0]
        elif rec["role"] in ("議長", "副議長"):
            rec["start_url"] = urls[0]
    # 型で分類（head の URL 以外）
    kana, kanji, dates, ints, pcts, yn, parties, texts = [], [], [], [], [], [], [], []
    for c in nonurl:
        if c in ("はい", "いいえ", "確認できず"):
            yn.append(c)
        elif RE_ISO.match(c):
            dates.append(norm_date(c))
        elif c in PARTIES or c.startswith("無所属"):
            parties.append(c)
        elif RE_KANA.match(c):
            kana.append(c)
        elif RE_INT.match(c) and len(c.replace(",", "")) <= 2:
            ints.append(c)
        elif RE_INT.match(c):
            ints.append(c)
        elif RE_PCT.match(c):
            pcts.append(c)
        elif c == "無投票":
            pcts.append(c)
        elif len(c) <= 6 and not re.search(r"[0-9]", c):
            kanji.append(c)
        else:
            texts.append(c)
    if len(kanji) >= 2:
        rec["sei"], rec["mei"] = kanji[0], kanji[1]
    if len(kana) == 2:
        rec["sei_yomi"], rec["mei_yomi"] = kana
    elif len(kana) == 1:
        rec["sei_yomi"] = ""  # 片方だけは位置が決められない → 後で抜き書きから確かめる
        rec["mei_yomi"] = ""
        rec["_kana_single"] = kana[0]
    if yn:
        rec["incumbent"] = yn[0]
        if len(yn) >= 2:
            rec["uncontested"] = yn[1]
    if parties:
        rec["party"] = parties[0]
    # 日付: 議長/副議長は就任日。首長は 選挙日→任期満了日 の順
    if rec["role"] in ("議長", "副議長"):
        if dates:
            rec["start_date"] = dates[0]
    else:
        if dates:
            rec["elect_date"] = dates[0]
        if len(dates) >= 2:
            rec["term_end"] = dates[-1]
    # 数値: 当選回数(1〜2桁)・得票数・当日有権者数 の順、投票率は小数/％
    small = [x for x in ints if len(x.replace(",", "")) <= 2]
    big = [x for x in ints if len(x.replace(",", "")) > 2]
    if small:
        rec["wins"] = small[0]
    if big:
        rec["votes"] = big[0].replace(",", "")
    if len(big) >= 2:
        rec["electorate"] = big[-1].replace(",", "")
    for p in pcts:
        if p == "無投票":
            rec["uncontested"] = "はい"
        else:
            rec["turnout"] = p.rstrip("%")
    # 末尾部: ページの日付・抜き書き・備考
    rest_text = texts + tail
    ai_idx = [i for i, c in enumerate(rest_text) if c.startswith("担当AI")]
    note_parts = []
    pagedate = ""
    excerpt_parts = []
    for c in rest_text:
        if c.startswith("担当AI"):
            note_parts.append(c)
        elif not pagedate and RE_PAGEDATE.match(c) and len(c) <= 20:
            pagedate = c
        else:
            excerpt_parts.append(c)
    for n in notes:
        note_parts.append(n)
    rec["page_date"] = pagedate
    # 抜き書きと備考は区別が付かない（Composer 31 の備考は抜き書きの次にあり）→ 全文を結合して保持
    rec["excerpt"] = " ／ ".join(excerpt_parts)
    rec["note"] = " ".join(note_parts)
    rec["ai"] = "Grok" if "担当AI：Grok" in rec["note"] else ("Composer" if "担当AI：Composer" in rec["note"] else "")
    return rec


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for pref in ("31", "32", "39"):
        for ai in ("grok", "composer"):
            p = SRC / f"people-{pref}-{ai}.csv"
            rows = list(csv.reader(open(p, encoding="utf-8-sig", newline="")))
            recs = [parse_row(r) for r in rows[1:] if r and r[0]]
            (OUT / f"people-{pref}-{ai}.json").write_text(json.dumps(recs, ensure_ascii=False, indent=1), encoding="utf-8")
            print(p.name, len(recs))


if __name__ == "__main__":
    main()
