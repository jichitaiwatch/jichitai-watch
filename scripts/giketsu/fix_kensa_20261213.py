"""2026-12-13 の点検の指摘を data/giketsu/21 に反映する。

対象（指摘の番号）：
  1 下呂（212202）1つの欄に複数の議案番号がある行の欠落（令和4年第6回）。以前からの欠落（令和5年第2回・第5回）も足す。
  2・3 高山（212032）第19号の議第35〜43号、第50号の議第101〜104号の欠落。
  4 郡上（212199）平成29年第1回定例会の陳情4号（平成28年）の欠落。
  5 中津川（212067）欠・欠席・退・退席の統一語が空。
  6 高山 第11号・第23号で同じ議案が2行（件名の行と賛否の行）。
  7 中津川・北方（214213）・飛騨（212172）の legend_note。飛騨の4会期の議決日。
  8 海津（212211）議案審議結果から取った会期の出典と、結果の語。
  9 高山 第15号の出典（15-5.pdf の記録）。
足す字は、下の定数に資料（市の公表ページ・PDF）から書き出したもの。推定で埋めない。
関市（212059）・川辺町（215031）は触らない。

使い方（リポジトリ直下）:
  python -X utf8 -I scripts\\giketsu\\fix_kensa_20261213.py            点検（直す箇所の一覧を出すだけ）
  python -X utf8 -I scripts\\giketsu\\fix_kensa_20261213.py --write    書き込む
  --dir <フォルダ> を付けると、data/giketsu/21 の代わりにそのフォルダの JSON を読む（複製で試すとき）。
何度実行しても、直し終えた箇所は変えない。想定と違う箇所は直さず「直さず」と表示する。
"""
import collections
import copy
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

GERO = [('令和4年第6回定例会',
  '議第90号',
  '可決（全会一致）',
  [('議第91号', '令和4年度下呂市国民健康保険事業特別会計（事業勘定）補正予算（第3号）'),
   ('議第92号', '令和4年度下呂市介護保険特別会計（介護サービス事業勘定）補正予算（第3号）'),
   ('議第93号', '令和4年度下呂市介護保険特別会計（保険事業勘定）補正予算（第3号）'),
   ('議第94号', '令和4年度下呂市国民健康保険事業特別会計（診療施設勘定）補正予算（第3号）')],
  '1 下呂の欠落（令和4年第6回）'),
 ('令和4年第6回定例会',
  '議第120号',
  '可決（全会一致）',
  [('議第121号', '令和4年度下呂市国民健康保険事業特別会計（事業勘定）補正予算（第4号）'),
   ('議第122号', '令和4年度下呂市介護保険特別会計（介護サービス事業勘定）補正予算（第4号）'),
   ('議第123号', '令和4年度下呂市介護保険特別会計（保険事業勘定）補正予算（第4号）'),
   ('議第124号', '令和4年度下呂市国民健康保険事業特別会計（診療施設勘定）補正予算（第4号）'),
   ('議第125号', '令和4年度下呂市下呂財産区特別会計補正予算（第2号）'),
   ('議第126号', '令和4年度下呂市水道事業会計補正予算（第3号）'),
   ('議第127号', '令和4年度下呂市下水道事業会計補正予算（第1号）'),
   ('議第128号', '令和4年度下呂市下呂温泉合掌村事業会計補正予算（第3号）'),
   ('議第129号', '令和4年度下呂市立金山病院事業会計補正予算（第2号）')],
  '1 下呂の欠落（令和4年第6回）'),
 ('令和5年第2回定例会',
  '議第6号',
  '可決（全会一致）',
  [('議第7号', '令和4年度下呂市国民健康保険事業特別会計（事業勘定）補正予算（第5号）'),
   ('議第8号', '令和4年度下呂市後期高齢者医療特別会計補正予算（第2号）'),
   ('議第9号', '令和4年度下呂市介護保険特別会計（介護サービス事業勘定）補正予算（第5号）'),
   ('議第10号', '令和4年度下呂市介護保険特別会計（保険事業勘定）補正予算（第5号）'),
   ('議第11号', '令和4年度下呂市国民健康保険事業特別会計（診療施設勘定）補正予算（第5号）'),
   ('議第12号', '令和4年度下呂市下呂財産区特別会計補正予算（第3号）'),
   ('議第13号', '令和4年度下呂市学校給食費特別会計補正予算（第2号）'),
   ('議第14号', '令和4年度下呂市水道事業会計補正予算（第5号）'),
   ('議第15号', '令和4年度下呂市下水道事業会計補正予算（第3号）'),
   ('議第16号', '令和4年度下呂市下呂温泉合掌村事業会計補正予算（第4号）')],
  '参考 下呂の以前からの欠落'),
 ('令和5年第5回定例会', '議第91号', '可決（全会一致）', [('委員会提出議案第4号', '森林環境譲与税の譲与基準の見直しを求める意見書')], '参考 下呂の以前からの欠落'),
 ('令和5年第5回定例会', '委員会提出議案第4号', '可決（賛成多数）', [('発第1号', '愛知淑徳学園飛騨林間学舎「淑友館」の取得に対する決議について')], '参考 下呂の以前からの欠落')]
