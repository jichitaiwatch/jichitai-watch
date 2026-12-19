"""会派ごとの賛否を、岐阜県議会（210005）と同じ形の votes にする共通部品（2026-12-08）。

形（岐阜県議会と同じ）：votes[会派等の名前] = {'orig': 資料の字, 'std': '賛成'|'反対'|None}
  - 資料の字はそのまま orig に残す。std は、資料の凡例で意味が決まる記号だけに付ける（推定しない・D-25）。
  - 人数つきの字は、印字された数だけを使って、人数ごとの欄に分ける。誰がどちらに投じたかは作らない。
      例（愛知県議会）無所属「○(8人)×(1人)」 → 「無所属（賛成8人）」{orig:'○(8人)', std:'賛成', n:8}、「無所属（反対1人）」{orig:'×(1人)', std:'反対', n:1}
      例（豊田市）  会派「自民クラブ27名」の「27/0」 → 全員が賛成なので「自民クラブ27名」{orig:'27/0', std:'賛成', n:27}
  - 凡例にない字（「継続審査」など）は std を付けず、orig だけ残す。
  - 賛成・反対の対象（議案そのものか議決結果か）は資料ごとに違う。ここでは決めず、データ側の vote_object に記す。
"""
import re
import unicodedata

MARK = {'○': '賛成', '×': '反対'}


def _nf(s):
    return unicodedata.normalize('NFKC', s or '').replace(' ', '')


def from_marks(tally):
    """愛知県議会：{'自民': '○', '無所属': '○(8人)×(1人)', '減税': '継続審査'} → votes"""
    votes = {}
    for group, raw in tally.items():
        v = _nf(raw)
        if v in MARK:
            votes[group] = {'orig': raw, 'std': MARK[v]}
            continue
        # 「○(8人)×(1人)」「○(1人)継続審査(8人)」のように、字（人数）が並ぶ形
        parts = re.findall(r'(○|×|継続審査)\((\d+)人\)', v)
        if parts and ''.join(f'{a}({n}人)' for a, n in parts) == v:
            for a, n in parts:
                std = MARK.get(a)
                label = {'○': '賛成', '×': '反対'}.get(a, a)
                votes[f'{group}（{label}{n}人）'] = {'orig': f'{a}({n}人)', 'std': std, 'n': int(n)}
            continue
        votes[group] = {'orig': raw, 'std': None}
    return votes


def from_ratio(tally):
    """豊田市：{'自民クラブ27名': '27/0'}（賛成/反対の人数）→ votes。割れている会派は人数ごとの欄に分ける"""
    votes = {}
    for group, raw in tally.items():
        v = _nf(raw)
        m = re.fullmatch(r'(\d+)/(\d+)', v)
        if not m:
            votes[group] = {'orig': raw, 'std': None}
            continue
        a, b = int(m.group(1)), int(m.group(2))
        if a and not b:
            votes[group] = {'orig': raw, 'std': '賛成', 'n': a}
        elif b and not a:
            votes[group] = {'orig': raw, 'std': '反対', 'n': b}
        elif a and b:
            votes[f'{group}（賛成{a}人）'] = {'orig': f'{a}/{b}', 'std': '賛成', 'n': a}
            votes[f'{group}（反対{b}人）'] = {'orig': f'{a}/{b}', 'std': '反対', 'n': b}
        else:
            votes[group] = {'orig': raw, 'std': None}
    return votes
