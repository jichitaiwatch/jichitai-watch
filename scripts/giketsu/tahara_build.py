"""田原市議会（232319）：会議結果の索引ページから、議員別の賛否を取り込む（2026-12-03）。

資料（市の索引 https://www2.city.tahara.aichi.jp/gikai/katsudou/2/index.html。取得は調査用の UA・fetch_link_list.py）：
- 古い形（平成24年第2回定例会〜平成27年第1回定例会）：「議員別表決結果一覧」。議員が行・議案が列の表で、全議案の賛否。
  件名・結果は同じ会期の「会議の結果」PDF（kekka）の表から、議案番号で引く。
- 議会だよりの抜粋（平成27年第2回定例会〜）：「議員別表決結果一覧（議会だより）」「賛否が分かれた議案（議会だより）」。議案が行・議員が列。
  番号の欄が無い表は、表のすぐ上の「■議案第N号「件名」」の行から番号と件名を取る。
会期名：索引の年の見出し（■令和8年 など）＋直前の「第N回定例会結果」のリンクの文字（ページの並びから。推定ではない）。
読めない資料（文字の層が無い・表が見つからない）は取り込まず report に書く（D-25）。

入力: _ai-out/giketsu-batch/aichi/232319/{pages/001_index.html, pdf/, manifest.tsv}
出力: data/giketsu/23/232319.json、_ai-out/giketsu-batch/aichi/232319/report.txt
使い方（リポジトリ直下）: python -X utf8 -I scripts\\giketsu\\tahara_build.py
"""
import glob
import hashlib
import html
import json
import os
import re
import unicodedata

import pdfplumber

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE = os.path.join(ROOT, '_ai-out', 'giketsu-batch', 'aichi', '232319')
PDF = os.path.join(BASE, 'pdf')
OUT = os.path.join(ROOT, 'data', 'giketsu', '23', '232319.json')
INDEX = 'https://www2.city.tahara.aichi.jp/gikai/katsudou/2/index.html'
VOTE_FILE = re.compile(r'sanpi|giinbetu|giinnbetu|gikaidayori')
ERA = {'平成': 1988, '令和': 2018}


def clean(s):
    s = (s or '').replace('\n', '')
    s = re.sub('[\U000E0100-\U000E01EF︀-️]', '', s)       # 異体字の印（辻󠄀）
    return s.strip()


def nospace(s):
    return re.sub(r'\s+', '', clean(s))


def year_of(head):
    m = re.search(r'(平成|令和)(\d+|元)年', head)
    return ERA[m.group(1)] + (1 if m.group(2) == '元' else int(m.group(2)))


def index_rows():
    """索引ページを上から読み、(年の見出し, 直前の会期名, 直前の会期の結果PDF, 賛否のPDF) を返す。"""
    b = open(glob.glob(os.path.join(BASE, 'pages', '*'))[0], 'rb').read().decode('cp932', 'ignore')
    head, sess, kekka, out = None, None, None, []
    for m in re.finditer(r'<strong>■([^<]+)</strong>|<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', b, re.S):
        if m.group(1):
            head = m.group(1).strip()
            sess = kekka = None
            continue
        h, t = m.group(2), re.sub(r'\s+', '', html.unescape(re.sub('<[^>]+>', '', m.group(3))))
        fn = h.split('/')[-1]
        if not fn.lower().endswith('.pdf') or not head:
            continue
        sm = re.match(r'(第[０-９\d]+回(?:定例会|臨時会))結果', t)
        if 'kekka' in fn and 'giinnbetu' not in fn and sm:
            sess, kekka = unicodedata.normalize('NFKC', sm.group(1)), fn
        elif VOTE_FILE.search(fn) and t:
            out.append((head, sess, kekka, fn, h, t))
    return out


def kekka_titles(fn):
    """会議の結果PDFの表：議案番号 → (件名, 結果)。"""
    d = {}
    if not fn or not os.path.exists(os.path.join(PDF, fn)):
        return d
    with pdfplumber.open(os.path.join(PDF, fn)) as p:
        for pg in p.pages:
            for t in pg.extract_tables():
                for r in t:
                    if len(r) >= 3 and r[0] and re.match(r'(議案|請願|陳情|発議|議員提出議案|意見書案|報告)第', nospace(r[0])):
                        no = unicodedata.normalize('NFKC', nospace(r[0]))
                        res = nospace(r[-1]) if len(r) >= 4 else None
                        d.setdefault(no, (clean(r[1]), res))
    return d


