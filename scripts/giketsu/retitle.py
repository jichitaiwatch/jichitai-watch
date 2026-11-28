"""件名だけを取り込み直す（賛否は変えない）。直した取り込み部品で読み直し、議案の並び・賛否の記号が既存と一致する会期だけ件名を差し替える。
一致しない会期は差し替えず報告する（推定で合わせない）。使い方は各議会の関数を参照。結果は差分を表示し、--write で保存。"""
import json,sys,os
def apply(path,new_by_label,write,keep_no=False):
    d=json.load(open(path,encoding='utf-8'));changed=0;skipped=[]
    for s in d['sessions']:
        new=new_by_label.get(s['label'])
        if new is None: continue
        old=s['items']
        sig=lambda its:[tuple(v['orig'] for v in (it.get('votes') or {}).values()) for it in its]
        if len(old)!=len(new) or sig(old)!=sig(new):
            skipped.append((s['label'],len(old),len(new)));continue
        for o,n in zip(old,new):
            if (o.get('title') or '')!=n['title']:
                print(f"[{s['label']}] {o.get('no')}\n   旧: {(o.get('title') or '')[:110]}\n   新: {n['title'][:110]}")
                o['title']=n['title'];changed+=1
            if not keep_no and n.get('no') and o.get('no')!=n['no']: o['no']=n['no']
    print('changed',changed,'skipped',skipped)
    if write: json.dump(d,open(path,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
