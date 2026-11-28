"""高山市 ぎかいだより第35・36号（文字層が無い／文字化けのため表を画像で目視確認）。○賛成 ●反対 ／議長。
使い方: python3 -I takayama_img.py <PDFのあるフォルダ> <212032.json>"""
import sys, glob, json, os, hashlib
N36 = ['石原正裕', '笠原等', '西本泰輝', '松林彰', '中谷省悟', '伊東寿充', '谷村昭次', '西田稔', '沼津光夫', '榎隆司', '山腰恵一', '渡辺甚一', '岩垣和彦', '中筬博之', '倉田博之', '松山篤夫', '上嶋希代子', '車戸明良', '水門義昭', '橋本正彦', '中田清介', '小井戸真人', '谷澤政司', '牛丸尋幸']
N35 = ['伊東寿充', '谷村昭次', '西田稔', '沼津光夫', '榎隆司', '山腰恵一', '渡辺甚一', '北村征男', '岩垣和彦', '中筬博之', '倉田博之', '松山篤夫', '上嶋希代子', '車戸明良', '松葉晴彦', '木本新一', '溝端甚一郎', '水門義昭', '橋本正彦', '中田清介', '藤江久子', '谷澤政司', '今井武男', '牛丸尋幸']
# (号, 会期, ファイル接頭, 名簿, 議長の席, [(議案番号, 件名, 結果, 反対の席(1始まり))])
SP = [(36, '6月定例会', '053', N36, 20, [('議案第51号〜議案第61号', None, None, [])]),
      (35, '3月定例会', '054', N35, 17, [('議案第31号', '平成31年度高山市一般会計予算', '原案可決', [13, 24]), ('議案第40号', '平成31年度高山市水道事業会計予算', '原案可決', [13, 24])])]
def build(D):
    out = []
    for iss, lab, pre, names, ch, rows in SP:
        f = glob.glob(D + '/%s_*' % pre)[0]; items = []
        for no, t, r, xs in rows:
            v = {}; c = {}
            for i, n in enumerate(names, 1):
                o, s = ('／', '議長') if i == ch else (('●', '反対') if i in xs else ('○', '賛成'))
                v[str(i)] = {'orig': o, 'std': s}; c[s] = c.get(s, 0) + 1
            items.append({'no': no, 'title': t, 'result_orig': r, 'counts': c, 'votes': v, 'check': None})
        out.append({'label': 'ぎかいだより第%d号（%s）' % (iss, lab), 'issue': iss, 'source': {'file': os.path.basename(f), 'format': 'image-pdf-table', 'sha256': hashlib.sha256(open(f, 'rb').read()).hexdigest(), 'kind': '議会だより「議案賛否一覧」', 'fetched_at': '2026-11-25'},
                    'members': [{'seat': i + 1, 'name': n} for i, n in enumerate(names)], 'items': items})
    return out
if __name__ == '__main__':
    d = json.load(open(sys.argv[2], encoding='utf-8')); new = build(sys.argv[1]); ks = {x['issue'] for x in new}
    d['sessions'] = sorted([x for x in d['sessions'] if x['issue'] not in ks] + new, key=lambda s: -s['issue'])
    json.dump(d, open(sys.argv[2], 'w', encoding='utf-8'), ensure_ascii=False, indent=1); print(len(d['sessions']))