SYM = {'○': '賛成', '◦': '賛成', '〇': '賛成', '×': '反対'}


def vote(c, chair_dash):
    o = nospace(c)
    if not o:
        return {'orig': None, 'std': None}
    if o in SYM:
        return {'orig': o, 'std': SYM[o]}
    if o in ('－', '−', '-', '―', 'ー') and chair_dash:
        return {'orig': o, 'std': '議長'}
    return {'orig': o, 'std': None}


def counts(votes):
    c = {}
    for v in votes.values():
        if v['std']:
            c[v['std']] = c.get(v['std'], 0) + 1
    return c


def parse_old(path, kt):
    """議員が行・議案が列の表（平成24年〜平成27年第1回定例会）。"""
    with pdfplumber.open(path) as p:
        pg = p.pages[0]
        text = pg.extract_text() or ''
        tabs = [t for t in pg.extract_tables() if t and len(t[0]) >= 3]
    if not tabs:
        return None, None, '表が見つからない', text
    t = max(tabs, key=len)
    nos = [unicodedata.normalize('NFKC', nospace(c)) for c in t[0][2:]]
    marks = [re.search(r'\((.+?)\)$', n).group(1) if re.search(r'\((.+?)\)$', n) else None for n in nos]
    nos = [re.sub(r'\(.+?\)$', '', n) for n in nos]                       # 「議案第7号(修正可決)」：番号と見出しの注記を分ける
    members, rows = [], []
    for r in t[1:]:
        nm = nospace(r[0])
        if not nm:
            continue
        members.append({'seat': len(members) + 1, 'name': nm, 'group': clean(r[1]) or None, 'vacant': False})
        rows.append(r[2:])
    items = []
    for j, no in enumerate(nos):
        votes = {str(i + 1): vote(rows[i][j] if j < len(rows[i]) else None, False) for i in range(len(members))}
        hit = kt.get(no)
        it = {'no': no, 'title': hit[0] if hit else '', 'result_orig': hit[1] if hit else None, 'check': None,
              'counts': counts(votes), 'votes': votes}
        if marks[j]:
            it['check'] = f'表の見出しに「({marks[j]})」とある'
        if not hit:
            it['check'] = (it['check'] + '／' if it['check'] else '') + '会議の結果のPDFに、この番号の行が見つからない'
        items.append(it)
    return members, items, None, text


def label_line_above(pg, top):
    """表のすぐ上の「■議案第N号「件名」」の行（番号の欄が無い表）。"""
    lines = [l for l in pg.extract_text_lines() if l['bottom'] <= top + 1 and l['bottom'] >= top - 60]
    for l in sorted(lines, key=lambda l: -l['bottom']):
        m = re.search(r'■?\s*((?:議案|請願|陳情|発議|意見書案|議員提出議案)第\s*[0-9０-９]+\s*号)\s*(.*)', l['text'])
        if m:
            return unicodedata.normalize('NFKC', re.sub(r'\s', '', m.group(1))), m.group(2).strip(), l['bottom']
    return None, None, None