TAKA19 = {'label': 'ぎかいだより第19号（3月定例会）', 'no': '議第35〜43号', 'after': '議第14〜33号', 'note': '賛否一覧の「議第35〜44号」の行のうち、第35〜43号は、取得した資料に件名が無い。'}
TAKA50 = {'label': 'ぎかいだより第50号（12月定例会）',
 'rows': [('議第101号', '令和4年度高山市一般会計補正予算(第9号)', '原案可決'),
          ('議第102号', '令和4年度高山市介護保険事業特別会計補正予算(第1号)', '原案可決'),
          ('議第103号', '令和4年度高山市下水道事業会計補正予算(第2号)', '原案可決'),
          ('議第104号', '高山市特別職職員の給与に関する条例の一部を改正する条例について', '原案可決')]}
TAKA_MERGE = [('ぎかいだより第11号（3月定例会）', [('議題5号', '議第5号'), ('議題22号', '議第22号'), ('議題23号', '議第23号')]), ('ぎかいだより第23号（3月定例会）', [('発議第1号', '発議1号'), ('発議第2号', '発議2号')])]
TAKA15 = {'label': 'ぎかいだより第15号（3月定例会）',
 'files': [{'file': '15-4.pdf',
            'sha256': '03eeede25e9f2f454116fa42194a580f4f6cc73c4e06c2044b00240f617c975b',
            'url': 'https://www.city.takayama.lg.jp/_res/projects/default_project/_page_/001/005/193/15-4.pdf',
            'page_url': 'https://www.city.takayama.lg.jp/gikai/1004698/1005227/1005193.html'},
           {'file': '15-5.pdf',
            'sha256': '845029d13aa0a9d415cecadc17566228c8aeb384c46e504ae1f0188f911bc254',
            'url': 'https://www.city.takayama.lg.jp/_res/projects/default_project/_page_/001/005/193/15-5.pdf',
            'page_url': 'https://www.city.takayama.lg.jp/gikai/1004698/1005227/1005193.html'}]}
GUJO_STD = {'○': '賛成', '×': '反対', '欠': '欠席', '―': '議長'}
GUJO = {'label': '平成29年第1回定例会',
 'after': '請願1号',
 'item': {'no': '陳情4号(平成28年)',
          'title': '「「高額療養費」「後期高齢者の窓口負担」の見直しにあたり現行制度継続をはかるなど慎重審議を求める意見書」の採択を求める陳情（継続審査）',
          'date': '3月24日',
          'result_orig': '原案不採択',
          'printed_yes': '1',
          'printed_no': '15'},
 'symbols': '×××○××××××××××欠―××'}
NAKA_LEGEND = ('画像PDFの会期（令和5年5月臨時会・令和元年5月臨時会・6月定例会ほか平成21年〜令和4年）は（誌面に会期名が無く、町の一覧のリンクの文字を使った）。',
 '画像PDFの会期（平成21年3月定例会〜令和5年5月臨時会のうち、文字の層が無い会期）は、誌面に会期名の記載が無いため、市の一覧のリンクの文字を会期名にした。')
