"""議会だよりの「議案名・・・結果」の列挙（議員別の賛否なし）を取り込む汎用の部品（2026-12-06。御浜町 245615 で作った）。

資料の型：議会だよりの1ページ目付近に、会期ごとの枠（「第2回定例会（令和6年6月4日から6月20日まで）」「第3回臨時会（令和8年7月29日）」）と、
その下に「発議」「議案」「請願」の見出しと、「○議案名・・・可決」の列挙（2段組み）。結果の語は「可決・承認・否決・採択・選任に同意」など。
議会ごとの違いは設定（scripts/giketsu/cfg/dayori_<area_code>.json）に書く：
  area_code, council, pdf_dir, urls（号・URLの TSV）, out, fetched_at, kind, page_url, granularity, legend_note, issue_label（号の呼び方。例「みはま議会だより第{n}号」）
読み方：
  - 行は、段（左右）をページの中ほどの空きで分け、中ほどをまたぐ行（枠の見出し・本文）は全幅の行として、上から読む順に並べる。
  - 会期の枠の見出し＝「第N回 定例会／臨時会（令和Y年…）」。会期名は「令和Y年第N回定例会」。
  - 議案の行＝「○」で始まる。「・・・」の前が件名、後ろが結果（改行して次の行が結果のこともある）。「✍」の注記と、その折り返しは読み飛ばす。
  - 結果が読めない行は結果を空にして check に書く（推定で埋めない。D-25）。
使い方（リポジトリ直下）: python -X utf8 -I scripts\\giketsu\\dayori_list_build.py <area_code>
"""
import hashlib
import json
import os
import re
import sys
import unicodedata

import pdfplumber

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ERA = {'平成': 1988, '令和': 2018}
BUL = '〇○◯'
CATS = ('発議', '議案', '請願', '陳情', '決議')
STOP = ('その他の活動', '一般質問', '議会運営委員会', '全員協議会', '議員の紹介', '特集', '表彰', '議会だより委員会', '常任委員会', '議会活動', '編集後記', '議会報告')


def nf(s):
    return unicodedata.normalize('NFKC', s or '')


def nsp(s):
    return re.sub(r'\s+', '', nf(s))


def rows_of(page):
    """ページの行を読む順に返す。(全幅かどうか, 文字列) のリスト。"""
    w = page.width
    words = page.extract_words(keep_blank_chars=False, use_text_flow=False, x_tolerance=2, y_tolerance=2)
    mid = w / 2
    rows = []
    for wd in sorted(words, key=lambda x: (x['top'], x['x0'])):
        c = (wd['top'] + wd['bottom']) / 2
        r = next((r for r in rows if abs(r['y'] - c) < 3), None)
        if r is None:
            r = {'y': c, 'w': []}
            rows.append(r)
        r['w'].append(wd)
    out, lbuf, rbuf = [], [], []

    def flush():
        out.extend((False, t) for t in lbuf)
        out.extend((False, t) for t in rbuf)
        lbuf.clear()
        rbuf.clear()
    for r in sorted(rows, key=lambda r: r['y']):
        ws = sorted(r['w'], key=lambda x: x['x0'])
        wide = any(x['x0'] < mid - 8 and x['x1'] > mid + 8 for x in ws)
        if not wide and re.match(r'^第\d+回(定例会|臨時会)[（(](令和|平成)', nsp(' '.join(x['text'] for x in ws))):
            wide = True                  # 会期の枠の見出しは1行の全幅（文字の層では左右の段に割れて見える）
        if wide:
            flush()
            out.append((True, ' '.join(x['text'] for x in ws)))
        else:
            lt = ' '.join(x['text'] for x in ws if (x['x0'] + x['x1']) / 2 < mid)
            rt = ' '.join(x['text'] for x in ws if (x['x0'] + x['x1']) / 2 >= mid)
            if lt:
                lbuf.append(lt)
            if rt:
                rbuf.append(rt)
    flush()
    return out