def parse_new(path, kt):
    """議案が行・議員が列の表（議会だより）。"""
    members, items, notes = None, [], []
    merged_note = [False]
    with pdfplumber.open(path) as p:
        text = '\n'.join((pg.extract_text() or '') for pg in p.pages)
        chair_dash = bool(re.search(r'[－−\-―ー]\s*[…・.]*\s*議長は(議決|採決)に加わ', text))
        for pg in p.pages:
            for tb in pg.find_tables():
                t = tb.extract()
                if not t or len(t[0]) < 10:
                    continue
                hi = next((i for i, r in enumerate(t[:3]) if any('結' in nospace(c) and '果' in nospace(c) for c in r)), None)
                if hi is None:
                    continue
                head = [nospace(c) for c in t[hi]]
                rc = next(i for i, c in enumerate(head) if '結' in c and '果' in c)
                nc = next((i for i, c in enumerate(head) if '番号' in c), None)
                tc = next((i for i, c in enumerate(head) if '議案名' in c), None)
                if tc == 0 and rc >= 2 and not head[1]:
                    tc = 1                                  # 左端は区分（人事・条例など）の欄で、件名は2列目（平成27年第2回定例会）
                mcols = [i for i in range(rc + 1, len(head)) if head[i]]
                nxt = [nospace(t[hi + 1][i]) if hi + 1 < len(t) and i < len(t[hi + 1]) else '' for i in mcols]
                if any(nxt) and all(x and x not in SYM and not re.fullmatch(r'[－−\-―ー]', x) and '議長' not in x for x in nxt):   # 氏名が2行に分かれる（平成30年第1回定例会）
                    head = [head[i] + nospace(t[hi + 1][i]) if i in mcols else head[i] for i in range(len(head))]
                    hi += 1
                names = [head[i] for i in mcols]
                if members is None:
                    members = [{'seat': k + 1, 'name': n, 'group': None, 'vacant': False} for k, n in enumerate(names)]
                elif [m['name'] for m in members] != names:
                    return None, None, '同じ資料の中で表ごとに議員の並びが違う', text
                above_no, above_title, _ = label_line_above(pg, tb.bbox[1]) if nc is None else (None, None, None)
                carry, chair_cell = [], {}
                for r in t[hi + 1:]:
                    syms = [nospace(r[i]) if i < len(r) else '' for i in mcols]
                    if not any(syms):
                        txt = [clean(r[i]) for i in range(rc + 1) if i < len(r) and clean(r[i])]
                        if txt:
                            carry.append(r)                     # 件名・結果が上の行にはみ出した（2行の行）
                        continue
                    def col(i):
                        parts = [clean(x[i]) for x in carry + [r] if i is not None and i < len(x) and clean(x[i])]
                        return ''.join(parts)
                    no = col(nc) if nc is not None else (above_no or '')
                    if no and re.fullmatch(r'[0-9０-９]+', no):
                        no = '議案第' + unicodedata.normalize('NFKC', no) + '号'
                    title = col(tc) if tc is not None else (above_title or '')
                    title = re.sub(r'^[「『]|[」』]$', '', title)
                    res = col(rc)
                    votes = {str(k + 1): vote(r[i] if i < len(r) else None, chair_dash) for k, i in enumerate(mcols)}
                    for k, v in votes.items():
                        if v['orig'] and '議長は議決に加わらない' in v['orig']:
                            v['std'] = '議長'
                            chair_cell[k] = v['orig']
                        elif v['orig'] is None and k in chair_cell:          # 結合したマス（上の行の「議長は議決に加わらない」が下の行まで続く）
                            votes[k] = {'orig': chair_cell[k], 'std': '議長'}
                            merged_note[0] = True
                    it = {'no': no, 'title': title, 'result_orig': res or None, 'check': None, 'counts': counts(votes), 'votes': votes}
                    if tc is not None and title and not title.endswith(('について', '予算', '計算書', '会計')):
                        it['check'] = '件名は議会だよりの表の「議案名（一部省略）」のまま（資料で省略されている）'
                    if not no:
                        it['check'] = (it['check'] + '／' if it['check'] else '') + '議案番号が資料の表に無い'
                    m = re.search(r'[（(]\s*(\d+)\s*[：:]\s*(\d+)\s*[）)]', unicodedata.normalize('NFKC', res))
                    if m and (int(m.group(1)), int(m.group(2))) != (it['counts'].get('賛成', 0), it['counts'].get('反対', 0)):
                        it['check'] = (it['check'] + '／' if it['check'] else '') + f'印字の人数（{m.group(1)}：{m.group(2)}）と記号の数が合わない'
                    items.append(it)
                    carry = []
    if not items:
        return None, None, '議員別の表が読めない（文字の層が無い、または表の形が違う）', text
    if merged_note[0]:
        notes.append('議長の欄は「議長は議決に加わらない」と書いた1つの結合したマスで、下の行の議案にも同じ語を入れた')
    if chair_dash:
        notes.append('凡例「－…議長は議決に加わらない」により、「－」を議長とした')
    LAST_NOTES[:] = notes
    return members, items, None, text


LAST_NOTES = []


