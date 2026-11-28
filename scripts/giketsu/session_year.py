"""会期の暦年を決める（議案ページは年ごと。docs/giketsu-ui-design-draft-20261127.md §6-1）。
順序: ①会期の'year'キー ②ラベルの「令和N年/平成N年/西暦」 ③議案の日付（最頻の年）。決められなければ None（推定しない・D-25）。"""
import re
ERA={'令和':2018,'平成':1988,'昭和':1925}
Z=str.maketrans('０１２３４５６７８９','0123456789')
def from_label(label):
    s=label.translate(Z)
    m=re.search(r'(20\d\d)年',s)
    if m: return int(m.group(1))
    m=re.search(r'(令和|平成)(元|\d+)年',s)
    if m: return ERA[m.group(1)]+(1 if m.group(2)=='元' else int(m.group(2)))
    return None
def from_items(items):
    ys={}
    for it in items:
        d=(it.get('date') or '').translate(Z)
        y=from_label(d) or (int(re.match(r'(20\d\d)',d).group(1)) if re.match(r'(20\d\d)',d) else None)
        if y: ys[y]=ys.get(y,0)+1
    return max(ys,key=ys.get) if ys else None
def session_year(s):
    y=s.get('year')
    if isinstance(y,int): return y
    if isinstance(y,str) and y.translate(Z).isdigit(): return int(y.translate(Z))
    return from_label(s['label']) or from_items(s.get('items',[]))
