"""大台町（244431）：平成26年〜平成30年の会期を、町のページの「議案の概要と議員の賛否」PDF（広報おおだいの議会報告の誌面。画像）から作る（2026-12-10）。

前提：この年は町の「議決の結果」PDF（`result_pdf_build.py` が読む）が無い（平成31年第1回定例会から）。
  先に `python -X utf8 -I scripts/giketsu/result_pdf_build.py 244431` → `python -X utf8 -I scripts/giketsu/oda_votes.py` を実行してから、これを実行する。
資料：誌面を画像にして目で読んで書き写した表 `data/giketsu/transcribe/244431/*.tsv`（1会期1ファイル）。
  - 頭の行（#label など）＝会期名・PDF・ページ・会期の日・前書きの文・表の議員名（議席順）・議長・「上記以外の全議案」の行の記号。
  - 本体＝種別（誌面の見出し「▼議案▲」「▼発議▲」など）・件名（誌面の見出しの字のまま。議案番号は誌面に無い）・結果・記号。
    記号の欄が REST の行は、表に載らない議案で、表の「上記以外の全議案」の行の記号と結果を付ける。
    記号の欄が空の行は、議員別の賛否を付けない（発議・請願・報告など。結果も表に無ければ空）。
    記号の欄が UNAN の行は、表が「賛否の分かれた議案のみ」の号で、表に無い議案。記号は付けず、表の注記（#unan）を check に書く。
    5列目は check（誌面どうしの食い違い・結果の根拠の文など）。
  - 議長は採決に加わらない（表の注記）。議長の列は斜線。
    記号が議員数より1つ多い行は、最後の1つが議長の欄の記号（可否同数の議長裁決。平成28年第4回臨時会・平成30年第4回定例会）。
    「＼」は議員の欄の斜線で、表の注記で除斥と分かるときだけ使う（平成28年第1回定例会の監査委員の選任）。
読み方の決まり（oda_votes.py と同じ）：議席番号は誌面に無いので、seat は表の左からの通し番号。○＝賛成・×＝反対・欠＝欠席。
使い方（リポジトリ直下）: python -X utf8 -I scripts\\giketsu\\oda_old_build.py
"""
import glob
import hashlib
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PATH = os.path.join(ROOT, 'data', 'giketsu', '24', '244431.json')
TDIR = os.path.join(ROOT, 'data', 'giketsu', 'transcribe', '244431')
BASE = os.path.join(ROOT, '_ai-out', 'giketsu-batch', 'mie', '244431')
STD = {'○': '賛成', '×': '反対', '欠': '欠席', '＼': '除斥'}  # ＼＝表の欄の斜線（表の注記で除斥と分かるときだけ使う）
ORIG = {'＼': '斜線'}
OLD_NOTE_HEAD = '　平成26年〜平成30年の会期は'
OLD_NOTE = (OLD_NOTE_HEAD + '、町の「議決の結果」PDFが無いので、町のページの「議案の概要と議員の賛否」PDF（広報おおだいの議会報告の誌面。'
            '画像が主）を目で読んで書き写した（format: image-transcribed）。件名は誌面の見出しの字のままで、議案番号は誌面に無い。'
            '結果は「各議員の賛否」の表の「可」「否」、表の無い号は前書きの「すべて可決」などの文による（check に根拠を書いた）。'
            '表に載らない議案には表の「上記以外の全議案」（「全議案」）の行の記号を付け、発議・請願・報告には付けない。'
            '号によって表が無い・「賛否の分かれた議案のみ」の表のときは、議員別の賛否を付けていない。')
GRANULARITY = '議案×議決結果。議員別の賛否は、広報おおだいの「各議員の賛否」の表がある会期のみ（平成26年〜平成30年の一部の会期と令和7年第4回・令和8年第1回・第3回定例会）'
REST_NOTE = "賛否の表に載らない議案。表の「上記以外の全議案」（号により「上記以外の議案」「全議案」）の行の記号と結果（可）を付けた"


def read(tp):
    head, rows = {}, []
    for ln in open(tp, encoding='utf-8').read().splitlines():
        if ln.startswith('#'):
            k, v = ln[1:].split('\t', 1)
            head[k] = v
        elif ln and not ln.startswith('種別\t'):
            c = ln.split('\t') + ['', '', '', '']
            rows.append(c[:5])
    return head, rows