def main():
    man = {l.split('\t')[3]: l.rstrip('\n').split('\t') for l in open(os.path.join(BASE, 'manifest.tsv'), encoding='utf-8')}
    sessions, report, seen = [], [], set()
    for head, sess, kekka, fn, href, linktext in index_rows():
        if fn in seen:
            continue
        seen.add(fn)
        path = os.path.join(PDF, fn)
        if not os.path.exists(path):
            report.append(f'取得できていない\t{head}{sess}\t{fn}\t{linktext}')
            continue
        if not sess:
            report.append(f'会期名が索引の並びから決まらない\t{head}\t{fn}')
            continue
        label = f'{head}{sess}'
        kt = kekka_titles(kekka)
        old = linktext == '議員別表決結果一覧' or 'kekkagiinnbetu' in fn
        members, items, err, text = (parse_old if old else parse_new)(path, kt)
        if err:
            report.append(f'取り込まず：{err}\t{label}\t{fn}')
            continue
        hm = re.search(r'第[０-９\d]+回(定例会|臨時会)', text[:80])
        if old and hm and unicodedata.normalize('NFKC', hm.group(0)) != sess:
            report.append(f'取り込まず：資料の題（{hm.group(0)}）と索引の会期名（{sess}）が違う\t{label}\t{fn}')
            continue
        for it in items:
            if not old and it['no'] and it['no'] in kt:
                k_title, k_res = kt[it['no']]
                if k_title:
                    it['title_dayori'] = it['title']
                    it['title'] = k_title
                    it['check'] = re.sub(r'件名は議会だよりの表の「議案名（一部省略）」のまま（資料で省略されている）／?', '', it['check'] or '') or None
        row = man.get(fn)
        sha = hashlib.sha256(open(path, 'rb').read()).hexdigest()
        notes = [] if old else list(LAST_NOTES)
        if old and '議長は採決に加わっていません' in text:
            notes.append('資料の注記「議長は採決に加わっていません」。「－」の意味は資料に無く、統一語は付けていない')
        kind = '議員別表決結果一覧（市のサイトのPDF）' if old else '議会だよりの「賛否が分かれた議案」「議員別表決結果一覧」（市のサイトのPDF）'
        sessions.append({
            'label': label, 'year': year_of(head),
            'source': {'file': fn, 'format': 'cell-pdf-table', 'sha256': sha, 'kind': kind, 'fetched_at': '2026-12-03',
                       'page_url': INDEX, 'url': row[2] if row else None, 'kekka_file': kekka},
            'chair_seats': sorted({int(k) for it in items for k, v in it['votes'].items() if v['std'] == '議長'}),
            'notes': notes, 'members': members, 'items': items,
        })
    sessions.sort(key=lambda s: (s['year'], int(re.search(r'第(\d+)回', s['label']).group(1)), '臨時' in s['label']))
    data = {'area_code': '232319', 'council': '田原市議会', 'schema': 'giketsu-v0-draft',
            'granularity': '平成24年第2回定例会〜平成27年第2回定例会は全議案の議員別賛否（平成27年第2回定例会は議会だよりの議員別表決結果一覧）、平成28年以降は賛否が分かれた議案のみ（議会だより）',
            'roster_verified': False,
            'legend_note': '古い形（議員別表決結果一覧）は「○」「×」の記号と「※議長は採決に加わっていません」の注記。「○」は賛成・「×」は反対とした（凡例の文は資料に無いが、議会だより形の凡例「○…賛成 ×…反対」と同じ記号）。'
                           '議会だより形は凡例「○…賛成 ×…反対 －…議長は議決に加わらない」。議会だより形の件名は「議案名（一部省略）」で、同じ会期の会議の結果のPDFに同じ番号の行があればその件名に置き換え、元の字は title_dayori に残した。',
            'sessions': sessions}
    open(OUT, 'w', encoding='utf-8').write(json.dumps(data, ensure_ascii=False, indent=1) + '\n')
    rep = [f'{s["label"]}\t{s["source"]["file"]}\t{len(s["items"])}件\t議員{len(s["members"])}' for s in sessions] + [''] + report
    open(os.path.join(BASE, 'report.txt'), 'w', encoding='utf-8').write('\n'.join(rep) + '\n')
    print('\n'.join(rep))
    print('会期', len(sessions), '議案', sum(len(s['items']) for s in sessions))


if __name__ == '__main__':
    main()
