"""関市議会だより「すぱっと」準備号〜第11号の賛否表を作り直す（見開きで同じ文字層が2ページ分あるため重複を除く）。
表の列: 議決結果(◎可決/×否決)・議長(-)・議員21名の○×欠。会期名は各号の発行月と見出しから確定。
使い方: python3 -I seki_build.py <PDFのあるフォルダ> <212059.json>
注意: sessions を丸ごと置き換える。見開きの相手ページを読んで番号などがずれるので、実行した場合は続けて seki_old_build.py --write を実行する。"""
import sys, glob, json, os, re, hashlib, unicodedata
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'adapters'))
import seki
NO = re.compile(r'(議案第|認定第|請願第|承認第|諮問第|市議第|報告第)\s*([0-9０-９]+)\s*号')
KW = re.compile(r'条例|予算|決算|認定|請願|承認|指定|取得|譲渡|意見書|任命|同意|提起|諮問|規約|契約|変更|改正|処分|決議|動議|収益的|歳入|収入額|事業会計')
# 号 -> [(使うページ（偶数側）, 会期)]。発行日: 準備号2024/3 創刊号2024/6 第2号2024/9 … 第11号2026/12
MAP = {'準備号': [(4, '令和5年第4回定例会')], '創刊号': [(8, '令和6年第1回定例会')], '第2号': [(10, '令和6年第1回臨時会'), (6, '令和6年第2回定例会')],
       '第3号': [(6, '令和6年第3回定例会')], '第4号': [(4, '令和6年第4回定例会')], '第5号': [(6, '令和7年第1回定例会')],
       '第6号': [(10, '令和7年第1回臨時会'), (6, '令和7年第2回定例会')], '第7号': [(6, '令和7年第3回定例会')], '第8号': [(4, '令和7年第4回定例会')],
       '第9号': [(8, '令和8年第1回定例会')], '第10号': [(4, '令和8年第1回臨時会'), (6, '令和8年第2回定例会')], '第11号': [(8, '令和8年第3回定例会')]}
def nfk(s): return unicodedata.normalize('NFKC', s)
MARK = re.compile(r'歳入総額|収益的収|当初予算|事業勘定|総務厚生|文教経済|建設環境|予算特別|保険料率|施設経営|戸籍謄本|総合福祉会館に|資格確認書|基礎課税額|後期高齢者支援金|物価高|非核三原則の見直し|食料自給率向上を政府の法的義務とすることを|[0-9０-９][0-9０-９,，.]*(?:億|憶|万円)|関市[^\s]{2,12}管理運営委員会へ')
PAREN = r'(?:\s?[（(][^）)]*[）)])?'
END = re.compile(r'の一部改正|歳入歳出決算の認定|決算の認定|補正予算' + PAREN + r'|予算' + PAREN + r'|の指定(?!管理者)' + PAREN + r'|管理者の指定' + PAREN + r'|の承認' + PAREN + r'|請願|意見書(?!」)|附帯決議|訴えの提起|規約の変更|無償譲渡' + PAREN + r'|取得' + PAREN)
def clean(title):
    t = title; no = None; mark = '◎' in t
    m = NO.search(t)
    if m: no = nfk(m.group(1) + m.group(2) + '号'); t = t[:m.start()] + ' ' + t[m.end():]
    else:
        m = re.search(r'定\s*第\s*([0-9０-９]+)\s*号', t)
        if m: no = nfk('認定第' + m.group(1) + '号'); t = t[:m.start()] + ' ' + t[m.end():]
    t = t.replace('◎', ' ')
    t = re.sub(r'\s+', ' ', t)
    t = re.sub(r'(?<=[^\x00-\x7f]) (?=[^\x00-\x7f])', '', t)   # 字間の空白を除く
    t = re.sub(r'(?<=[^\x00-\x7f]) (?=[^\x00-\x7f])', '', t)
    t = re.sub(r'^ー\s*|\s+ー\s+', ' ', t)   # 議長欄の「ー」だけ除く（長音は残す）
    e = END.search(t)
    if e: t = t[:e.end()]
    else:
        cut = MARK.search(t)
        if cut: t = t[:cut.start()]
    return no, re.sub(r'\s+', ' ', t).strip(' -'), mark
