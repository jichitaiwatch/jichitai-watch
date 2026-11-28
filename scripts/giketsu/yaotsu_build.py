"""八百津町 議会だより191・198号（名簿・議案名は画像と文字層で確認済み）。記号は文字層の位置から。
使い方: python3 -I yaotsu_build.py <PDFのあるフォルダ> <215058.json>"""
import sys, glob, json, os, hashlib, pdfplumber
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'adapters'))
import yaotsu3
N10 = ['安藤峰行', '赤塚孝博', '後藤香代里', '後藤一夫', '長谷川泰幸', '林俊宏', '舘林久宜', '加藤良治', '山田勉', '三宅和行']
T191 = [('議案第24号', '専決処分した事件の承認について（八百津町税条例の一部を改正する条例）'), ('議案第25号', '専決処分した事件の承認について（八百津町国民健康保険条例の一部を改正する条例）'),
 ('議案第26号', '専決処分した事件の承認について（八百津町国民健康保険税条例の一部を改正する条例）'), ('議案第27号', '専決処分した事件の承認について（八百津町介護保険条例の一部を改正する条例）'),
 ('議案第28号', '専決処分した事件の承認について（令和4年度八百津町一般会計補正予算（第7号））'), ('議案第29号', '専決処分した事件の承認について（令和5年度八百津町一般会計補正予算（第1号））'),
 ('議案第30号', '専決処分した事件の承認について（令和5年度八百津町一般会計補正予算（第2号））'), ('議案第31号', '専決処分した事件の承認について（令和5年度八百津町国民健康保険特別会計補正予算（第1号））'),
 ('議案第32号', '八百津町職員の給与に関する条例の一部を改正する条例について'), ('議案第33号', '地域経済牽引事業の促進による地域の成長発展の基盤強化に関する法律に基づく八百津町固定資産税の特例に関する条例の一部を改正する条例について'),
 ('議案第34号', '令和5年度八百津町一般会計補正予算（第3号）'), ('議案第35号〜第48号', '八百津町農業委員会委員の任命につき同意を求めることについて'),
 ('請願第1号', '森林整備を一層推進するための森林環境譲与税の基準の見直しを求める意見書の提出を求める請願について'), ('議員提出議案第4号', '森林整備を一層推進するための森林環境譲与税の基準の見直しを求める意見書の提出について')]

def sym_rows(f, pg, xs, tol=4):
    p = pdfplumber.open(f).pages[pg - 1]
    ch = [c for c in p.chars if c['text'] in ('〇', '○', '-', '－', '✕', '×') and xs[0] - 5 < c['x0'] < xs[-1] + 6 and c['top'] > 125]
    rows = []
    for c in sorted(ch, key=lambda c: c['top']):
        if rows and abs(c['top'] - rows[-1][0]) < tol: rows[-1][1].append(c)
        else: rows.append([c['top'], [c]])
    return [sorted(r, key=lambda c: c['x0']) for _, r in rows]

def mk(sym, names):
    S = {'〇': '賛成', '○': '賛成', '-': '議長', '－': '議長', '✕': '反対', '×': '反対'}
    v = {}; c = {}
    for i, s in enumerate(sym):   # このファイルの既存形式（添字キー＝membersの並び順）
        v[str(i)] = {'orig': s, 'std': S[s]}; c[S[s]] = c.get(S[s], 0) + 1
    return v, c

def sess(f, pg, label, items):
    return {'label': label, 'source': {'file': os.path.basename(f), 'format': 'text-pdf-table', 'sha256': hashlib.sha256(open(f, 'rb').read()).hexdigest(), 'kind': '議会だより「議案等の審議結果」', 'fetched_at': '2026-11-24', 'page': pg},
            'members': [{'seat': i + 1, 'name': n} for i, n in enumerate(N10)], 'items': items}

def build(D):
    out = []
    f = glob.glob(D + '/*191号*')[0]
    xs = [226, 238, 249, 260, 272, 283, 294, 307, 317, 328]
    rows = sym_rows(f, 5, xs); assert len(rows) == 14 and all(len(r) == 10 for r in rows), [len(r) for r in rows]
    items = []
    for (no, t), r in zip(T191, rows):
        v, c = mk([x['text'] for x in r], N10)
        items.append({'no': no, 'title': t, 'result_orig': '◎', 'counts': c, 'votes': v, 'check': None})
    out.append(sess(f, 5, '八百津町議会だより191号掲載分（令和5年第2回定例会（6月））', items))
    f = glob.glob(D + '/*198号*')[0]
    a = yaotsu3.run(f, 6, 'x'); b = yaotsu3.run(f, 7, 'x')
    items = []
    for s in (a, b):
        for it in s['items']:
            if it['no'].startswith('選'): continue   # 選挙（投票）は賛否の議案ではないため除く
            v = {}; c = {}
            for i, n in enumerate(N10):
                x = it['votes'][str(i)]; v[str(i)] = {'orig': x['orig'], 'std': x['std']}
                if x['std']: c[x['std']] = c.get(x['std'], 0) + 1
            items.append({'no': it['no'], 'title': it['title'], 'result_orig': '◎', 'counts': c, 'votes': v, 'check': it['check']})
    out.append(sess(f, 6, '八百津町議会だより198号掲載分（令和7年第1回定例会（3月））', items))
    return out

if __name__ == '__main__':
    S = build(sys.argv[1]); d = json.load(open(sys.argv[2], encoding='utf-8'))
    d['sessions'] += S
    json.dump(d, open(sys.argv[2], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for s in S: print(s['label'], len(s['items']), [i['counts'] for i in s['items']][:2], [i['check'] for i in s['items'] if i['check']])