HOKUTO_LEGEND = ('令和7年第1・2・4回分は画像のため未取込。', '画像のPDFの会期は、紙面を書き写して取り込んだ。')
HIDA_LEGEND = ('4列の表（上程日だけ）の会期は議決日を空にしている。', '表の日付の列が上程日だけの会期（平成28年第3回定例会〜令和3年第2回定例会）と、日付の列に見出しが無く議決日かどうか分からない会期（平成25年第1回定例会〜平成28年第2回臨時会）は、議決日を空にしている。')
HIDA = {'令和4年第6回定例会': {'12月14日': ['議案第114号',
                           '議案第115号',
                           '議案第116号',
                           '議案第117号',
                           '議案第118号',
                           '議案第119号',
                           '議案第120号',
                           '議案第121号',
                           '議案第122号',
                           '議案第123号',
                           '議案第124号',
                           '議案第125号',
                           '議案第126号',
                           '議案第127号',
                           '議案第128号',
                           '議案第129号',
                           '議案第130号',
                           '意見第1号']},
 '令和4年第4回定例会': {'9月6日': ['報告第4号', '議案第93号', '議案第94号'],
                '9月30日': ['議案第95号',
                          '議案第96号',
                          '議案第97号',
                          '議案第98号',
                          '議案第99号',
                          '議案第100号',
                          '議案第101号',
                          '議案第102号',
                          '議案第103号',
                          '議案第104号',
                          '議案第105号',
                          '議案第106号',
                          '議案第107号',
                          '議案第108号',
                          '議案第109号',
                          '議案第110号',
                          '議案第111号',
                          '議案第112号',
                          '認定第1号',
                          '認定第2号',
                          '認定第3号',
                          '認定第4号',
                          '認定第5号',
                          '認定第6号',
                          '認定第7号',
                          '認定第8号',
                          '認定第9号',
                          '認定第10号',
                          '認定第11号',
                          '認定第12号',
                          '認定第13号',
                          '認定第14号']},
 '令和4年第3回定例会': {'令和4年6月7日': ['報告第1号',
                             '報告第2号',
                             '報告第3号',
                             '承認第1号',
                             '承認第2号',
                             '承認第3号',
                             '承認第4号',
                             '承認第5号',
                             '議案第62号',
                             '議案第63号',
                             '議案第64号',
                             '議案第65号',
                             '議案第66号',
                             '議案第67号',
                             '議案第68号',
                             '議案第69号',
                             '議案第70号',
                             '議案第71号',
                             '議案第72号',
                             '議案第73号',
                             '議案第74号',
                             '議案第75号',
                             '議案第76号',
                             '議案第77号',
                             '議案第78号',
                             '議案第79号',
                             '議案第80号',
                             '議案第81号',
                             '議案第82号',
                             '議案第83号',
                             '議案第84号'],
                '令和4年6月22日': ['議案第85号', '議案第86号', '議案第87号', '議案第88号', '議案第89号', '議案第90号', '議案第91号', '議案第92号']},
 '令和4年第2回定例会': {'令和4年2月28日': ['議案第2号', '議案第3号', '議案第4号', '議案第5号', '議案第6号', '議案第7号'],
                '令和4年3月18日': ['議案第8号',
                              '議案第9号',
                              '議案第10号',
                              '議案第11号',
                              '議案第12号',
                              '議案第13号',
                              '議案第14号',
                              '議案第15号',
                              '議案第16号',
                              '議案第17号',
                              '議案第18号',
                              '議案第19号',
                              '議案第20号',
                              '議案第21号',
                              '議案第22号',
                              '議案第23号',
                              '議案第24号',
                              '議案第25号',
                              '議案第26号',
                              '議案第27号',
                              '議案第28号',
                              '議案第29号',
                              '議案第30号',
                              '議案第31号',
                              '議案第32号',
                              '議案第33号',
                              '議案第34号',
                              '議案第35号',
                              '議案第45号',
                              '議案第46号',
                              '議案第47号',
                              '議案第48号',
                              '議案第49号',
                              '議案第50号',
                              '議案第51号',
                              '議案第52号',
                              '議案第53号',
                              '議案第54号',
                              '議案第55号',
                              '議案第56号',
                              '議案第57号',
                              '議案第58号',
                              '発議第1号',
                              '発議第2号',
                              '議案第61号'],
                '令和4年3月10日': ['議案第36号', '議案第37号', '議案第38号', '議案第39号', '議案第40号', '議案第41号', '議案第42号', '議案第43号', '議案第44号'],
                '令和4年3月9日': ['議案第59号', '議案第60号']}}
