# -*- coding: utf-8 -*-
"""鳥取31・島根32・高知39 の首長の注記（_note）の英訳を i18n/data-text-en.json の chief_note に足す（日英同時。冪等）。

キーは data/m2_1_chief_NN.json の _note の原文（団体名で引く）。英訳は原文の URL をそのまま入れる。
使い方: python3 scripts/add_chief_note_en_tsk.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
T = ROOT / "i18n" / "data-text-en.json"
TL = "https://www.pref.tottori.lg.jp/12519.htm"
TT = "https://www.pref.tottori.lg.jp/291571.htm"
KO = "https://www.pref.kochi.lg.jp/doc/sityouson-senkyoteisu/"
TOT_LIST = f"the Tottori Prefectural Election Administration Commission's list of municipal mayors ({TL}, as of 19 October 2026)"
TOT_TABLE = f"the same prefecture's table ({TT}) of times elected and turnout"
KOCHI = f"the Kochi Prefectural Election Administration Commission's \"Expiry of terms of office of members of municipal assemblies and heads\" (2025 and 2026 editions, {KO})"
SENKYO = "Senkyo.com (press report)"
SINSO = "the Japan Research Institute for Local Government"

EN = {
    "鳥取市": f"Held on 29 March 2026 (incumbent, fourth term). The election date is from {TOT_LIST}; turnout and times elected (4) are from {TOT_TABLE}. The 27,467 votes received and the independent affiliation are from NHK's report. The number of registered voters on election day could not be read from official sources or press reports, so it is left blank (the absolute vote share is not calculated either).",
    "倉吉市": f"Held on 29 March 2026 (incumbent, re-elected). Votes received, turnout, registered voters on election day and affiliation are from the city's count results (https://www.city.kurayoshi.lg.jp/12507.htm); Senkyo.com gives the same values. The name is written 「広田」 in both the prefecture's list and the city's count results. Times elected (2) is from {TOT_TABLE}.",
    "岩美町": f"Re-elected without a contest. The election date R7.11.25 in the prefecture's list is the official notice date; the scheduled voting day was 30 November 2025 (NHK, Nihonkai Shimbun). Times elected (2) is from {TOT_TABLE}. Affiliation is from the Nihonkai Shimbun (press report).",
    "若桜町": f"Re-elected without a contest. The election date R8.2.3 in the prefecture's list is the official notice date; the scheduled voting day was 8 February 2026 (Nihonkai Shimbun). Times elected (2) is from {TOT_TABLE}. Affiliation is from the Nihonkai Shimbun (press report).",
    "八頭町": f"Held on 26 April 2026. A newcomer was elected. The election date is from {TOT_LIST}; turnout (60.33) and times elected (1) are from {TOT_TABLE}. The 4,933 votes received and the independent affiliation are from NHK and Nihonkai Shimbun reports. The number of registered voters on election day could not be read, so it is left blank.",
    "三朝町": f"Held on 26 October 2025 (incumbent, third term). The election date is from {TOT_LIST}; turnout (70.48) and times elected (3) are from {TOT_TABLE}. Votes received (1,958), registered voters on election day (4,871) and the independent affiliation are from {SENKYO}.",
    "湯梨浜町": f"Elected without a contest for the sixth time. The town's announcement (https://www.yurihama.jp/soshiki/18/28678.html) states that the Yurihama mayoral election scheduled for 13 September was uncontested, and gives the independent affiliation. Times elected (6) is from NHK's report (the same prefecture's table ({TT}) of times elected and turnout agrees).",
    "琴浦町": f"Held on 25 January 2026 (incumbent, re-elected). Turnout (62.59) is from {TOT_TABLE}; votes received (3,899), registered voters on election day (12,998) and the independent affiliation are from {SENKYO}. Times elected (2) is from {TOT_TABLE}.",
    "北栄町": f"Re-elected without a contest (Sanin Chuo Shimpo: no one other than the incumbent, 手嶋俊樹, independent, first term, filed candidacy, so he was re-elected uncontested). The election date is from {TOT_LIST}. Times elected (2) is from the press report that an incumbent in his first term was re-elected.",
    "日野町": "Elected for the first time without a contest (newcomer). The election date R8.2.3 in the prefecture's list is the official notice date; the scheduled voting day was 8 February 2026 (Sanin Chuo Shimpo, NHK). Affiliation is from the Sanin Chuo Shimpo (press report).",
    "浜田市": f"Held on 19 October 2025. A newcomer was elected. Votes received, turnout and registered voters on election day are from the city's count results (https://www.city.hamada.shimane.jp/www/contents/1762300174327/index.html). The kanji and reading of the name are from the mayor's profile. Affiliation and times elected (1, newcomer) are from {SENKYO}.",
    "大田市": f"Held on 19 October 2025 (incumbent, third term). Votes received, turnout and registered voters on election day are from the city's count results (https://www.city.oda.lg.jp/update_info/10264). Times elected (3) is from the mayor's page, which says \"third term\". Affiliation is from {SENKYO}.",
    "美郷町": f"Held on 25 October 2026. A newcomer defeated the incumbent (Takashi Kado), who was seeking a third term, and was elected for the first time (headlines of the Chugoku Shimbun and the Sanin Chuo Shimpo; the article texts could not be retrieved). The kanji of the name is from both newspapers; the reading (Koya Seko), the independent affiliation and the newcomer status are from {SENKYO}. Votes received, turnout and registered voters on election day could not be read, so they are left blank.",
    "江津市": f"Re-elected without a contest (second consecutive term). The city's count page (https://www.city.gotsu.lg.jp/soshiki/27/23754.html) states that the election was uncontested. The scheduled voting day, 31 May 2026, and the independent affiliation are from {SENKYO}; times elected (2) is from NHK's report.",
    "奥出雲町": f"Re-elected without a contest. The Sanin Chuo Shimpo (https://www.sanin-chuo.co.jp/articles/-/1071693) reports an uncontested re-election with the official notice on 1 September 2026; the scheduled voting day, 6 September 2026, and the independent affiliation are from {SENKYO}. Times elected (2) is from the press report that an incumbent in his first term was re-elected.",
    "津和野町": f"Held on 19 October 2025 (incumbent, fifth term). Votes received (2,837), independent affiliation and the fifth win are from NHK; turnout (72.42) is from the Sanin Chuo Shimpo; registered voters on election day (5,540) are from {SENKYO} (the 5,540 that Composer, one of the external AIs, had recorded as votes received was the number of registered voters). The town's official count page has not been confirmed.",
    "吉賀町": f"Elected without a contest for the third time (NHK). The official notice date was 14 October 2025 and the scheduled voting day was 19 October 2025 ({SENKYO}). The independent affiliation is from {SENKYO}. Composer's statement that the election was contested was wrong.",
    "海士町": f"Elected without a contest for the third time (Sanin Chuo Shimpo; official notice on 12 May 2026). The scheduled voting day, 17 May 2026, and the independent affiliation are from {SENKYO}.",
    "安芸市": f"Elected for the first time without a contest (newcomer). The city's announcement (https://www.city.aki.kochi.jp/life/dtl.php?hdnKey=3768) states \"uncontested\" and \"the election meeting on 24 August\"; the election date R7.8.24 is in {KOCHI}. Affiliation is from the candidate list in the city's announcement.",
    "南国市": f"Elected without a contest for the third time. The election date R7.7.20 and the absence of a vote are from {KOCHI}. The independent affiliation and the third term are from a Mainichi Shimbun report (https://mainichi.jp/articles/20250715/ddl/k39/010/120000c).",
    "土佐清水市": f"A mayoral election caused by the previous mayor's resignation. A newcomer was elected without a contest (official notice on 11 January 2026). The election date, the absence of a vote, the independent affiliation and the newcomer status are from {SENKYO}. The city's official page (https://www.city.tosashimizu.kochi.jp/kurashi/section/sityou/) lists him as mayor. Times elected (1) follows from being a newcomer.",
    "香南市": f"Re-elected without a contest. The election date R8.1.25 and the absence of a vote are from {KOCHI}. The independent affiliation and the re-election are from a Senkyo.com article (press report).",
    "香美市": f"Held on 29 March 2026 (incumbent, re-elected). The election date R8.3.29 and turnout (51.19) are from {KOCHI}. Votes received (5,824), registered voters on election day (20,501) and the independent affiliation are from {SENKYO}; NHK's report gives the same number of votes and the second win.",
    "奈半利町": f"Re-elected without a contest. The election date R8.6.21 is from {KOCHI}; the absence of a vote, the independent affiliation and incumbent status are from {SENKYO}. Times elected (3) is the previous value of 2 from {SINSO} plus 1 (the press reports do not state the number).",
    "馬路村": f"Re-elected without a contest. The election date R8.4.12 and the absence of a vote are from {KOCHI}; the independent affiliation and incumbent status are from {SENKYO}. Times elected (3) is the previous value of 2 from {SINSO} plus 1 (the press reports do not state the number).",
    "本山町": f"Held on 30 November 2025 (incumbent, re-elected). The election date is from {KOCHI}. Votes received (1,319), turnout (57.68), registered voters on election day (2,689) and the independent affiliation are from {SENKYO}. Times elected (2) is the previous value of 1 from {SINSO} plus 1.",
    "仁淀川町": f"Held on 10 August 2025. A newcomer defeated the incumbent by 16 votes. Votes received (1,478), turnout (75.34) and registered voters on election day (3,937) are from the town's count results (https://www.town.niyodogawa.lg.jp/life/life_dtl.php?hdnKey=3175). The independent affiliation and newcomer status are from {SENKYO}.",
    "中土佐町": f"Re-elected without a contest. The election date R8.1.25 and the absence of a vote are from {KOCHI}; the independent affiliation and incumbent status are from {SENKYO}. Times elected (6) is the previous value of 5 from {SINSO} plus 1.",
    "佐川町": f"Uncontested. The election date R7.10.5 and the absence of a vote are from {KOCHI}. There was one candidate ({SENKYO}). The winner is 片岡雄司, the incumbent according to the Kochi Prefecture list of municipal mayors and similar sources. Affiliation could not be read, so it is left blank. Times elected (2) is the previous value of 1 from {SINSO} plus 1.",
    "越知町": f"Held on 19 April 2026 (incumbent, fourth term). Turnout (70.20) is from {KOCHI}. Votes received (1,645.088; the decimals come from proportionally divided votes) and registered voters on election day (4,134) are from the town's count results (https://www.town.ochi.kochi.jp/soumu/835) and {SENKYO}. The independent affiliation is from {SENKYO}. Times elected (4) is the previous value of 3 from {SINSO} plus 1.",
    "梼原町": f"Held on 7 December 2025. A newcomer was elected. The election date R7.12.7 is from {KOCHI}. Votes received (1,177), turnout (81.25), registered voters on election day (2,614), the independent affiliation and newcomer status are from {SENKYO}.",
    "四万十町": f"Held on 12 April 2026. A newcomer was elected. The election date R8.4.12 and turnout (65.25) are from {KOCHI}. Votes received (5,206), registered voters on election day (12,650) and the independent affiliation are from {SENKYO}; a Sansan TV report gives the same.",
    "三原村": f"Held on 14 December 2025. A newcomer won by a margin of 501 votes (press report: 508 to 501). Votes received, turnout, the independent affiliation and newcomer status are from a {SENKYO} article (that site carries a note that the article was generated by AI and may contain errors, and the election date is blank in the Kochi Prefectural Election Administration Commission's expiry-of-terms list, so this is not confirmed from official sources). The number of registered voters on election day could not be read, so it is left blank.",
}


def main() -> None:
    t = json.load(open(T, encoding="utf-8"))
    added = 0
    for p in ("31", "32", "39"):
        for r in json.load(open(ROOT / "data" / f"m2_1_chief_{p}.json", encoding="utf-8"))["data"]:
            n = r.get("_note")
            if n and n not in t["chief_note"]:
                en = EN.get(r["市区町村名"])
                if en is None:
                    raise SystemExit(f"英訳が無い: {r['市区町村名']}")
                t["chief_note"][n] = en
                added += 1
    with open(T, "w", encoding="utf-8") as f:
        json.dump(t, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("追加", added)


main()
