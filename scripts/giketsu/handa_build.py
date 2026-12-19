"""半田市議会（232050）の議決結果を取り込む（2026-12-06）。

資料：市議会サイト「議決結果」のページ（1004481.html）のPDF。新しいものは議決日ごと、古いものは会期ごと。
  表の見出し＝（日程）・議案番号・議案題名・（副題の列）・付託委員会・審議結果。議員別の賛否・会派別の態度は資料に無い。
読み方：
  - PDFの1行目付近「令和７年第７回半田市議会定例会議決結果」から会期名（令和7年第7回定例会）、次の行の「令和７年１２月９日（火）…」から議決日を読む。
  - 見出し行（議案番号と審議結果の列を持つ行）で列を決める。見出しの無い表（次のページの続きなど）は直前の見出しを引き継ぐ。
  - 議案番号の列が空の行は、直前の番号の小項目（決算の「歳入歳出決算 認定」など）。親の行に結果が無く小項目に結果があるときは、親は項目にせず、小項目に parent_title を付ける。
  - 1つのセルに複数の行がまとまって読めてしまう表（見出しが「議案番号承認１承認２…」のように連結）と、画像・文字の無いPDFは取り込まず report.txt に出す（推定で埋めない。D-25）。
使い方（リポジトリ直下）: python -X utf8 -I scripts\\giketsu\\handa_build.py
"""
import hashlib
import json
import os
import re
import sys

import pdfplumber

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from aichipref_build import nf, nsp  # noqa: E402
from handa_rect import read_rect, read_words  # noqa: E402
from handa_images import IMAGES, TEXT_TRANSCRIBED  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CFG = json.load(open(os.path.join(ROOT, 'scripts', 'giketsu', 'cfg', 'handa_232050.json'), encoding='utf-8'))
BASE = os.path.join(ROOT, CFG['dir'])
ERA = {'平成': 1988, '令和': 2018}


def cell(c):
    return re.sub(r'\s*\n\s*', '', nf(c or '')).strip()


def era_year(e, y):
    return ERA[e] + (1 if y == '元' else int(y))


def read_pdf(path, report, fn):
    """(会期名, 議決日の字, [項目]) を返す。読めないときは None。"""
    with pdfplumber.open(path) as pdf:
        text = '\n'.join((pg.extract_text() or '') for pg in pdf.pages)
        head = nf(text)
        m = re.search(r'(令和|平成)(\d+|元)年第(\d+)回半田市議会(定例会|臨時会)?', head)
        label = f'{m.group(1)}{m.group(2)}年第{m.group(3)}回{m.group(4) or ""}' if m else None
        dm = re.findall(r'(?:令和|平成)(?:\d+|元)年\d+月\d+日（[^）]*）[^\n]{0,20}', head)
        date_orig = re.sub(r'\s+', '', dm[0]) if len(dm) == 1 else None
        cols, items, parent = None, [], None
        for pg in pdf.pages:
            for t in pg.extract_tables():
                for row in t:
                    cs = [cell(c) for c in row]
                    if not any(cs):
                        continue
                    if any(nsp(c) == '議案番号' for c in cs) and any(nsp(c) in ('審議結果',) for c in cs):
                        cols = {nsp(c): i for i, c in enumerate(cs) if c}
                        idx_sub = [i for i, c in enumerate(cs) if not c]
                        continue
                    if any(len(c) > 40 and nsp(c).startswith(('議案番号', '議案題名', '審議結果')) for c in cs):
                        return None, 'セルが連結している（見出し行の字が連結）'
                    if cols is None:
                        continue
                    g = lambda k: cs[cols[k]] if k in cols and cols[k] < len(cs) else ''
                    no, title, com, res = g('議案番号'), g('議案題名'), g('付託委員会'), g('審議結果')
                    sub = ''.join(cs[i] for i in idx_sub if i < len(cs))
                    day = g('日程')
                    if not (no or title or sub or res):
                        continue
                    for rr in [res] + [x for x in cs if x == res]:
                        if len(nsp(rr)) > 14 and len(re.findall(r'原案可決|認定|同意|承認|選挙|選任|否決|可決', nsp(rr))) >= 2:
                            return None, 'セルが連結している（審議結果のセルに複数の結果）'
                    if len(nsp(no)) > 12 and re.search(r'\d.*\d.*\d', nsp(no)):
                        return None, 'セルが連結している（番号のセルに複数の番号）'
                    if no:
                        parent = {'no': nsp(no), 'title': title or sub, 'committee': com or None, 'result': res or None, 'subs': [], 'day': day}
                        items.append(parent)
                    elif parent is not None and (sub or title):
                        parent['subs'].append({'title': sub or title, 'committee': com or None, 'result': res or None})
                    elif parent is not None and res and not parent['result']:
                        parent['result'] = res
        if cols is None:
            return None, '表の見出しが見つからない（画像または文字が無い・表の形が違う）'
        return (label, date_orig, items), None