def build(tp):
    head, rows = read(tp)
    seats = head['seats'].split(',') if head.get('seats') else []      # 賛否の表が無い号（全会一致の臨時会など）は議員の欄を空にする
    nm = len(seats)
    rest = head.get('rest', '')
    assert not rest or len(rest) == nm, (tp, 'rest', len(rest), nm)
    pdf = os.path.join(BASE, 'pdf', head['file'])
    items = []
    for cat, title, res, sym, note in rows:
        it = {'no': None, 'title': title, 'category': cat, 'result_orig': res or None, 'check': note or None}
        if sym == 'UNAN':                      # 表が「賛否の分かれた議案のみ」の号：表に無い議案に記号は付けない（欠席の有無が誌面に無い）
            sym = ''
            it['check'] = '; '.join(x for x in (note, '賛否の表に載らない議案。表の注記「' + head['unan'] + '」。議員ごとの記号は付けない（欠席の有無が誌面に無い）') if x)
        if sym == 'REST':
            assert rest, (tp, title)
            sym = rest
            it['votes_note'] = REST_NOTE
        if sym:
            # 記号が議員数より1つ多いときは、最後の1つが議長の欄の記号（可否同数の議長裁決）
            assert len(sym) in (nm, nm + 1), (tp, title, len(sym), nm)
            casting = sym[nm] if len(sym) == nm + 1 else None
            sym = sym[:nm]
            votes = {str(i + 1): {'orig': ORIG.get(c, c), 'std': STD[c]} for i, c in enumerate(sym)}
            votes[str(nm + 1)] = {'orig': casting, 'std': '議長'}
            cnt = {}
            for v in votes.values():
                cnt[v['std']] = cnt.get(v['std'], 0) + 1
            it['votes'], it['counts'] = votes, cnt
            if casting:
                assert cnt.get('賛成', 0) == cnt.get('反対', 0), (tp, title)
                it['check'] = (f"可否同数（賛成{cnt.get('賛成', 0)}・反対{cnt.get('反対', 0)}）。議長の欄に「{casting}」があり、"
                               "表の注記「可否同数の場合は議長裁決」による議長裁決とみられる（誌面に裁決の文は無い）")
            elif res in ('可', '可決', '採択', '承認') and cnt.get('賛成', 0) <= cnt.get('反対', 0):
                it['check'] = '結果と記号の数が合わない'
        elif not res and not it['check']:
            it['check'] = '誌面に議員別の賛否も結果も無い'
        items.append(it)
    members = [{'seat': i + 1, 'name': n, 'group': None, 'vacant': False} for i, n in enumerate(seats)]
    if seats:
        members.append({'seat': nm + 1, 'name': head['chair'], 'group': None, 'vacant': False, 'role_orig': '議長（表の最後の列。斜線）'})
    return {'label': head['label'], 'year': int(head['year']),
            'source': {'file': head['file'], 'format': 'image-transcribed', 'sha256': hashlib.sha256(open(pdf, 'rb').read()).hexdigest(),
                       'kind': '町のページの「議案の概要と議員の賛否」PDF（広報おおだいの議会報告。画像を目で読んで書き写した）',
                       'fetched_at': '2026-12-07', 'page_url': head['page_url'], 'url': head.get('url'), 'pages': head['pages']},
            'members': members, 'chair_seats': [nm + 1] if seats else [],
            'notes': [f'会期：{head["span"]}。議案の一覧は誌面の「議案の概要」の見出し（議案番号は誌面に無い）。前書き：「{head["lead"]}」',
                      ('誌面に各議員の賛否の表は無い。' if not seats else
                       '議員別の賛否は誌面の「各議員の賛否」の表（議席番号は誌面に無く、seat は表の左からの通し番号）。'
                       + (f'表は賛否の分かれた議案のみ（注記「{head["unan"]}」）。表に載らない議案に議員ごとの記号は付けない。' if head.get('unan')
                          else '表に載らない議案には「上記以外の全議案」の行を付けた（発議・請願・報告には付けない）。')
                       + '議長は採決に加わらない。')] + [x for x in head.get('notes', '').split('｜') if x],
            'items': items, '_date': head['date']}


def main():
    d = json.load(open(PATH, encoding='utf-8'))
    man = {}
    for ln in open(os.path.join(BASE, 'manifest_all.tsv'), encoding='utf-8').read().splitlines():
        c = ln.split('\t')
        if len(c) > 3:
            man[c[3].replace('pdf/', '')] = c[2]
    new = []
    for tp in sorted(glob.glob(os.path.join(TDIR, '*.tsv'))):
        s = build(tp)
        s['source']['url'] = s['source']['url'] or man.get(s['source']['file'])
        new.append(s)
    labels = {s['label'] for s in new}
    assert len(labels) == len(new), '同じ会期の書き写しが2つある'
    old = [s for s in d['sessions'] if s['label'] not in labels]
    clash = [s['label'] for s in d['sessions'] if s['label'] in labels and s['source'].get('format') != 'image-transcribed']
    assert not clash, ('議決の結果PDFの会期と重なる', clash)
    new.sort(key=lambda s: s['_date'], reverse=True)
    for s in new:
        del s['_date']
    d['sessions'] = old + new
    # 一覧の説明に平成26〜30年の書き写しを足す（何度実行しても同じになるように、前に足した文は消してから足す）
    d['legend_note'] = d['legend_note'].split(OLD_NOTE_HEAD)[0] + OLD_NOTE
    d['granularity'] = GRANULARITY
    json.dump(d, open(PATH, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    open(PATH, 'a', encoding='utf-8').write('\n')
    for s in new:
        nv = sum(1 for i in s['items'] if i.get('votes'))
        print(f'{s["label"]}\t項目 {len(s["items"])}\t議員別 {nv}\tcheck {sum(1 for i in s["items"] if i["check"])}')
    print('会期', len(new), '項目', sum(len(s['items']) for s in new))


if __name__ == '__main__':
    main()
