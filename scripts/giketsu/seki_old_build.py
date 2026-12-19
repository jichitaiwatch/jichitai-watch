"""関市（212059）の保存済み資料から、議決結果（全件）と議員別の賛否（分かれた議案）を読み取る。
(1) 未取り込みの会期（平成31年第1回〜令和5年第3回の30会期）を作る。
    議決結果：令和3年第1回臨時会〜は市の「議決事件等一覧表」、それより前は市議会だよりの「審議の結果」（臨時会の一部は文章の列挙）。
    議員別の賛否：市議会だよりの「賛否が分かれた議案」の表（25列。先頭の議員列が議長で、欄は斜線）。
(2) 取り込み済みの15会期（令和5年第4回〜令和8年第3回）は、まず番号・件名・抜けた行・出典ページを紙面の表と照合して直し、
    そのあと賛否の表に無い議案を足す。賛否と議員の並びは紙面と一致することを確かめるだけで変えない。
使い方: python -X utf8 -I scripts/giketsu/seki_old_build.py          （点検だけ。書き込まない）
        python -X utf8 -I scripts/giketsu/seki_old_build.py --list   （議案も全部表示）
        python -X utf8 -I scripts/giketsu/seki_old_build.py --write  （212059.json に足す）
注意: seki_build.py は sessions を丸ごと置き換えるので、作り直した場合はこのスクリプトをもう一度 --write する。"""
import csv, hashlib, json, os, re, statistics, sys, unicodedata
import pdfplumber

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')
SRC = os.path.join(ROOT, '_ai-out', 'gifu-new-20261212-grok')
PDFDIR = os.path.join(SRC, '212059')
OUT = os.path.join(ROOT, 'data', 'giketsu', '21', '212059.json')
FETCHED = '2026-12-12'
CRAWL = os.path.join(ROOT, '_ai-out', 'giketsu-batch')
LISTDIR = os.path.join(CRAWL, 'crawl5', '212059')
DAYORI = os.path.join(CRAWL, 'crawl', '212059')
LIST_FETCHED = '2026-11-23'
LIST_PAGE = 'https://www.city.seki.lg.jp/0000001598.html'

# 会期の並びは古い順。(ファイル, ページ, 表の行数, 会期)。表の中に「※第1回臨時会」と注記のある行は別の会期に分ける。
TABLES = [
    ('R2_3', 4, 7, '令和2年第3回定例会'),
    ('R2_4', 4, 11, '令和2年第4回定例会'),
    ('R3_1', 4, 5, '令和3年第1回定例会'),
    ('R3_2', 4, 3, '令和3年第2回定例会'),
    ('R3_3', 4, 6, '令和3年第3回定例会'),
    ('R4_1-1r', 3, 9, '令和4年第1回定例会'),
    ('R4_2r', 1, 1, '令和4年第2回臨時会'),
    ('R4_2', 4, 5, '令和4年第2回定例会'),
    ('R4_3', 3, 10, '令和4年第3回定例会'),
    ('R4_4', 3, 4, '令和4年第4回定例会'),
    ('R5_1', 4, 6, '令和5年第1回定例会'),
    ('R5_1r', 1, 1, '令和5年第1回臨時会'),
    ('R5_2', 4, 1, '令和5年第2回定例会'),
    ('R5_3', 3, 5, '令和5年第3回定例会'),
]
EXTRA = {('R4_1-1r', '※第1回臨時会'): '令和4年第1回臨時会'}

STD = {'○': '賛成', '×': '反対'}
PASSED, REJECTED = {'可決', '認定', '承認', '同意', '採択'}, {'否決', '不採択'}
NEW_GRANULARITY = '議案×議決結果。議員別の賛否は、賛否が分かれた議案だけ（令和2年第3回定例会〜）'
LEGEND_OLD = '他の議案は全会一致。'
LEGEND_TITLE_OLD = '件名は表の文字から取り、読み切れない行は空。'
LEGEND_TITLE_NEW = '番号と件名は紙面の表と照合した。'
LEGEND_ADD = ('賛否の表に無い議案は議決結果だけを載せ、賛否の欄は空にしている。議決結果の出どころは、市の「議決事件等一覧表」'
              '（令和3年第1回臨時会〜。令和8年第1回定例会だけは議会だよりの「全会一致で可決された議案」の表）と、'
              'それより前は議会だよりの「審議の結果」。令和2年第3回〜令和5年第3回の号は、議長の欄が斜線（「／」と記す）。'
              '議員ごとの賛否の公表は令和2年第3回定例会から。')


LEGEND = ('議決結果は資料の表記のまま（◎は可決・採択・認定など、×は否決・不採択。「可決」などの語で印刷された号はその語）。'
          '議員別の賛否は ○賛成・×反対・欠：欠席で、議長は採決に加わらない（紙面は「ー」または斜線。斜線は「／」と記す）。'
          '賛否の表に無い議案は議決結果だけを載せ、賛否の欄は空にしている。'
          '議決結果の出どころは、市の「議決事件等一覧表」（令和3年第1回臨時会〜。令和8年第1回定例会は議会だよりの「全会一致で可決された議案」の表）と、'
          'それより前は議会だよりの「審議の結果」の表（令和元年第1回・第2回と令和2年第1回の臨時会は号外の案件の列挙で、結果は見出しの語）。'
          '一覧表の無い時期は、議案番号が無い議案がある。「〈9件〉」のように複数の議案を1行にまとめた記載は、紙面のとおり1件としている。'
          '議員ごとの賛否の公表は令和2年第3回定例会から。会期名は各号の発行月と紙面の見出しで確定。')