KAIZU = {'令和8年第3回定例会': {'source': {'file': 'shingikekka080925.pdf',
                           'format': 'text-pdf-table',
                           'sha256': '4c124c1509c98aacb28a596c3aab9094c85902681ff0ea7aa33af6809156b0ed',
                           'kind': '議案審議結果',
                           'fetched_at': '2026-12-12',
                           'page_url': 'https://www.city.kaizu.lg.jp/shisei/0000000712.html',
                           'url': 'https://www.city.kaizu.lg.jp/shisei/cmsfiles/contents/0000000/712/shingikekka080925.pdf'},
                'items': {'発議第3号': ('発議第3号', '賛成多数可決', '令和8年9月25日')}},
 '令和8年第2回臨時会': {'source': {'file': 'shingikekka20260428.pdf',
                           'format': 'text-pdf-table',
                           'sha256': 'a6bdecbd04f67328bec23aa04e3663de4e60b7aeba5ed66e89f633df26097fc0',
                           'kind': '議案審議結果',
                           'fetched_at': '2026-12-12',
                           'page_url': 'https://www.city.kaizu.lg.jp/shisei/0000000712.html',
                           'url': 'https://www.city.kaizu.lg.jp/shisei/cmsfiles/contents/0000000/712/shingikekka20260428.pdf'},
                'items': {'報告5号': ('報告第5号', '賛成多数承認', '令和8年4月28日'), '議案40号': ('議案第40号', '賛成多数可決', '令和8年4月28日')}},
 '令和8年第1回定例会': {'source': {'file': 'shingikekka080323.pdf',
                           'format': 'text-pdf-table',
                           'sha256': 'e022498fbe902e5c737e6880831300f83ccb6b5219c77c2dbcfe27e79a024559',
                           'kind': '議案審議結果',
                           'fetched_at': '2026-12-12',
                           'page_url': 'https://www.city.kaizu.lg.jp/shisei/0000000712.html',
                           'url': 'https://www.city.kaizu.lg.jp/shisei/cmsfiles/contents/0000000/712/shingikekka080323.pdf'},
                'items': {'議案第7号': ('議案第7号', '原案可決(賛成多数)', '令和8年3月23日'),
                          '議案第10号': ('議案第10号', '原案可決(賛成多数)', '令和8年3月23日'),
                          '議案第28号': ('議案第28号', '原案可決(賛成多数)', '令和8年3月23日'),
                          '議案第36号': ('議案第36号', '原案可決(賛成多数)', '令和8年3月23日')}},
 '令和8年第1回臨時会': {'source': {'file': 'shingikekka080129.pdf',
                           'format': 'text-pdf-table',
                           'sha256': '6b4a2fb4aa2472b6d31e5c9df6e87b28a71f023b6be3e5382a5ae376a6fe49f7',
                           'kind': '議案審議結果',
                           'fetched_at': '2026-12-12',
                           'page_url': 'https://www.city.kaizu.lg.jp/shisei/0000000712.html',
                           'url': 'https://www.city.kaizu.lg.jp/shisei/cmsfiles/contents/0000000/712/shingikekka080129.pdf'},
                'items': {'議案第5号': ('議案第5号', '賛成多数可決', '令和8年1月29日'), '議案第6号': ('議案第6号', '賛成多数可決', '令和8年1月29日')}},
 '令和7年第3回定例会': {'source': {'file': 'shingikekka070919.pdf',
                           'format': 'text-pdf-table',
                           'sha256': 'd7a2eac17058fe825b45102e120c69d18aa06231ae6b507737fc1828b5b84453',
                           'kind': '議案審議結果',
                           'fetched_at': '2026-12-12',
                           'page_url': 'https://www.city.kaizu.lg.jp/shisei/0000000712.html',
                           'url': 'https://www.city.kaizu.lg.jp/shisei/cmsfiles/contents/0000000/712/shingikekka070919.pdf'},
                'items': {'議案第57号': ('議案第57号', '原案可決(賛成多数)', '令和7年9月19日'),
                          '議案第59号': ('議案第59号', '原案可決(賛成多数)', '令和7年9月19日'),
                          '議案第63号': ('議案第63号', '同意(賛成多数)', '令和7年9月3日')}}}


