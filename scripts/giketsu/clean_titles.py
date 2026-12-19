"""件名に混ざった、件名でない文字を取り除く（2026-12-16）。
 - ページのリンクに付くファイルの大きさ（「(PDF: 158KB)」「(PDF文書/9KB)」「(1,044KB)」など）
 - 見えない制御文字（御浜町の資料の \\x07・\\x08 など）・ゼロ幅の文字、読めない字の印「(cid:12255)」
件名の言葉は変えない。data の書式を変えないよう、JSON の文字列のまま置き換える。
使い方（リポジトリ直下）: python -X utf8 scripts/giketsu/clean_titles.py"""
import glob, json, re
SIZE = re.compile(r'\s*[(（]?\s*(?:PDF\s*(?:ファイル|文書|形式)?\s*[:：/／]?\s*)?[0-9０-９][0-9０-９,，.．]*\s*[KMＫＭ][BＢ]\s*[)）]?')
CTRL = re.compile(r'[\x00-\x1f\x7f\u200b-\u200f\ufeff]')
def clean(t):
    return CTRL.sub('', SIZE.sub('', re.sub(r'\(cid:\d+\)', ' ', t))).strip()
if __name__ == '__main__':
    for f in sorted(glob.glob('data/giketsu/2[1-9]/*.json')):
        raw = open(f, encoding='utf-8', newline='').read(); d = json.loads(raw); ch = {}
        for s in d['sessions']:
            for i in s['items']:
                t = i.get('title')
                if t and clean(t) != t: ch[t] = clean(t)
        for a, b in ch.items():
            for esc in (False, True):
                raw = raw.replace('"title": ' + json.dumps(a, ensure_ascii=esc), '"title": ' + json.dumps(b, ensure_ascii=False)).replace('"title":' + json.dumps(a, ensure_ascii=esc), '"title":' + json.dumps(b, ensure_ascii=False))
        if ch:
            left = sum(1 for s in json.loads(raw)['sessions'] for i in s['items'] if i.get('title') and clean(i['title']) != i['title'])
            open(f, 'w', encoding='utf-8', newline='').write(raw)
            print(f[-11:], '直した種類', len(ch), '残り', left)
            for a in list(ch)[:3]: print('   ', repr(a)[:90], '→', ch[a][:80])