def parse_issue(path):
    """1号を読み、(会期の枠, 件の一覧) を返す。会期名が付かない件は会期 None。"""
    sessions, cur = [], None
    items, pending, note, cat, held, active, last = [], None, False, None, None, False, None

    def add(pd):
        if not pd.get('inact'):         # 一般質問などの見出しの後の「○」で結果が無いものは議案ではない（捨てる）
            (cur['items'] if cur else items).append(pd)
    with pdfplumber.open(path) as pdf:
        for pi, page in enumerate(pdf.pages):
            for wide, line in rows_of(page):
                s = nsp(line)
                if not s:
                    continue
                if held and s[0] in '（(':          # 見出しの「第3回臨時会」と日付の行が別の行
                    s, held = held + s, None
                elif re.fullmatch(r'第\d+回(定例会|臨時会)', s):
                    held = s
                    continue
                else:
                    held = None
                if last is not None:                  # 選挙の結果「・・・A議員、B議員、」は次の行へ続く
                    if s[0] not in BUL + '✍' and not re.fullmatch(r'第\d+回(定例会|臨時会).*', s) and s not in CATS and last['result_orig'].endswith('、'):
                        last['result_orig'] += s
                        continue
                    last = None
                hm = re.match(r'^第(\d+)回(定例会|臨時会)[（(](令和|平成)(\d+|元)年(\d+)月(\d+)日(?:から(?:(\d+)月)?(\d+)日まで)?[）)]', s)
                if hm:
                    if pending:
                        pending['check'] = '機械が結果を見つけられなかった（「・・・」が見つからない）'
                        items.append(pending)
                        pending = None
                    y = 1 if hm.group(4) == '元' else int(hm.group(4))
                    cur = {'label': f'{hm.group(3)}{hm.group(4)}年第{hm.group(1)}回{hm.group(2)}', 'year': ERA[hm.group(3)] + y,
                           'head': hm.group(0), 'single_day': hm.group(7) is None and hm.group(8) is None, 'items': []}
                    sessions.append(cur)
                    cat, note, active = None, False, True
                    continue
                if any(s.startswith(x) for x in STOP) and len(s) < 16:
                    if pending:
                        pending['check'] = '機械が結果を見つけられなかった（見出しの切り替わりまで「・・・」が見つからない）'
                        add(pending)
                        pending = None
                    active = False
                    continue
                if s in CATS:
                    if pending:
                        pending['check'] = '機械が結果を見つけられなかった（「・・・」が見つからない）'
                        add(pending)
                        pending = None
                    cat, note, active = s, False, True
                    teirei = [x for x in sessions if x['label'].endswith('定例会')]
                    if cur and cur['label'].endswith('臨時会') and teirei:
                        cur = teirei[-1]          # 臨時会の枠の中の項目は枠の直後、「発議」「議案」の見出しの列挙は、その号の定例会のもの（御浜町132号）
                    continue
                if s[0] in BUL:
                    if pending:
                        pending['check'] = '機械が結果を見つけられなかった（次の項目が始まるまで「・・・」が見つからない）'
                        add(pending)
                    pending = {'category': cat, 'raw': [s[1:]], 'page': pi + 1, 'inact': not active}
                    note = False
                    line_body = s[1:]
                elif s[0] in '✍㊤⺊' or s.startswith('✍'):
                    note = True
                    continue
                elif pending is None:
                    continue
                else:
                    pending['raw'].append(s)
                    line_body = s
                # 「・・・」があれば結果まで読み切る
                joined = ''.join(pending['raw'])
                if '・・・' in joined:
                    title, res = joined.split('・・・', 1)
                    if res.strip():
                        pending['title'], pending['result_orig'] = title, res.strip()
                        pending['check'] = None
                        (cur['items'] if cur else items).append(pending)
                        last, pending = pending, None
                        note = True
                    else:
                        pending['title'] = title      # 結果は次の行（「・・・」で行が終わる）
                        pending['wait_result'] = True
            if pending and pending.get('wait_result') is None:
                pass
    if pending:
        pending['check'] = '機械が結果を見つけられなかった（号の終わりまで「・・・」が見つからない）'
        add(pending)
    return sessions, items