def rows_of(f, pages):
    allr = seki.run(f); out = {}
    for r in allr:
        if r['page'] in pages and len(r['orig']) >= 22 and KW.search(r['title']) and not r['title'].lstrip().startswith(('(', '（')):
            out.setdefault(r['page'], []).append(r)
    return out
def build(D):
    sessions = []
    for key, spec in MAP.items():
        f = [x for x in glob.glob(D + '/*') if ('_' + key.replace('号', '号(')) in os.path.basename(x) or (key == '創刊号' and '創刊号' in x) or (key == '準備号' and '準備号' in x)]
        f = [x for x in glob.glob(D + '/*') if re.search(r'議会だより_%s\(' % key, os.path.basename(x))][0]
        sha = hashlib.sha256(open(f, 'rb').read()).hexdigest()
        pgs = {p for p, _ in spec} | {p + 1 for p, _ in spec}; R = rows_of(f, pgs)
        for p, lab in spec:
            ev = R.get(p, []); od = R.get(p + 1, [])
            if not ev: continue
            items = []
            for i, r in enumerate(ev):
                no, t, mk = clean(r['title'])
                if no is None and i < len(od) and od[i]['orig'] == r['orig']: no, _, _ = clean(od[i]['title'])
                sy = r['orig']
                if len(sy) == 23 and sy[1] in '-ー－': res, vs, names = sy[0], sy[1:], r['names'][1:]
                elif len(sy) == 22 and sy[0] in '-ー－': res, vs, names = ('◎' if mk else None), sy, (r['names'][1:] if len(r['names']) == 23 else r['names'])
                else: continue
                items.append({'no': no, 'title': t or None, 'result_orig': res, '_vs': vs, '_names': names})
            if not items: continue
            nm = [n[1:] if (len(n) == 5 and n[0] == '長') else n for n in items[0]['_names']]
            nm = [{'明幅永典': '幅永典', '関市小森敬直': '小森敬直', '員団猿渡直樹': '猿渡直樹'}.get(n, n) for n in nm]
            ok = []
            for it in items:
                vs = it.pop('_vs')
                if len(vs) != len(nm): print('  行を除外（記号数不一致）', lab, it['title'], len(vs)); continue
                v = {}; c = {}
                for j, sym in enumerate(vs):
                    std = {'○': '賛成', '×': '反対', '欠': '欠席', '-': '議長', 'ー': '議長', '－': '議長'}.get(sym)
                    v[str(j)] = {'orig': sym, 'std': std}; c[std] = c.get(std, 0) + 1
                it['counts'] = c; it['votes'] = v; it['check'] = None; ok.append(it)
            items = ok
            sessions.append({'label': lab, 'issue_label': key if key[0] == '第' else key, 'source': {'file': os.path.basename(f), 'format': 'text-pdf-table', 'sha256': sha, 'page': p, 'kind': '議会だより「賛否の分かれた議案」', 'fetched_at': '2026-11-25'},
                             'members': [{'seat': j + 1, 'name': n} for j, n in enumerate(nm)], 'items': items})
    for s in sessions:
        for it in s['items']: it.pop('_names', None)
    return sessions
if __name__ == '__main__':
    S = build(sys.argv[1])
    for s in S:
        print(s['label'], s['issue_label'], len(s['items']), len(s['members']))
        for it in s['items']: print('   ', it['no'], '|', (it['title'] or '')[:50], '|', it['result_orig'], it['counts'])
    if sys.argv[2] != 'x':
        d = json.load(open(sys.argv[2], encoding='utf-8')); d['sessions'] = S
        d['legend_note'] = d['legend_note'].replace('号数は紙面ファイル名の表記（創刊号・準備号は号数の対応を要確認）。', '会期名は各号の発行月（準備号2024/3・創刊号2024/6・以降3か月ごと）と紙面の見出しで確定。見開きの重複ページは除いた。件名は表の文字から取り、読み切れない行は空。')
        json.dump(d, open(sys.argv[2], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