class Log:
    def __init__(self):
        self.done = collections.defaultdict(list)     # 指摘 → 直す内容
        self.skip = []

    def fix(self, key, text):
        self.done[key].append(text)

    def no(self, text):
        self.skip.append(text)


def session(d, label, log):
    hit = [s for s in d['sessions'] if s['label'] == label]
    if len(hit) == 1:
        return hit[0]
    log.no(f'{d["area_code"]} {label}: 会期が{len(hit)}件（1件のはず）')
    return None


def index_of(items, no):
    hit = [k for k, i in enumerate(items) if i['no'] == no]
    return hit[0] if len(hit) == 1 else None


def plain(no, title, result):
    return {'no': no, 'title': title, 'date': None, 'result_orig': result, 'check': None}


def counts_of(votes):
    return dict(collections.Counter(v['std'] for v in votes.values() if v['std']))


def legend(d, old, new, log):
    text = d.get('legend_note') or ''
    if old in text:
        d['legend_note'] = text.replace(old, new)
        log.fix('7 legend_note', f'{d["area_code"]}: 「{old[:30]}…」を書き換える')
    elif new not in text:
        log.no(f'{d["area_code"]} legend_note: 直す前の文も直した後の文も無い')


# 指摘1と下呂の以前からの欠落
def fix_gero(d, log):
    for label, after, result, rows, key in GERO:
        s = session(d, label, log)
        if s is None:
            continue
        pos = index_of(s['items'], after)
        if pos is None:
            log.no(f'下呂 {label}: 直前の {after} が無い')
            continue
        for no, title in rows:
            k = index_of(s['items'], no)
            if k is None:
                pos += 1
                s['items'].insert(pos, plain(no, title, result))
                log.fix(key, f'下呂 {label} {no} を足す（{result}）')
            else:
                pos = k
                if (s['items'][k]['title'], s['items'][k]['result_orig']) != (title, result):
                    log.no(f'下呂 {label} {no}: あるが件名か結果が資料と違う')