def add_split_notes(d):
    """令和2年第3回の認定4件は、賛否の表では「可決」、同じ号の「審議の結果」のまとめ行では「認定」。"""
    add = '「審議の結果」のまとめ行では「認定」'
    for s in d['sessions']:
        if s['label'] != '令和2年第3回定例会':
            continue
        for it in s['items']:
            if it.get('votes') and it.get('no') in ('認定第2号', '認定第3号', '認定第7号', '認定第9号') and add not in (it.get('note') or ''):
                it['note'] = '。'.join(x for x in ((it.get('note') or '').rstrip('。'), add) if x)


def fail(msg):
    sys.exit('点検で停止: ' + msg)


def nfk(s):
    return unicodedata.normalize('NFKC', s)


def csv_urls():
    with open(SRC + '.csv', encoding='utf-8-sig', newline='') as f:
        rows = list(csv.reader(f))
    return {r[4]: (r[5], r[6]) for r in rows[1:] if r[0] == '212059' and r[4]}


def has_diagonal(page, cell):
    x0, top, x1, bottom = cell
    for l in page.lines + page.curves:
        if (l['x0'] >= x0 - 2 and l['x1'] <= x1 + 2 and l['top'] >= top - 2 and l['bottom'] <= bottom + 2
                and l['x1'] - l['x0'] > (x1 - x0) * 0.7 and l['bottom'] - l['top'] > (bottom - top) * 0.7):
            return True
    return False


def read_table(stem, pageno, nrows):
    """表を読み、(議員名の並び, 行の並び) を返す。行は (番号欄, 件名, 結果, 記号21個)。"""
    with pdfplumber.open(os.path.join(PDFDIR, stem + '.pdf')) as pdf:
        page = pdf.pages[pageno - 1]
        # 刷られていない範囲（切り抜きの外）に残る文字を読まないようにする
        page = page.crop(page.cropbox, strict=False)
        tables = [t for t in page.find_tables()
                  if any(c in STD for r in t.extract() for c in r)]
        if len(tables) != 1:
            fail(f'{stem} p{pageno}: 賛否の表が {len(tables)} 個')
        t = tables[0]
        # x_tolerance を大きくして、字の間隔から空白が足されるのを防ぐ（資料にある空白文字だけが残る）
        ex = t.extract(x_tolerance=100)
        cells = [r.cells for r in t.rows]
        head, names_row, body = ex[0], ex[1], ex[2:]
        if len(head) != 25 or nfk(head[3] or '').replace('\n', '') != '議長':
            fail(f'{stem}: 見出しの形が違う {len(head)}列')
        names = [re.sub(r'\s', '', c or '') for c in names_row[3:]]
        if len(names) != 22 or len(set(names)) != 22 or not all(names):
            fail(f'{stem}: 名簿 {names}')
        if len(body) != nrows:
            fail(f'{stem}: 表の行 {len(body)}（想定 {nrows}）')
        out = []
        for r, cs in zip(body, cells[2:]):
            if (r[3] or '').strip() or not has_diagonal(page, cs[3]):
                fail(f'{stem}: 議長の欄が斜線でない {r[:3]}')
            syms = [(c or '').strip() for c in r[4:]]
            if any(s not in STD for s in syms):
                fail(f'{stem}: 想定外の記号 {r[:3]} {syms}')
            title = ''.join(x.strip() for x in (r[1] or '').split('\n'))
            result = ''.join((r[2] or '').split())
            if not title or result not in PASSED | REJECTED:
                fail(f'{stem}: 件名か結果 {r[:3]}')
            out.append((r[0] or '', title, result, syms))
    return names, out


def build():
    urls = csv_urls()
    sessions, total_rows = [], 0
    for stem, pageno, nrows, label in TABLES:
        fn = stem + '.pdf'
        names, rows = read_table(stem, pageno, nrows)
        total_rows += len(rows)
        with open(os.path.join(PDFDIR, fn), 'rb') as f:
            sha = hashlib.sha256(f.read()).hexdigest()
        url, page_url = urls[fn]
        by_label = {}
        for no_cell, title, result, syms in rows:
            parts = [p.strip() for p in no_cell.split('\n') if p.strip()]
            no, note = nfk(parts[0]), ''.join(parts[1:])
            if not re.fullmatch(r'(議案|認定|請願|承認|諮問|市議|報告)第\d+号', no):
                fail(f'{stem}: 議案番号 {no_cell!r}')
            lab = label
            if note:
                if (stem, note) not in EXTRA:
                    fail(f'{stem}: 未知の注記 {note!r}')
                lab = EXTRA[(stem, note)]
            votes = {'1': {'orig': '／', 'std': '議長'}}
            counts = {'議長': 1}
            for seat, sym in enumerate(syms, start=2):
                votes[str(seat)] = {'orig': sym, 'std': STD[sym]}
                counts[STD[sym]] = counts.get(STD[sym], 0) + 1
            yes, no_ = counts.get('賛成', 0), counts.get('反対', 0)
            if (result in PASSED) != (yes > no_):
                fail(f'{stem} {no}: 結果 {result} と賛成{yes}・反対{no_}')
            by_label.setdefault(lab, []).append(
                {'no': no, 'title': title, 'date': None, 'result_orig': result, 'check': None, 'counts': counts, 'votes': votes})
        for lab, items in by_label.items():
            year = 2018 + int(re.match(r'令和(\d+)年', lab).group(1))
            sessions.append({
                'label': lab, 'year': year, 'issue_label': None,
                'source': {'file': fn, 'format': 'text-pdf-table', 'sha256': sha, 'page': pageno,
                           'kind': '議会だより「賛否の分かれた議案」', 'fetched_at': FETCHED, 'url': url, 'page_url': page_url},
                'members': [{'seat': i, 'name': n} for i, n in enumerate(names, start=1)],
                'items': items})
    built = sum(len(s['items']) for s in sessions)
    if built != total_rows:
        fail(f'行数 {total_rows} と件数 {built}')
    return sessions, total_rows