def main():
    area = sys.argv[1]
    cfg = json.load(open(os.path.join(ROOT, 'scripts', 'giketsu', 'cfg', f'dayori_{area}.json'), encoding='utf-8'))
    pdf_dir = os.path.join(ROOT, cfg['pdf_dir'])
    urls = {}
    for l in open(os.path.join(ROOT, cfg['urls']), encoding='utf-8').read().splitlines():
        if l.strip():
            n, u = l.split('\t')
            urls[int(n)] = u
    sessions, report = {}, []
    for n in sorted(urls):
        fn = os.path.basename(urls[n])
        path = os.path.join(pdf_dir, fn)
        if not os.path.exists(path):
            report.append(f'ファイルが無い\t{n}\t{fn}')
            continue
        sha = hashlib.sha256(open(path, 'rb').read()).hexdigest()
        ss, stray = parse_issue(path)
        for it in stray:
            report.append(f'会期の枠より前の項目（取り込まず）\t{cfg["issue_label"].format(n=n)}\t{nf(it.get("title") or "".join(it["raw"]))[:40]}')
        if not ss:
            report.append(f'会期の枠が見つからない\t{cfg["issue_label"].format(n=n)}\t{fn}')
        for s in ss:
            items = []
            for it in s['items']:
                title = nf(it.get('title') or ''.join(it['raw']))
                d = {'no': '', 'title': title, 'category': it['category'], 'result_orig': nf(it['result_orig']) if it.get('result_orig') else None,
                     'check': it['check']}
                items.append(d)
            if not items:
                report.append(f'項目が無い会期（取り込まず）\t{s["label"]}\t{cfg["issue_label"].format(n=n)}')
                continue
            src = {'file': fn, 'format': 'text-pdf-dayori-list', 'sha256': sha, 'kind': cfg['kind'], 'fetched_at': cfg['fetched_at'],
                   'page_url': cfg.get('page_url'), 'url': urls[n], 'issue': cfg['issue_label'].format(n=n)}
            prev = sessions.get(s['label'])
            if prev:
                same = [it['title'] for it in prev['items']] == [it['title'] for it in items]
                report.append(f'同じ会期が複数の号に載る（{"中身が同じ・後の号は入れず" if same else "中身が違う・先の号を残す"}）\t{s["label"]}\t{prev["source"]["issue"]}／{src["issue"]}')
                continue
            sessions[s['label']] = {'label': s['label'], 'year': s['year'], 'source': src, 'members': [],
                                    'notes': [f'議会だよりの枠の見出し「{s["head"]}」。議会だよりの列挙には議案番号・議決の日付・議員別の賛否が無い。'],
                                    'items': items}
    out_s = sorted(sessions.values(), key=lambda s: (s['year'], s['label']), reverse=True)
    data = {'area_code': area, 'council': cfg['council'], 'schema': 'giketsu-v0-draft', 'granularity': cfg['granularity'],
            'roster_verified': None, 'legend_note': cfg['legend_note'], 'sessions': out_s}
    open(os.path.join(ROOT, cfg['out']), 'w', encoding='utf-8').write(json.dumps(data, ensure_ascii=False, indent=1) + '\n')
    open(os.path.join(os.path.dirname(pdf_dir), 'report.txt'), 'w', encoding='utf-8').write('\n'.join(report) + '\n')
    nc = sum(1 for s in out_s for it in s['items'] if it['check'])
    print('\n'.join(report))
    print('会期', len(out_s), '議案', sum(len(s['items']) for s in out_s), 'check', nc)


if __name__ == '__main__':
    main()
