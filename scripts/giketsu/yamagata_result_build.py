"""山県市「提出議案・議決結果」PDF（議案番号・件名・議決日・結果の4列）を data/giketsu/21/212156.json に足す（2026-12-12）。
会期名は市のページのリンクの文字（PDFの見出しは「令和8年 山県市議会 第1回定例会」の形で、無い年もある）。
日付は「8.3.24」「27.12.16」の形で、年は和暦の数字。元号はリンクの文字の元号による。
使い方（リポジトリ直下）: set "PYTHONUTF8=1" && python -I scripts/giketsu/yamagata_result_build.py <inventory.json> [--write]
inventory.json は保存した資料の一覧（area_code・label・path・url・page_url・sha256）。"""
import json, re, sys, unicodedata, logging, collections
import pdfplumber

logging.disable(logging.WARNING)
CODE = '212156'
NO = re.compile(r'(発議|議員発議|市議|議|承|諮|報|選|認|請|陳|同)[^\d]{0,4}\d+号')


def nz(s):
    return re.sub(r'[\s　]', '', unicodedata.normalize('NFKC', s or ''))


def keep(s):
    return re.sub(r'[\s　]', '', s or '')


def label_of(link):
    t = re.sub(r'\[.*?\]', '', nz(link))
    m = re.search(r'(令和|平成)(元|\d+)年度?(第\d+回)(定例会|臨時会)', t)
    if not m:
        return None
    return f'{m[1]}{m[2]}年{m[3]}{m[4]}', m[1], 1 if m[2] == '元' else int(m[2])


def date_of(s, era, year):
    d = nz(s)
    if d in ('', '-', '―', '－', 'ー'):
        return None, None
    m = re.fullmatch(r'(?:(令和|平成|[RH]))?(元|\d+)[.・](\d+)[.・](\d+)', d)
    if not m:
        return d, f'議決日の欄は「{d}」'
    e = {'R': '令和', 'H': '平成'}.get(m[1], m[1])
    y = 1 if m[2] == '元' else int(m[2])
    if e is None:
        e = era
        if era == '令和' and y >= 30:
            e = '平成'
    return f'{e}{"元" if y == 1 else y}年{int(m[3])}月{int(m[4])}日', None


def build(o):
    got = label_of(o['label'])
    if not got:
        raise ValueError('リンクの文字に会期名が無い')
    label, era, y = got
    items, unread = [], []
    pdf = pdfplumber.open(o['path'])
    text = ''
    for pg in pdf.pages:
        text += (pg.extract_text() or '') + '\n'
        for t in pg.extract_tables():
            for r in t:
                cells = [c for c in r]
                if len(cells) < 4:
                    continue
                if len(cells) > 4:
                    cells = [c for c in cells if c is not None]
                    if len(cells) != 4:
                        if NO.match(nz(cells[0] if cells else '')):
                            unread.append(cells)
                        continue
                no = nz(cells[0])
                if not NO.match(no):
                    continue
                d, note = date_of(cells[2], era, y)
                it = {'no': no, 'title': keep(cells[1]), 'date': d, 'result_orig': keep(cells[3]) or None, 'check': note}
                items.append(it)
    # 本文に番号があって表から取れなかった行
    in_text = {nz(m.group(0)) for line in text.split('\n') for m in [NO.match(nz(line))] if m}
    have = {i['no'] for i in items}
    missing = sorted(n for n in in_text if not any(h.startswith(n) or n.startswith(h) for h in have))
    return {'label': label, 'year': (2018 if era == '令和' else 1988) + y,
            'source': {'file': o['path'].split('/')[-1], 'format': 'text-pdf-table', 'sha256': o['sha256'],
                       'kind': '提出議案・議決結果', 'url': o['url'], 'page_url': o['page_url'], 'fetched_at': '2026-12-12'},
            'members': [], 'items': items}, missing, unread


def main():
    inv = [o for o in json.load(open(sys.argv[1], encoding='utf-8')) if o['area_code'] == CODE]
    new, bad = [], []
    for o in inv:
        try:
            s, missing, unread = build(o)
        except Exception as e:
            bad.append((o['label'], str(e)))
            continue
        empty = [i for i in s['items'] if not i['title'] or not i['result_orig']]
        if not s['items'] or missing or unread or empty:
            print('確認', s['label'], '件', len(s['items']), '表に無い番号', missing[:6], '列が違う行', len(unread), '空欄', [(i['no'], i['title'][:10], i['result_orig']) for i in empty][:3], s['source']['file'])
        new.append(s)
    print('会期', len(new), '件', sum(len(s['items']) for s in new), '読めない', bad)
    c = collections.Counter(s['label'] for s in new)
    print('同じ会期名', [(k, [s['source']['file'] for s in new if s['label'] == k]) for k, v in c.items() if v > 1])
    print('結果の語', collections.Counter(i['result_orig'] for s in new for i in s['items']).most_common(20))
    if '--write' not in sys.argv:
        return
    if bad or any(v > 1 for v in c.values()):
        raise SystemExit('読めない資料か、同じ会期名があるので書かない')
    p = f'data/giketsu/21/{CODE}.json'
    d = json.load(open(p, encoding='utf-8'))
    d['sessions'] = [s for s in d['sessions'] if s['label'] not in c] + [s for s in new if s['items']]
    d['sessions'].sort(key=lambda s: (s.get('year') or label_of(s['label'])[2] + 2018,
                                      max([month(i.get('date')) for i in s['items']] or [0]), s['label']), reverse=True)
    json.dump(d, open(p, 'w', encoding='utf-8', newline='\n'), ensure_ascii=False, indent=1)
    print('書いた', len(d['sessions']), sum(len(s['items']) for s in d['sessions']))


def month(d):
    m = re.search(r'年(\d+)月(\d+)日', nz(d or ''))
    return int(m[1]) * 100 + int(m[2]) if m else 0


if __name__ == '__main__':
    main()