# 指摘2・3・6・9
def fix_takayama(d, log):
    # 第19号：賛否一覧「議第35〜44号」の行のうち、件名の無い第35〜43号。記号は同じ行から付いた議第44号と同じ。
    s = session(d, TAKA19['label'], log)
    if s is not None and index_of(s['items'], TAKA19['no']) is None:
        src = index_of(s['items'], '議第44号')
        after = index_of(s['items'], TAKA19['after'])
        if src is None or after is None or not s['items'][src].get('votes'):
            log.no('高山 第19号: 議第44号の賛否か、直前の行が無い')
        else:
            s['items'].insert(after + 1, {'no': TAKA19['no'], 'title': None, 'result_orig': None, 'date': None, 'check': None,
                                          'votes': copy.deepcopy(s['items'][src]['votes']), 'counts': dict(s['items'][src]['counts'])})
            s.setdefault('notes', []).append(TAKA19['note'])
            log.fix('2 高山第19号', f'{TAKA19["no"]}（9議案をまとめた1行）を足す')
    # 第50号：一覧表の先頭（見出しの行が無いページ）の4件
    s = session(d, TAKA50['label'], log)
    if s is not None:
        for k, (no, title, result) in enumerate(TAKA50['rows']):
            if index_of(s['items'], no) is None:
                s['items'].insert(k, {'no': no, 'title': title, 'result_orig': result, 'date': None, 'check': None})
                log.fix('3 高山第50号', f'{no} を足す（{result}）')
    # 第11号・第23号：賛否の行（件名なし）を、件名の行にまとめる
    for label, pairs in TAKA_MERGE:
        s = session(d, label, log)
        if s is None:
            continue
        for bare, titled in pairs:
            a, b = index_of(s['items'], bare), index_of(s['items'], titled)
            if a is None and b is not None and s['items'][b].get('votes'):
                continue
            if a is None or b is None:
                log.no(f'高山 {label}: {bare} と {titled} の組が無い')
                continue
            src, dst = s['items'][a], s['items'][b]
            if src.get('title') is not None or not src.get('votes') or (dst.get('votes') and dst['votes'] != src['votes']):
                log.no(f'高山 {label}: {bare} と {titled} が想定の形でない')
                continue
            dst['votes'], dst['counts'] = src['votes'], src['counts']
            del s['items'][a]
            note = f'賛否一覧の「{bare}」は、一覧表に件名が無い。'
            s['notes'] = [n for n in s.get('notes', []) if n != note]
            if bare != titled.replace('第', ''):
                s['notes'].append(f'賛否一覧の「{bare}」は、一覧表の「{titled}」の行にまとめた。')
            log.fix('6 高山の二重の行', f'{label} 「{bare}」の賛否を「{titled}」に移し、件名の無い行を消す')
    # 第15号：賛否一覧のあるファイルも出典に記録する
    s = session(d, TAKA15['label'], log)
    if s is not None and s['source'].get('files') != TAKA15['files']:
        if s['source'].get('file') != TAKA15['files'][0]['file'] or 'files' in s['source']:
            log.no('高山 第15号: 出典が想定の形でない')
        else:
            s['source']['files'] = copy.deepcopy(TAKA15['files'])
            log.fix('9 高山第15号の出典', '15-4.pdf と 15-5.pdf を source.files に記録する')


# 指摘4
def fix_gujo(d, log):
    s = session(d, GUJO['label'], log)
    if s is None or index_of(s['items'], GUJO['item']['no']) is not None:
        return
    after = index_of(s['items'], GUJO['after'])
    names = {str(m['seat']): m['name'] for m in s['members']}
    if after is None or len(names) != len(GUJO['symbols']):
        log.no('郡上 平成29年第1回: 直前の行か議員の数が想定と違う')
        return
    it = dict(GUJO['item'])
    votes = {str(k + 1): {'orig': x, 'std': GUJO_STD[x]} for k, x in enumerate(GUJO['symbols'])}
    it.update({'counts': counts_of(votes), 'votes': votes, 'check': None})
    s['items'].insert(after + 1, it)
    log.fix('4 郡上の陳情', f'{GUJO["label"]} {it["no"]} を足す（{it["result_orig"]}・賛成{it["printed_yes"]}・反対{it["printed_no"]}）')


# 指摘5と中津川の文
def fix_nakatsugawa(d, log):
    std = {'欠': '欠席', '欠席': '欠席', '退': '退席', '退席': '退席'}
    for s in d['sessions']:
        for it in s['items']:
            hit = [v for v in (it.get('votes') or {}).values() if v['std'] is None and v['orig'] in std]
            if not hit:
                continue
            for v in hit:
                v['std'] = std[v['orig']]
            it['counts'] = counts_of(it['votes'])
            log.fix('5 中津川の欠席・退席', f'{s["label"]} {it["no"]}: {len(hit)}欄')
        notes = s.get('notes') or []
        new = [n.replace('町の一覧のリンク', '市の一覧のリンク') for n in notes]
        if new != notes:
            s['notes'] = new
            log.fix('7 中津川の会期の注記（町→市）', s['label'])
    legend(d, *NAKA_LEGEND, log)


def fix_hokuto(d, log):
    legend(d, *HOKUTO_LEGEND, log)


# 指摘7の飛騨：紙面の「報告又議決日」の列の日付
def fix_hida(d, log):
    for label, by_date in HIDA.items():
        s = session(d, label, log)
        if s is None:
            continue
        dates = {no: date for date, nos in by_date.items() for no in nos}
        if sorted(dates) != sorted(i['no'] for i in s['items']):
            log.no(f'飛騨 {label}: 議案番号の一覧が資料と一致しない')
            continue
        for it in s['items']:
            if it.get('date') is None:
                it['date'] = dates[it['no']]
                log.fix('7 飛騨の議決日', f'{label} {it["no"]} {it["date"]}')
            elif it['date'] != dates[it['no']]:
                log.no(f'飛騨 {label} {it["no"]}: 日付が資料と違う（{it["date"]}）')
    legend(d, *HIDA_LEGEND, log)


