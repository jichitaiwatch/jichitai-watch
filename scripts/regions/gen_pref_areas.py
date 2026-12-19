"""県ページの地域区分（data/pref_areas.json）を作る。

2026-12-14 運営者裁定（docs/launch-backlog.md L-19）：県ページの市町村は地域で分け、区分内の並びは団体コード順。
区分は県の公式区分を確認したうえで、住民の感覚を優先した「全国地域区分ルール（4原則）」で決める。
  原則①：1県 3〜7区分、1区分 4〜15自治体（目安）。原則③：区分名に「方位・代表都市」の補足を添える。
所属は下の AREAS に市町村名で書き、自治体マスタ（data/municipality_master*.json）で団体コードに直す。
県内の全市町村がちょうど1つの区分に入っていないと止まる（漏れ・重複なし）。区（政令指定都市の区）は対象外。

使い方：python -I scripts/regions/gen_pref_areas.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# 各県：出典（確認した公式ページ）と区分（id, 日本語名, 英語名, 補足ja, 補足en, 市町村名）
AREAS = {
    "21": {
        "source": "岐阜県の5圏域（岐阜・西濃・中濃・東濃・飛騨）。岐阜県公式サイト（市町村課ほか）で圏域ごとの市・郡を確認（2026-12-14）",
        "source_url": "https://pref.gifu.lg.jp/kurashi/shichoson/shichoson-gyosei/11108/index_21441.html",
        "areas": [
            ("gifu", "岐阜地域", "Gifu area", "県の中南部・岐阜市の周辺", "south-central, around Gifu City",
             ["岐阜市", "羽島市", "各務原市", "山県市", "瑞穂市", "本巣市", "岐南町", "笠松町", "北方町"]),
            ("seino", "西濃", "Seino", "県の南西部・大垣市の周辺", "southwest, around Ogaki City",
             ["大垣市", "海津市", "養老町", "垂井町", "関ケ原町", "神戸町", "輪之内町", "安八町", "揖斐川町", "大野町", "池田町"]),
            ("chuno", "中濃", "Chuno", "県の中部・関市と美濃加茂市の周辺", "central, around Seki and Minokamo",
             ["関市", "美濃市", "美濃加茂市", "可児市", "郡上市", "坂祝町", "富加町", "川辺町", "七宗町", "八百津町", "白川町", "東白川村", "御嵩町"]),
            ("tono", "東濃", "Tono", "県の南東部・多治見市と中津川市の周辺", "southeast, around Tajimi and Nakatsugawa",
             ["多治見市", "中津川市", "瑞浪市", "恵那市", "土岐市"]),
            ("hida", "飛騨", "Hida", "県の北部・高山市の周辺", "north, around Takayama City",
             ["高山市", "飛騨市", "下呂市", "白川村"]),
        ],
    },
    "23": {
        "source": "愛知県の地域区分（名古屋・尾張・海部・知多・西三河・東三河）。愛知県の災害関連情報ポータルサイト「市町村の情報」の6区分（2026-12-14 確認）",
        "source_url": "http://www.pref.aichi.jp/site/aichisaigai-portal/aichisaigai-portal-sityouson.html",
        "areas": [
            ("nagoya", "名古屋市", "Nagoya City", "県の西部・政令指定都市", "west, designated city",
             ["名古屋市"]),
            ("owari", "尾張", "Owari", "県の北西部・一宮市と春日井市の周辺", "northwest, around Ichinomiya and Kasugai",
             ["一宮市", "瀬戸市", "春日井市", "犬山市", "江南市", "小牧市", "稲沢市", "尾張旭市", "岩倉市", "豊明市", "日進市", "清須市", "北名古屋市", "長久手市", "東郷町", "豊山町", "大口町", "扶桑町"]),
            ("ama", "海部", "Ama", "県の西端・津島市と愛西市の周辺", "far west, around Tsushima and Aisai",
             ["津島市", "愛西市", "弥富市", "あま市", "大治町", "蟹江町", "飛島村"]),
            ("chita", "知多", "Chita", "知多半島・半田市の周辺", "Chita Peninsula, around Handa City",
             ["半田市", "常滑市", "東海市", "大府市", "知多市", "阿久比町", "東浦町", "南知多町", "美浜町", "武豊町"]),
            ("nishimikawa", "西三河", "Nishi-Mikawa", "県の中部・岡崎市と豊田市の周辺", "central, around Okazaki and Toyota",
             ["岡崎市", "碧南市", "刈谷市", "豊田市", "安城市", "西尾市", "知立市", "高浜市", "みよし市", "幸田町"]),
            ("higashimikawa", "東三河", "Higashi-Mikawa", "県の東部・豊橋市の周辺", "east, around Toyohashi City",
             ["豊橋市", "豊川市", "蒲郡市", "新城市", "田原市", "設楽町", "東栄町", "豊根村"]),
        ],
    },
    "24": {
        "source": "三重県の5圏域（北勢・中南勢・伊勢志摩・伊賀・東紀州）。三重県の都市計画区域マスタープランの圏域と三重県人口ビジョンの地域区分（2026-12-14 確認）。統計の「中勢」（津市のみ）と「南勢」は原則①（1区分4自治体以上）に合わせ、県の圏域どおり中南勢にまとめた",
        "source_url": "https://www.pref.mie.lg.jp/TOSHIKI/HP/17409018251.htm",
        "areas": [
            ("hokusei", "北勢", "Hokusei", "県の北部・四日市市と鈴鹿市の周辺", "north, around Yokkaichi and Suzuka",
             ["四日市市", "桑名市", "鈴鹿市", "亀山市", "いなべ市", "木曽岬町", "東員町", "菰野町", "朝日町", "川越町"]),
            ("chunansei", "中南勢", "Chunansei", "県の中部・津市と松阪市の周辺", "central, around Tsu and Matsusaka",
             ["津市", "松阪市", "多気町", "明和町", "大台町"]),
            ("iseshima", "伊勢志摩", "Ise-Shima", "県の南東部・伊勢市の周辺", "southeast, around Ise City",
             ["伊勢市", "鳥羽市", "志摩市", "玉城町", "度会町", "大紀町", "南伊勢町"]),
            ("iga", "伊賀", "Iga", "県の西部・伊賀市と名張市", "west, Iga and Nabari",
             ["伊賀市", "名張市"]),
            ("higashikishu", "東紀州", "Higashi-Kishu", "県の南部・尾鷲市と熊野市の周辺", "south, around Owase and Kumano",
             ["尾鷲市", "熊野市", "紀北町", "御浜町", "紀宝町"]),
        ],
    },
}


def master(code: str) -> list[dict]:
    path = ROOT / "data" / ("municipality_master.json" if code == "21" else f"municipality_master_{code}.json")
    rows = json.loads(path.read_text(encoding="utf-8"))["data"]
    return [r for r in rows if r["area_code"][:2] == code and r.get("status", "active") == "active"
            and r.get("kind") != "ward" and not r["area_code"].endswith("0000") and r["area_code"][2:5] != "000"]


def main() -> int:
    out = {"generated_by": "scripts/regions/gen_pref_areas.py", "decided": "2026-12-14 運営者裁定（docs/launch-backlog.md L-19）", "prefectures": {}}
    for code, spec in AREAS.items():
        rows = master(code)
        by_name = {}
        for r in rows:
            by_name.setdefault(r["city_name"], []).append(r["area_code"])
        used = set()
        areas = []
        for aid, ja, en, sub_ja, sub_en, names in spec["areas"]:
            codes = []
            for n in names:
                c = by_name.get(n)
                if not c or len(c) != 1:
                    print(f"[止] {code} {n}：マスタで1件に決まらない {c}", file=sys.stderr)
                    return 1
                if c[0] in used:
                    print(f"[止] {code} {n}：2つの区分に入っている", file=sys.stderr)
                    return 1
                used.add(c[0])
                codes.append(c[0])
            areas.append({"id": aid, "name": {"ja": ja, "en": en}, "sub": {"ja": sub_ja, "en": sub_en}, "area_codes": sorted(codes)})
        # 区を除いた全市町村が入っているか
        cities = {r["area_code"] for r in rows}
        missing = sorted(cities - used)
        if missing:
            print(f"[止] {code} 区分に入っていない：{[(m, [k for k, v in by_name.items() if m in v]) for m in missing]}", file=sys.stderr)
            return 1
        out["prefectures"][code] = {"source": spec["source"], "source_url": spec["source_url"], "areas": areas}
        print(code, [(a["name"]["ja"], len(a["area_codes"])) for a in areas], "計", len(used))
    (ROOT / "data" / "pref_areas.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
