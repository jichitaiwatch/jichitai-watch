"""岐阜県議会の「議案等の議決内容」ページと、賛成多数の議案の「賛否内訳」PDFを集める（人のPCで実行。2026-11-28）。

県議会の本会議の情報（年ごとのページ）から、リンク文言に「議決」を含むページを辿って保存する（年ページ→定例会ページ→議決内容ページの深さ2まで）。
議決内容ページの表で「賛多」「賛成多数」を含む行にある PDF（賛否内訳）を保存する。議案そのもの（大きな PDF）は保存しない。
保存先：_ai-out/giketsu-batch/pref21/（html/・pdf/・fetch.log）。取得済みはスキップする。
使い方：python scripts/giketsu/fetch_pref_gifu.py
"""
import os, re, time, html, urllib.request, urllib.parse

ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "_ai-out", "giketsu-batch", "pref21")
BASE = "https://www.pref.gifu.lg.jp/site/gikai/"
YEARS = {  # 本会議の情報（list10.html）にある年ページ（2026-11-28 確認）
    "R8": "480578.html", "R7": "387416.html", "R6": "345638.html", "R5": "278196.html", "R4": "207901.html",
    "R3": "122127.html", "R2": "25266.html", "R1": "19321.html", "H30": "17250.html", "H29": "15568.html",
}
LOG = []


def get(u):
    r = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (jichitai-watch research)"})
    return urllib.request.urlopen(r, timeout=60).read()


def links(base, s):
    for m in re.finditer(r'<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>', s, re.S | re.I):
        t = re.sub(r"<[^>]+>", "", html.unescape(m.group(2))).strip()
        yield urllib.parse.urljoin(base, html.unescape(m.group(1))), t


def save(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


def page_id(u):
    return os.path.splitext(os.path.basename(urllib.parse.urlparse(u).path))[0]


def main():
    seen, giketsu = set(), {}
    for y, p in YEARS.items():
        q = [(BASE + p, 0)]
        while q:
            u, d = q.pop(0)
            if u in seen:
                continue
            seen.add(u)
            try:
                s = get(u).decode("utf-8", "ignore"); time.sleep(0.5)
            except Exception as e:
                LOG.append(f"NG {u} {e}"); continue
            for l, t in links(u, s):
                if not l.startswith(BASE) or l.endswith(".pdf"):
                    continue
                if re.search(r"議決|審議結果", t):
                    giketsu.setdefault(l, (y, t))
                elif d < 1 and re.search(r"定例会|臨時会", t):
                    q.append((l, d + 1))
    print("議決内容のページ", len(giketsu), flush=True)
    npdf = 0
    for u, (y, t) in sorted(giketsu.items()):
        f = os.path.join(ROOT, "html", f"{y}_{page_id(u)}.html")
        try:
            if os.path.exists(f):
                b = open(f, "rb").read()
            else:
                b = get(u); save(f, b); time.sleep(0.5)
            LOG.append(f"OK {u} {t}")
        except Exception as e:
            LOG.append(f"NG {u} {e}"); continue
        s = b.decode("utf-8", "ignore")
        for row in re.findall(r"<tr.*?</tr>", s, re.S | re.I):
            txt = re.sub(r"<[^>]+>", "", row)
            if not re.search(r"賛多|賛成多数|否決", txt):
                continue
            for l, lt in links(u, row):
                if not l.lower().endswith(".pdf"):
                    continue
                pf = os.path.join(ROOT, "pdf", f"{page_id(l)}.pdf")
                if os.path.exists(pf):
                    continue
                try:
                    save(pf, get(l)); npdf += 1; time.sleep(0.5)
                    LOG.append(f"PDF {l} {lt} <- {u}")
                except Exception as e:
                    LOG.append(f"NG {l} {e}")
    os.makedirs(ROOT, exist_ok=True)
    with open(os.path.join(ROOT, "fetch.log"), "w", encoding="utf-8") as f:
        f.write("\n".join(LOG) + "\n")
    print("賛否内訳のPDF", npdf, "（新たに保存）", flush=True)


if __name__ == "__main__":
    main()