# 指摘8
def fix_kaizu(d, log):
    for label, c in KAIZU.items():
        s = session(d, label, log)
        if s is None:
            continue
        src = s['source']
        if src.get('file') != c['source']['file']:
            if not str(src.get('kind', '')).startswith('議会だより'):
                log.no(f'海津 {label}: 出典が想定の形でない（{src.get("file")}）')
                continue
            new = dict(c['source'])
            new['dayori_file'] = src['file']
            new['dayori_url'] = src.get('url') or src.get('page_url')
            new['dayori_sha256'] = src['sha256']
            if 'page' in src:
                new['dayori_page'] = src['page']
            s['source'] = new
            log.fix('8 海津の出典', f'{label}: {src["file"]} → {new["file"]}（議会だよりは dayori_* に残す）')
        for old_no, (no, result, date) in c['items'].items():
            k = index_of(s['items'], old_no)
            if k is None:
                k = index_of(s['items'], no)
            if k is None or not s['items'][k].get('votes'):
                log.no(f'海津 {label} {old_no}: 賛否のある行が無い')
                continue
            it = s['items'][k]
            before = (it['no'], it['result_orig'], it['date'])
            if before != (no, result, date):
                it['no'], it['result_orig'], it['date'] = no, result, date
                log.fix('8 海津の結果の語', f'{label} {before[0]} 「{before[1]}」→ {no} 「{result}」（{date}）')
        notes = s.get('notes') or []
        new_notes = [n.replace('資料は画像のPDF（文字の層が無い）', '議会だより（賛否一覧表）は画像のPDF（文字の層が無い）') if n.startswith('資料は') else n
                     for n in notes]
        if new_notes != notes:
            s['notes'] = new_notes
            log.fix('8 海津の注記', label)


FIXES = [('212202', fix_gero), ('212032', fix_takayama), ('212199', fix_gujo), ('212067', fix_nakatsugawa),
         ('214213', fix_hokuto), ('212172', fix_hida), ('212211', fix_kaizu)]


def dump(d, raw):
    """元の書式（indent=1 か詰めた形か、末尾の改行、改行コード）を保つ"""
    body = raw.rstrip('\r\n')
    if '\n' in body:
        text = json.dumps(d, ensure_ascii=False, indent=1)
    else:
        sep = (', ', ': ') if '": ' in body[:200] else (',', ':')
        text = json.dumps(d, ensure_ascii=False, separators=sep)
    if '\r\n' in raw:
        text = text.replace('\n', '\r\n')
    return text + raw[len(body):]


def main(argv):
    write = '--write' in argv
    folder = argv[argv.index('--dir') + 1] if '--dir' in argv else os.path.join(ROOT, 'data', 'giketsu', '21')
    log, outputs = Log(), []
    for code, fn in FIXES:
        path = os.path.join(folder, code + '.json')
        with open(path, encoding='utf-8', newline='') as f:
            raw = f.read()
        d = json.loads(raw)
        before = copy.deepcopy(d)
        fn(d, log)
        if d != before:
            outputs.append((path, dump(d, raw)))
    for key in sorted(log.done):
        print(f'■ {key}: {len(log.done[key])}件')
        for line in log.done[key]:
            print('   ', line)
    for line in log.skip:
        print('直さず:', line)
    print('直す件数', sum(len(v) for v in log.done.values()), '／直さず', len(log.skip), '／変わるファイル', len(outputs))
    if write and outputs:
        for path, text in outputs:
            with open(path, 'w', encoding='utf-8', newline='') as f:
                f.write(text)
        print('書き込んだ')
    elif write:
        print('直す箇所が無いので書き込まない')
    else:
        print('点検だけ（書き込むには --write）')


if __name__ == '__main__':
    main(sys.argv[1:])