def squash(s):
    return re.sub(r'\s', '', s or '')


def norm(s):
    return squash(nfk(s or '')).replace('について', '')


def sha_of(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def weight(title):
    '''1行に何件ぶんがまとめてあるか（紙面の「合わせてN件」との照合に使う）。'''
    t = squash(nfk(title))
    m = re.search(r'[〈<](\d+)件[〉>]', t)
    if m:
        return int(m.group(1))
    if re.search(r'号\)・\(第', t):
        return len(re.findall(r'第\d+号', t))
    return 1


def item(no, title, date, result, **extra):
    d = {'no': no, 'title': title, 'date': date, 'result_orig': result, 'check': None}
    d.update({k: v for k, v in extra.items() if v is not None})
    return d


# ───── 市の「議決事件等一覧表」（令和3年第1回臨時会〜） ─────
# ファイル番号（crawl5 の連番）→ 会期。057（令和8年第1回定例会）は取得に失敗して空。
OFFICIAL = {
    '086': '令和3年第1回臨時会', '085': '令和3年第1回定例会', '084': '令和3年第2回臨時会', '083': '令和3年第2回定例会',
    '082': '令和3年第3回定例会', '081': '令和3年第4回定例会', '080': '令和4年第1回定例会', '079': '令和4年第1回臨時会',
    '078': '令和4年第2回臨時会', '077': '令和4年第3回臨時会', '076': '令和4年第2回定例会', '075': '令和4年第3回定例会',
    '074': '令和4年第4回臨時会', '073': '令和4年第4回定例会', '072': '令和5年第1回定例会', '071': '令和5年第1回臨時会',
    '070': '令和5年第2回定例会', '069': '令和5年第3回定例会', '068': '令和5年第4回定例会', '067': '令和6年第1回定例会',
    '066': '令和6年第1回臨時会', '065': '令和6年第2回定例会', '064': '令和6年第3回定例会', '063': '令和6年第4回定例会',
    '062': '令和7年第1回定例会', '061': '令和7年第1回臨時会', '060': '令和7年第2回定例会', '059': '令和7年第3回定例会',
    '058': '令和7年第4回定例会', '056': '令和8年第1回臨時会', '055': '令和8年第2回定例会', '054': '令和8年第3回定例会',
}
NUMBER = r'(議案|認定|請願|承認|諮問|市議|報告|選)第\d+号'


def list_urls():
    with open(os.path.join(CRAWL, 'crawl5', 'crawl5.log'), encoding='utf-8') as f:
        lines = [l for l in f.read().splitlines() if re.match(r'(OK|NG) 212059 ', l)]
    return [l.split(' ', 3)[2] for l in lines]


def read_lists():
    files = {f[:3]: f for f in os.listdir(LISTDIR) if f.endswith('.pdf')}
    urls = list_urls()
    out = {}
    for key, label in OFFICIAL.items():
        fn = files[key]
        path = os.path.join(LISTDIR, fn)
        url = urls[int(key)]
        if '/0000001/1598/' not in url:
            fail(f'{fn}: URL の対応が違う {url}')
        items = []
        with pdfplumber.open(path) as pdf:
            top = squash(nfk((pdf.pages[0].extract_text() or '').split('\n')[0]))
            y, k = label.split('年第')
            if f'{y}年関市議会第{k}議決事件等一覧表' not in top:
                fail(f'{fn}: 表題 {top}')
            alltext = squash(nfk(''.join(c['text'] for p in pdf.pages for c in p.chars)))
            for p in pdf.pages:
                for t in p.find_tables():
                    for r in t.extract(x_tolerance=100):
                        cells = [''.join(x.strip() for x in (c or '').split('\n')) for c in r]
                        if len(cells) != 4:
                            fail(f'{fn}: {len(cells)}列 {r}')
                        head = squash(nfk(cells[0]))
                        result = squash(cells[3]) or None
                        if re.fullmatch(NUMBER, head):
                            items.append(item(head, cells[1], cells[2], result))
                        elif head == '◎':
                            if result:  # 結果の無い行は代表質問・一般質問
                                items.append(item(None, cells[1], cells[2], result))
                        elif head not in ('議案番号', '区分', '報告', ''):
                            fail(f'{fn}: 知らない行 {r}')
        nos = [i['no'] for i in items if i['no']]
        missing = {m.group(0) for m in re.finditer(NUMBER, alltext)} - set(nos)
        if len(nos) != len(set(nos)) or missing:
            fail(f'{fn}: 番号の重複か取りこぼし {sorted(missing)}')
        out[label] = (items, {'file': fn, 'format': 'text-pdf-table', 'sha256': sha_of(path),
                              'kind': '議決事件等一覧表', 'fetched_at': LIST_FETCHED, 'url': url, 'page_url': LIST_PAGE})
    return out


# ───── 市議会だより「審議の結果」（令和2年第4回まで） ─────
# (ファイル, ページ, 会期, 縦書きか, 表の上端, 紙面の「合わせてN件」)
OLD = [
    ('h31_1', 4, '平成31年第1回定例会', True, 0, 45),
    ('R1_2', 4, '令和元年第2回定例会', True, 0, 31),
    ('R1_3', 4, '令和元年第3回定例会', True, 0, 51),
    ('R1_4', 4, '令和元年第4回定例会', True, 0, 35),
    ('R2_1', 4, '令和2年第1回定例会', True, 420, 41),   # 上の二次元コードの細い線が表の罫線と混ざるので切り落とす
    ('R2_2', 3, '令和2年第2回定例会', True, 420, 18),
    ('R2_8r', 1, '令和2年第2回臨時会', False, 0, None),
    ('R2_3', 4, '令和2年第3回定例会', False, 0, 40),
    ('R2_4', 4, '令和2年第4回定例会', False, 0, 45),
]


def vertical_text(page, cell):
    '''縦書きのマスを、右の行から順に、上から下へ読む。横に並ぶ英数字（縦中横）は1まとまりにする。'''
    x0, top, x1, bottom = cell
    cs = [c for c in page.chars if x0 <= (c['x0'] + c['x1']) / 2 < x1 and top <= (c['top'] + c['bottom']) / 2 < bottom]
    if not [c for c in cs if c['text'].strip()]:
        return ''
    size = statistics.median(c['size'] for c in cs if c['text'].strip())
    units = []
    for c in sorted(cs, key=lambda c: (round(c['top']), c['x0'])):
        u = units[-1] if units else None
        if (u and abs(u['top'] - c['top']) < 1 and -1 <= c['x0'] - u['x1'] < size * 0.3
                and c['text'].isascii() and u['text'].isascii()):
            u['text'] += c['text']
            u['x1'] = c['x1']
        else:
            units.append({'text': c['text'], 'x0': c['x0'], 'x1': c['x1'], 'top': c['top']})
    cols = []
    for u in sorted(units, key=lambda u: -(u['x0'] + u['x1'])):
        mid = (u['x0'] + u['x1']) / 2
        for col in cols:
            if abs(col['mid'] - mid) < size * 0.55:
                col['units'].append(u)
                break
        else:
            cols.append({'mid': mid, 'units': [u]})
    cols.sort(key=lambda c: -c['mid'])
    text = ''.join(''.join(u['text'] for u in sorted(c['units'], key=lambda u: u['top'])).strip() for c in cols)
    return re.sub(r'[ \u3000]*（[ \u3000]*', '（', text)  # かっこの前後の空きは紙面の組版（字の間隔）


def read_old_table(stem, pageno, vertical, cut):
    with pdfplumber.open(os.path.join(PDFDIR, stem + '.pdf')) as pdf:
        page = pdf.pages[pageno - 1]
        cx0, ctop, cx1, cbottom = page.cropbox
        page = page.crop((cx0, max(ctop, cut), cx1, cbottom), strict=False)
        out = []
        for t in page.find_tables():
            ex = t.extract(x_tolerance=100)
            if any(c in STD for r in ex for c in r):
                continue  # 賛否の表
            if vertical:
                if len(t.rows) != 3:
                    fail(f'{stem}: 審議の結果の表が {len(t.rows)} 段')
                _, titles, results = t.rows
                pairs = [(vertical_text(page, a), vertical_text(page, b))
                         for a, b in zip(titles.cells, results.cells) if a and b]
                pairs.reverse()  # 紙面は右から左へ読む
            else:
                pairs = [(''.join(x.strip() for x in (r[1] or '').split('\n')), squash(r[2]))
                         for r in ex if squash(r[1]) != '議案名']
            out += pairs
    if not out or any(not title for title, _ in out):
        fail(f'{stem}: 審議の結果が読めない')
    bad = [r for _, r in out if r and r not in PASSED | REJECTED | {'可', '許可', '報告', '選挙'}]
    if bad:
        fail(f'{stem}: 知らない結果 {bad}')
    return out


# ───── 臨時会の号外（表が無く、文章で列挙） ─────
H_ALL = '可決・承認・同意'
HEAD_R1_5 = '資料の見出し「可決・承認・同意された案件」（議案ごとの結果の記載なし）'
HEAD_R1_8 = '資料の見出し「可決・承認された案件」（議案ごとの結果の記載なし）'


def prose():
    def rows(titles, result, note):
        return [(t, result, note) for t in titles]
    sp15 = rows(['関市税条例等の一部改正', '関市都市計画税条例の一部改正', '関市国民健康保険税条例の一部改正',
                 '関市介護保険条例の一部改正', '平成30年度関市一般会計補正予算（第12号）',
                 '平成30年度関市食肉センター事業特別会計補正予算（第3号）'], '承認', '資料の区分「専決処分の承認（6件）」')
    r15 = sp15 + rows(['関市税条例の一部改正', '財産の取得（消防ポンプ自動車）', '令和元年度関市一般会計補正予算（第1号）',
                       '関市固定資産評価員の選任', '関市広見財産区管理委員の選任', '関市小野財産区管理委員の選任',
                       '関市監査委員の選任（議員選任）', '議会運営委員会の閉会中の継続調査'], H_ALL, HEAD_R1_5)
    r18 = rows(['関市行政手続における特定の個人を識別するための番号の利用等に関する法律に基づく個人番号の利用及び特定個人情報の提供に関する条例の一部改正',
                '関市特定教育・保育施設及び特定地域型保育事業の利用者負担等に関する条例の一部改正',
                '令和元年度関市一般会計補正予算(第4号)', '財産の取得の変更(事務用パソコン)',
                '関市議会文教経済委員会の閉会中の継続調査'], '可決・承認', HEAD_R1_8)
    r25 = []
    for day, titles in [
            ('3/31', ['関市税条例の一部を改正する条例', '関市都市計画税条例の一部を改正する条例', '関市介護保険条例の一部を改正する条例',
                      '関市国民健康保険条例の一部を改正する条例', '関市国民健康保険税条例の一部を改正する条例',
                      '関市消防団員等公務災害補償条例の一部を改正する条例', '令和元年度関市一般会計補正予算（第12号）']),
            ('4/16', ['令和2年度関市一般会計補正予算（第1号）']),
            ('4/23', ['関市後期高齢者医療に関する条例の一部を改正する条例', '令和2年度関市一般会計補正予算（第2号）']),
            ('4/30', ['関市税条例の一部を改正する条例', '関市都市計画税条例の一部を改正する条例'])]:
        r25 += rows(titles, '承認', f'資料の区分「専決処分の承認（12件）」{day}専決分')
    r25 += rows(['関市奨学資金貸与条例の一部改正', '財産の取得（消防ポンプ自動車）', '令和2年度関市一般会計補正予算（第3号）',
                 '関市監査委員の選任（議員選任）'], H_ALL, HEAD_R1_5)
    r25 += rows(['議長不信任決議'], '否決', '資料の見出し「否決された案件」')
    return [('R1_5r', '令和元年第1回臨時会', r15), ('R1_8r', '令和元年第2回臨時会', r18), ('R2_5r', '令和2年第1回臨時会', r25)]


def check_prose(stem, rows):
    import pypdfium2
    doc = pypdfium2.PdfDocument(os.path.join(PDFDIR, stem + '.pdf'))
    text = squash(nfk(doc[0].get_textpage().get_text_range()))
    doc.close()
    for title, _, _ in rows:
        if squash(nfk(title)) not in text:
            fail(f'{stem}: 本文に無い件名 {title}')


# ───── 取り込み済みの15会期を紙面の表と照合して直す ─────
# 会期 → 議会だよりの「賛否が分かれた議案」の表が刷られているページ（画像で確かめた。1始まり）。
PAPER_PAGE = {
    '令和5年第4回定例会': 4, '令和6年第1回定例会': 8, '令和6年第1回臨時会': 10, '令和6年第2回定例会': 7,
    '令和6年第3回定例会': 7, '令和6年第4回定例会': 5, '令和7年第1回定例会': 7, '令和7年第1回臨時会': 10,
    '令和7年第2回定例会': 7, '令和7年第3回定例会': 7, '令和7年第4回定例会': 4, '令和8年第1回定例会': 8,
    '令和8年第1回臨時会': 5, '令和8年第2回定例会': 7, '令和8年第3回定例会': 8,
}
# 紙面の表にあって取り込みから抜けている行（これ以外の過不足は止める）
MISSING = {'令和6年第1回定例会': ['議案第24号']}


def cell_lines(page, cell):
    '''マスの中の字を行ごとにまとめ、(行の文字, 主な字の色) を返す。'''
    x0, top, x1, bottom = cell
    cs = [c for c in page.chars if x0 <= (c['x0'] + c['x1']) / 2 < x1 and top <= (c['top'] + c['bottom']) / 2 < bottom]
    lines = []
    for c in sorted(cs, key=lambda c: (c['top'], c['x0'])):
        if lines and abs(c['top'] - lines[-1][0]['top']) < 2:
            lines[-1].append(c)
        else:
            lines.append([c])
    out = []
    for line in lines:
        line.sort(key=lambda c: c['x0'])
        colors = [str(c.get('non_stroking_color')) for c in line]
        out.append((''.join(c['text'] for c in line).strip(), max(set(colors), key=colors.count)))
    return out


def read_paper(sess):
    '''その会期の賛否の表を紙面の順に読む。議員名の並びがデータと同じことも確かめる。'''
    label = sess['label']
    path = os.path.join(DAYORI, sess['source']['file'])
    if sha_of(path) != sess['source']['sha256']:
        fail(f'{label}: 元の PDF が取り込み時と違う')
    rows = []
    with pdfplumber.open(path) as pdf:
        page = pdf.pages[PAPER_PAGE[label] - 1]
        page = page.crop(page.cropbox, strict=False)  # 見開きの隣のページの文字を読まない
        tables = [t for t in page.find_tables() if any(c in STD for r in t.extract() for c in r)]
        if len(tables) != 1:
            fail(f'{label}: 賛否の表が {len(tables)} 個')
        ex = tables[0].extract(x_tolerance=100)
        # 議員名の行＝4列目以降の22マスが全部埋まっている最初の行
        names = next(([squash(c) for c in r[3:]] for r in ex if len(r) == 25 and all(squash(c) for c in r[3:])), [])
        if names != [m['name'] for m in sess['members']] or [m['seat'] for m in sess['members']] != list(range(1, 23)):
            fail(f'{label}: 議員名の並びが違う {names}')
        for r, row in zip(ex, tables[0].rows):
            syms = [(c or '').strip() for c in r[3:]]
            if sum(1 for x in syms if x in ('○', '×', '欠')) < 20:
                continue  # 見出しの行
            chair, rest = syms[0], syms[1:]
            if chair not in ('-', 'ー', '－') or any(x not in ('○', '×', '欠') for x in rest) or r[2] not in ('◎', '×'):
                fail(f'{label}: 行の形が違う {r}')
            head = cell_lines(page, row.cells[0])
            body = cell_lines(page, row.cells[1])
            # 件名は色つきの行。黒は「主な内容」（準備号は件名だけで全部黒）
            title = ''.join(t for t, color in body if color != head[0][1]) or ''.join(t for t, _ in body)
            no = nfk(head[0][0])
            if re.fullmatch(NUMBER, no):
                note = None
            elif no == '動議':
                no, note = None, '番号欄は「動議」'
            else:
                fail(f'{label}: 番号欄 {head[0][0]!r}')
            votes = {'1': {'orig': chair, 'std': '議長'}}
            counts = {'議長': 1}
            for seat, sym in enumerate(rest, start=2):
                std = '欠席' if sym == '欠' else STD[sym]
                votes[str(seat)] = {'orig': sym, 'std': std}
                counts[std] = counts.get(std, 0) + 1
            rows.append({'no': no, 'title': title, 'result_orig': r[2], 'counts': counts, 'votes': votes,
                         'note': note})
    return rows


def stds(votes):
    return [votes[str(k)]['std'] for k in range(1, 23)]


def fix_session(sess):
    '''紙面と違うところを直し、変更の一覧を返す（直っていれば空）。'''
    label, rows = sess['label'], read_paper(sess)
    have = [i for i in sess['items'] if i.get('votes')]
    others = [i for i in sess['items'] if not i.get('votes')]
    missing = [] if len(have) == len(rows) else MISSING.get(label, [])
    if len(have) + len(missing) != len(rows):
        fail(f'{label}: 紙面 {len(rows)} 行・データ {len(have)} 件')
    page = PAPER_PAGE[label]
    changes, items, k = [], [], 0
    for n, row in enumerate(rows):
        if row['no'] in missing:
            new = {x: row[x] for x in ('no', 'title', 'result_orig', 'counts', 'votes')}
            new['check'] = None
            items.append(new)
            c = row['counts']
            changes.append((n, '抜けていた行を追加', '（なし）',
                            f"{row['no']} {row['title']} {row['result_orig']} 賛成{c.get('賛成', 0)}・反対{c.get('反対', 0)}"))
            continue
        it, k = have[k], k + 1
        if (stds(it['votes']) != stds(row['votes']) or it['result_orig'] != row['result_orig']
                or it['counts'] != row['counts']):
            fail(f'{label} {n}行目: 賛否か議決結果が紙面と違う（自動では直さない）')
        a, b = norm(it.get('title')), norm(row['title'])
        if a and a not in b and b not in a:
            fail(f'{label} {n}行目: 件名が大きく違う {it["title"]} / {row["title"]}')
        it = dict(it)
        if it.get('no') != row['no']:
            changes.append((n, '番号', it.get('no') or '（空）', row['no'] or '（番号なし。紙面は「動議」）'))
            it['no'] = row['no']
        if squash(it.get('title')) != squash(row['title']):
            changes.append((n, '件名', it.get('title') or '（空）', row['title']))
            it['title'] = row['title']
        if row['note']:
            it['note'] = row['note']
        items.append(it)
    sess['items'] = items + others
    if sess['source'].get('page') != page:
        changes.append((None, '出典のページ', sess['source'].get('page'), page))
        sess['source']['page'] = page
    return changes


def dayori_file(prefix):
    fs = [f for f in os.listdir(DAYORI) if f.startswith(prefix + '_')]
    if len(fs) != 1:
        fail(f'議会だより {prefix}')
    return os.path.join(DAYORI, fs[0])


def read_no9(split_count):
    '''第9号 p.7「全会一致で可決された議案」（令和8年第1回定例会。市の一覧表が取得できていない会期）。'''
    path = dayori_file('002')
    items = []
    with pdfplumber.open(path) as pdf:
        page = pdf.pages[6]
        page = page.crop(page.cropbox, strict=False)
        for t in page.find_tables():
            ex = t.extract(x_tolerance=100)
            if squash(ex[0][0]) != '議案番号':
                continue
            for r in ex[1:]:
                no = squash(nfk(r[0]))
                if not re.fullmatch(NUMBER, no):
                    fail(f'第9号: 番号 {r[0]!r}')
                title = ''.join(x.strip() for x in r[1].split('\n'))
                items.append(item(no, title, None, '可決', kubun='全一',
                                  note='資料の表の見出し「全会一致で可決された議案」'))
    # 紙面の「合わせて46件」＝この表＋賛否の分かれた表の20件
    if len(items) + split_count != 46:
        fail(f'第9号: {len(items)}+{split_count} が46件にならない')
    src = {'file': os.path.basename(path), 'format': 'text-pdf-table', 'sha256': sha_of(path), 'page': 7,
           'kind': '議会だより「全会一致で可決された議案」', 'fetched_at': '2026-11-25'}
    return items, src


def augment(sess, lists):
    '''直したあとの会期に足す議案（賛否の表に無いもの）と、その出どころを返す。'''
    label = sess['label']
    have = [i for i in sess['items'] if i.get('votes')]
    if label == '令和8年第1回定例会':
        full, src = read_no9(len(have))
    else:
        full, src = lists[label]
    by_no = {i['no']: i for i in full if i['no']}
    used = {i['no'] for i in have if i['no']}
    if label == '令和8年第1回定例会':  # 第9号の表は分かれた議案を載せない
        if used & set(by_no):
            fail(f'{label}: 第9号の表と分かれた議案が重なる')
    else:
        for it in have:
            if not it['no']:
                continue
            other = by_no.get(it['no'])
            if not other:
                fail(f'{label}: {it["no"]} が一覧表に無い')
            a, b = norm(it['title']), norm(other['title'])
            if a not in b and b not in a:
                fail(f'{label}: {it["no"]} 件名が一覧表と合わない {it["title"]} / {other["title"]}')
            if (it['result_orig'] == '◎') != (other['result_orig'] in PASSED):
                fail(f'{label}: {it["no"]} 議決結果が一覧表と合わない {other["result_orig"]}')
    return [i for i in full if not i['no'] or i['no'] not in used], src


# ───── 新しい会期を組み立てる ─────
ERA_BASE = {'平成': 1988, '令和': 2018}
ORDER = [
    '平成31年第1回定例会',
    '令和元年第1回臨時会', '令和元年第2回定例会', '令和元年第2回臨時会', '令和元年第3回定例会', '令和元年第4回定例会',
    '令和2年第1回定例会', '令和2年第1回臨時会', '令和2年第2回定例会', '令和2年第2回臨時会', '令和2年第3回定例会', '令和2年第4回定例会',
    '令和3年第1回臨時会', '令和3年第1回定例会', '令和3年第2回臨時会', '令和3年第2回定例会', '令和3年第3回定例会', '令和3年第4回定例会',
    '令和4年第1回定例会', '令和4年第1回臨時会', '令和4年第2回臨時会', '令和4年第3回臨時会', '令和4年第2回定例会', '令和4年第3回定例会',
    '令和4年第4回臨時会', '令和4年第4回定例会',
    '令和5年第1回定例会', '令和5年第1回臨時会', '令和5年第2回定例会', '令和5年第3回定例会',
]


def year_of(label):
    m = re.match(r'(平成|令和)(元|\d+)年', label)
    return ERA_BASE[m.group(1)] + (1 if m.group(2) == '元' else int(m.group(2)))


def build_new(lists):
    urls = csv_urls()
    split = {s['label']: s for s in build()[0]}

    def day_source(stem, pageno, kind):
        fn = stem + '.pdf'
        url, page_url = urls[fn]
        return {'file': fn, 'format': 'text-pdf-table', 'sha256': sha_of(os.path.join(PDFDIR, fn)), 'page': pageno,
                'kind': kind, 'fetched_at': FETCHED, 'url': url, 'page_url': page_url}

    old = {}
    for stem, pageno, label, vertical, cut, stated in OLD:
        rows = read_old_table(stem, pageno, vertical, cut)
        if stated is not None and sum(weight(t) for t, _ in rows) != stated:
            fail(f'{stem}: 紙面の {stated} 件と合わない（{sum(weight(t) for t, _ in rows)}）')
        items = [item(None, t, None, r or None) for t, r in rows]
        old[label] = (items, day_source(stem, pageno, '議会だより「審議の結果」'))
    for stem, label, rows in prose():
        check_prose(stem, rows)
        old[label] = ([item(None, t, None, r, note=note) for t, r, note in rows],
                      dict(day_source(stem, 1, '議会だより 臨時会の案件の列挙'), format='text-pdf'))

    sessions = []
    for label in ORDER:
        items, src = lists[label] if label in lists else old[label]
        items = [dict(i) for i in items]
        sp = split.get(label)
        members, result_source = [], None
        if sp:
            members = sp['members']
            added = []
            for v in sp['items']:
                if label in lists:
                    hit = [i for i in items if i['no'] == v['no']]
                    if len(hit) != 1:
                        fail(f'{label}: 賛否の表の {v["no"]} が一覧表に {len(hit)} 件')
                else:
                    hit = [i for i in items if i['no'] is None and squash(i['title']) == squash(v['title'])]
                if hit:
                    it = hit[0]
                    it.update(no=v['no'], counts=v['counts'], votes=v['votes'])
                    if it['result_orig'] != v['result_orig']:
                        it['note'] = f'賛否の表の議決結果の表記は「{v["result_orig"]}」'
                else:
                    added.append(dict(v, note='「審議の結果」の表では、まとめた行に含まれる'))
            if added:
                # まとめた行に印を付ける（同じ会計の名前を含む行）
                for v in added:
                    n = squash(nfk(v['title']))
                    if '一般会計補正予算' in n:
                        key = '一般会計補正予算'
                    elif '特別会計歳入歳出決算' in n:
                        key = '特別会計歳入歳出決算'
                    else:
                        fail(f'{label}: 賛否の表の {v["no"]} が審議の結果に無い')
                    group = [i for i in items if i['no'] is None and weight(i['title']) > 1 and key in squash(nfk(i['title']))]
                    if len(group) != 1:
                        fail(f'{label}: {v["no"]} を含む行が {len(group)} 件')
                    group[0].setdefault('_in', []).append(v['no'])
                for i in items:
                    if '_in' in i:
                        i['note'] = f'まとめた行。このうち{"・".join(i.pop("_in"))}は賛否の表の議案として別に掲載'
                items += added
            # 出どころ：賛否は議会だより、議決結果は一覧表（ある会期）
            result_source = src if label in lists else None
            src = dict(sp['source'])
            if label not in lists:
                src['kind'] = '議会だより「審議の結果」「賛否の分かれた議案」'
        s = {'label': label, 'year': year_of(label), 'issue_label': None, 'source': src, 'members': members, 'items': items}
        if result_source:
            s['result_source'] = result_source
        sessions.append(s)
    lost = set(split) - set(ORDER)
    if lost:
        fail(f'賛否の表の会期が入っていない {lost}')
    return sessions


def check_unique(label, items):
    nos = [i['no'] for i in items if i['no']]
    keys = [(i['title'], i.get('date'), i.get('note')) for i in items if not i['no']]
    if len(nos) != len(set(nos)) or len(keys) != len(set(keys)):
        fail(f'{label}: 重複')


def main():
    used = {t[0] for t in TABLES} | {t[0] for t in OLD} | {p[0] for p in prose()}
    # 残りの号（R3_1r・R3_2r・R3_4・R4_3r・R4_4r）の会期は、市の一覧表から全件を取る
    by_list = {'R3_1r', 'R3_2r', 'R3_4', 'R4_3r', 'R4_4r'}
    stems = {f[:-4] for f in os.listdir(PDFDIR) if f.lower().endswith('.pdf')}
    if stems != used | by_list or used & by_list:
        fail(f'ファイルの過不足 {sorted(stems ^ (used | by_list))}')

    lists = read_lists()
    new_all = build_new(lists)
    with open(OUT, encoding='utf-8') as f:
        d = json.load(f)
    have = {s['label'] for s in d['sessions']}
    new = [s for s in new_all if s['label'] not in have]
    for s in new_all:
        check_unique(s['label'], s['items'])

    print('■ 新しい会期')
    for s in new:
        v = sum(1 for i in s['items'] if i.get('votes'))
        print(f"  {s['label']}  {len(s['items'])}件（賛否つき{v}）  {(s.get('result_source') or s['source'])['file'][:44]}")

    print('■ 取り込み済みの会期を紙面と照合して直す')
    n_fix = 0
    for s in d['sessions']:
        if s['label'] not in PAPER_PAGE:
            continue
        for n, field, before, after in fix_session(s):
            n_fix += 1
            where = '' if n is None else f' [{n}]'
            print(f"  {s['label']}{where} {field}: {before} → {after}（{s['source']['file'].split('(')[0][4:]} p.{PAPER_PAGE[s['label']]}）")
    print(f'  直す箇所 {n_fix}')

    print('■ 取り込み済みの会期に足す分')
    plan = []
    for s in d['sessions']:
        if s['label'] not in PAPER_PAGE or 'result_source' in s:
            continue
        add, src = augment(s, lists)
        print(f"  {s['label']}  {len(s['items'])}件 + {len(add)}件 → {len(s['items']) + len(add)}件")
        check_unique(s['label'], s['items'] + add)
        plan.append((s, add, src))

    if '--list' in sys.argv:
        for s in new + [dict(x, items=add) for x, add, _ in plan]:
            print('\n==', s['label'])
            for i in s['items']:
                c = i.get('counts') or {}
                vote = f"賛成{c.get('賛成', 0)} 反対{c.get('反対', 0)}" if i.get('votes') else ''
                print(f"    {i['no'] or '—'} | {i['title']} | {i['result_orig']} | {i.get('date') or ''} {vote} {i.get('note') or ''}")

    n_new = sum(len(s['items']) for s in new)
    n_add = sum(len(a) for _, a, _ in plan)
    total_s = len(d['sessions']) + len(new)
    total_i = sum(len(s['items']) for s in d['sessions']) + n_new + n_add
    print(f'\n新しい会期 {len(new)}・{n_new}件 / 既存の{len(plan)}会期に {n_add}件 / 書き込み後 {total_s}会期・{total_i}件')
    if '--write' not in sys.argv:
        print('点検のみ（書き込んでいません）')
        return
    if not new and not plan and not n_fix and d.get('legend_note') == LEGEND:
        print('足すものはありません')
        return
    for s, add, src in plan:
        s['items'] = s['items'] + add
        s['result_source'] = src
    d['sessions'] = new + d['sessions']
    d['granularity'] = NEW_GRANULARITY
    d['legend_note'] = LEGEND
    add_split_notes(d)
    with open(OUT, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    print('書き込みました:', OUT)


if __name__ == '__main__':
    main()