def main():
    man = [l.split('\t') for l in open(os.path.join(BASE, 'manifest.tsv'), encoding='utf-8').read().splitlines() if l.strip()]
    res_pdfs = [r for r in man if r[1].endswith('1004481.html')]
    report, sess = [], {}
    img_files0 = {x[0] for x in IMAGES}
    for r in res_pdfs:
        fn = r[3]
        if fn in img_files0:
            continue
        path = os.path.join(BASE, 'pdf', fn)
        if not os.path.exists(path):
            report.append(f'PDFが無い\t{r[0][:40]}\t{fn}')
            continue
        got, why = read_pdf(path, report, fn)
        for reader in (read_rect, read_words):
            got2, why2 = reader(path)                           # 表として読めない・項目が少ないときは、罫線→語の位置の順で読み直し、項目の多い方を採る
            if got2 is not None and reader is read_words and not all(it['title'] and re.match(r'^(日程\d*追加|[^\d０-９]{0,6}[\d０-９]{0,3}(\(追加\))?)$', it['no']) for it in got2[2]):
                got2 = None                                     # 語の位置の読み方は、題名が空の行・番号らしくない行があれば採らない（折り返しや余計な記号を拾った）
            if got2 is not None and (got is None or not got[2] or len(got2[2]) > len(got[2])):
                got, why = got2, None
            elif got is None:
                why = why + '／' + why2
        if got is None:
            report.append(f'取り込まず：{why}\t{re.sub(chr(10), " ", nf(r[0]))[:50]}\t{fn}')
            continue
        label, date_orig, its = got
        if label and not re.search(r'(定例会|臨時会)$', label):          # PDFの見出しが「第4回半田市議会審議結果」で種別が無いとき、ページの表題から補う
            tm = re.search(r'(定例会|臨時会)', nf(r[0]))
            label = label + tm.group(1) if tm else None
        if not label:
            report.append(f'取り込まず：会期名が読めない\t{nf(r[0])[:50]}\t{fn}')
            continue
        m = re.match(r'(令和|平成)(\d+|元)年', label)
        year = era_year(m.group(1), m.group(2))
        s = sess.setdefault(label, {'year': year, 'files': [], 'items': []})
        s['files'].append({'file': fn, 'sha256': hashlib.sha256(open(path, 'rb').read()).hexdigest(), 'url': r[2], 'page_url': r[1], 'label_orig': nf(r[0])})
        for it in its:
            cat = re.sub(r'[\d０-９]+$', '', it['no']) or '議案'
            subs = [x for x in it['subs'] if x['result']]
            if subs and not it['result']:
                for x in it['subs']:
                    d = {'no': it['no'], 'title': x['title'], 'parent_title': it['title'], 'category': cat, 'committee': x['committee'] or it['committee'],
                         'result_orig': x['result'], 'check': None}
                    if date_orig:
                        d['date_orig'] = date_orig
                    d['source_file'] = fn
                    s['items'].append(d)
            else:
                d = {'no': it['no'], 'title': it['title'], 'category': cat, 'committee': it['committee'], 'result_orig': it['result'], 'check': None}
                if not it['result'] and not cat.endswith('報告'):          # 報告・監査報告は議決の対象でなく審議結果の欄が空（資料のまま）
                    d['check'] = '機械が審議結果を見つけられなかった（資料の審議結果の欄が空）'
                if date_orig:
                    d['date_orig'] = date_orig
                d['source_file'] = fn
                s['items'].append(d)
    for s in sess.values():
        for d in s['items']:
            if d['result_orig']:
                d['result_orig'] = re.sub(r'\s+', '', d['result_orig'])
            m = re.match(r'^(.*?)[（(](全会一致|賛成多数|賛成少数)[）)](※.*)?$', d['result_orig'] or '')
            if m:
                d['result_orig'], d['vote_form_orig'] = m.group(1).strip(), m.group(2)
                if m.group(3):
                    d['result_note_orig'] = m.group(3)
        # 議決日ごとのPDFでは、付託した日の一覧に同じ議案が審議結果の空欄で載り、議決の日のPDFに結果つきで載る。結果つきがあれば空欄の行は落とす
        have = {(d['no'], nsp(d['title'])) for d in s['items'] if d['result_orig']}
        kept, seen = [], set()
        for d in s['items']:
            k = (d['no'], nsp(d['title']))
            if not d['result_orig'] and k in have:
                continue
            if not d['result_orig'] and k in seen:
                continue
            seen.add(k)
            kept.append(d)
        s['items'] = kept
    # 表の読み取りで壊れた箇所の手直し（資料の文字を見て直した）
    s6 = sess['令和6年第8回定例会']
    s6['items'] = [d for d in s6['items'] if not (len(d['no']) > 12 and not d['result_orig'])]       # 題名の折り返し行が議案番号の列に読めた2行
    s6['items'].append({'no': '', 'title': '議員派遣について', 'category': '議案', 'committee': None, 'result_orig': '原案可決', 'check': None, 'date_orig': '令和6年12月20日', 'source_file': 'r61220giketukekka.pdf'})
    for d in sess['令和7年第6回定例会']['items']:
        if d['no'] == '認定1' and d.get('parent_title'):                                                  # 認定1は題名の下に会計名が並ぶ（親の題名が本来の題名）
            d['detail_orig'], d['title'] = d['title'], d.pop('parent_title').split('について')[0] + 'について'
    # 画像・文字の無いPDFを目で読んで書き写した分（handa_images.py）。同じ会期・同じ議案番号で結果が空の行は結果を埋め、無い行は足す
    for fn, label, date_orig, rows in IMAGES:
        path = os.path.join(BASE, 'pdf', fn)
        r = next(x for x in man if x[3] == fn)
        m = re.match(r'(令和|平成)(\d+|元)年', label)
        s = sess.setdefault(label, {'year': era_year(m.group(1), m.group(2)), 'files': [], 'items': []})
        s['files'].append({'file': fn, 'sha256': hashlib.sha256(open(path, 'rb').read()).hexdigest(), 'url': r[2], 'page_url': r[1], 'label_orig': nf(r[0]), 'format': 'text-transcribed' if fn in TEXT_TRANSCRIBED else 'image-transcribed'})
        for no, title, com, res in rows:
            no_s = no or ''
            hit = next((d for d in s['items'] if no and d['no'] == no and not d['result_orig']), None)
            if hit is not None and res:
                hit['result_orig'], hit['check'], hit['source_file'], hit['date_orig'] = res, None, fn, date_orig
                if com and not hit['committee']:
                    hit['committee'] = com
                continue
            if no and any(d['no'] == no and d['result_orig'] for d in s['items']):
                continue
            cat = re.sub(r'[\d０-９]+$', '', no_s) or '議案'
            s['items'].append({'no': no_s, 'title': title, 'category': cat, 'committee': com, 'result_orig': res, 'check': None, 'date_orig': date_orig, 'source_file': fn})
    sessions = []
    for label, s in sess.items():
        f0 = s['files'][0]
        sessions.append({'label': label, 'year': s['year'],
                         'source': {'file': f0['file'], 'format': f0.get('format', 'text-pdf-table'), 'sha256': f0['sha256'], 'kind': '市議会公表「議決結果」のPDF（議決日ごと・会期ごと）',
                                    'fetched_at': CFG['fetched_at'], 'page_url': f0['page_url'], 'url': f0['url'], 'files': s['files']},
                         'members': [], 'notes': ['議員別の賛否・会派別の態度は資料に無い。議決日ごとのPDFは1会期に複数ある（item.source_file）。'], 'items': s['items']})
    sessions.sort(key=lambda x: (x['year'], int(re.search(r'第(\d+)回', x['label']).group(1))), reverse=True)
    data = {'area_code': CFG['area_code'], 'council': CFG['council'], 'schema': 'giketsu-v0-draft', 'granularity': CFG['granularity'],
            'roster_verified': None, 'legend_note': CFG['legend_note'], 'sessions': sessions}
    open(os.path.join(ROOT, CFG['out']), 'w', encoding='utf-8').write(json.dumps(data, ensure_ascii=False, indent=1) + '\n')
    img_files = {x[0] for x in IMAGES}
    report = [x for x in report if x.split('	')[-1] not in img_files]
    open(os.path.join(BASE, 'report.txt'), 'w', encoding='utf-8').write('\n'.join(report) + '\n')
    print('\n'.join(report))
    print('PDF', len(res_pdfs), '会期', len(sessions), '件', sum(len(x['items']) for x in sessions), 'check', sum(1 for x in sessions for it in x['items'] if it['check']))


if __name__ == '__main__':
    main()
