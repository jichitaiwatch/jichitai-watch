"""議決結果（1段目）用の取得（人のPCで実行）。対象＝議員別の賛否が無い15町村市議会（東白川村は停止中のため試行のみ）。
種（シード）＝_ai-out の調査CSV（giketsu-survey-20261110-*・giketsu-history-20261119-*）に書かれた当該議会のURL。
HTMLの種は同じサイト内の議決結果・議会だよりらしいリンクを2階層まで辿り、PDFとHTMLを保存する。
保存先 _ai-out/giketsu-batch/crawl7/<area_code>/ 、ログ crawl7.log。取得済みはスキップ。
使い方: set "PYTHONUTF8=1" && python scripts\\giketsu\\fetch_result15.py"""
import os,re,sys,csv,time,html,ssl,glob,hashlib,urllib.request,urllib.parse
HERE=os.path.dirname(os.path.abspath(__file__))
OUT=os.environ.get('AIOUT') or os.path.join(os.path.dirname(os.path.dirname(HERE)),'_ai-out')
ROOT=os.path.join(OUT,'giketsu-batch','crawl7');os.makedirs(ROOT,exist_ok=True)
LOG=open(os.path.join(ROOT,'crawl7.log'),'a',encoding='utf-8')
CODES={'美濃市':'212075','瑞浪市':'212083','下呂市':'212202','笠松町':'213039','養老町':'213411','関ケ原町':'213624','神戸町':'213811','輪之内町':'213829','安八町':'213837','揖斐川町':'214019','大野町':'214035','池田町':'214043','七宗町':'215040','白川町':'215066','白川村':'216046','東白川村':'215074'}
NOVERIFY=ssl.create_default_context();NOVERIFY.check_hostname=False;NOVERIFY.verify_mode=ssl.CERT_NONE
KEY=re.compile(r'議決|結果|一覧|議案|賛否|だより|dayori|giketsu|kekka|ketsu|teirei|jourei|gian|gikai|kaigi')
def get(u):
    rq=urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0 (jichitai-watch research)'})
    try: return urllib.request.urlopen(rq,timeout=40).read()
    except ssl.SSLError:
        LOG.write(f'NOVERIFY {u}\n');return urllib.request.urlopen(rq,timeout=40,context=NOVERIFY).read()
    except urllib.error.URLError as e:
        if isinstance(e.reason,ssl.SSLError):
            LOG.write(f'NOVERIFY {u}\n');return urllib.request.urlopen(rq,timeout=40,context=NOVERIFY).read()
        raise
def seeds():
    S={c:[] for c in CODES.values()}
    for f in glob.glob(os.path.join(OUT,'giketsu-survey-20261110-*.csv'))+glob.glob(os.path.join(OUT,'giketsu-history-20261119-*.csv'))+glob.glob(os.path.join(OUT,'giketsu-sanpi-20261118-*.csv')):
        if '-sample' in f: continue
        for r in csv.DictReader(open(f,encoding='utf-8-sig')):
            n=(r.get('議会名') or '').replace('議会','')
            c=CODES.get(n)
            if not c: continue
            for v in r.values():
                for u in re.findall(r'https?://[^\s,"、）)]+',v or ''):
                    if u not in S[c]: S[c].append(u)
    return S
def name(i,u,t):
    base=re.sub(r'[\\/:*?"<>|\s]','',t or '')[:30] or hashlib.md5(u.encode()).hexdigest()[:8]
    ext='.pdf' if u.lower().split('?')[0].endswith('.pdf') else '.html'
    return f'{i:03d}_{base}{ext}'
def main():
    S=seeds()
    for code,us in S.items():
        d=os.path.join(ROOT,code);os.makedirs(d,exist_ok=True)
        have={}
        idx=os.path.join(d,'_index.tsv')
        if os.path.exists(idx):
            for l in open(idx,encoding='utf-8'):
                p=l.rstrip('\n').split('\t')
                if len(p)>=2: have[p[1]]=p[0]
        ix=open(idx,'a',encoding='utf-8');n=[len(have)]
        def save(u,t):
            if u in have: return have[u]
            try: b=get(u)
            except Exception as e: LOG.write(f'NG {u} {e}\n');LOG.flush();return None
            if len(b)>40_000_000: LOG.write(f'SKIP大 {u}\n');return None
            f=name(n[0],u,t);open(os.path.join(d,f),'wb').write(b);n[0]+=1;have[u]=f
            ix.write(f'{f}\t{u}\t{t}\n');ix.flush();LOG.write(f'OK {u} -> {code}/{f}\n');LOG.flush();time.sleep(0.4);return f
        queue=[(u,0) for u in us];seen=set(us);pages=0
        while queue and pages<60:
            u,dep=queue.pop(0)
            f=save(u,'')
            if not f or not f.endswith('.html') or dep>=2: continue
            pages+=1
            b=open(os.path.join(d,f),'rb').read()
            try: txt=b.decode('utf-8')
            except UnicodeDecodeError: txt=b.decode('cp932','ignore')
            host=urllib.parse.urlparse(u).netloc
            for m in re.finditer(r'<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>',txt,re.S|re.I):
                l=urllib.parse.urljoin(u,html.unescape(m.group(1)));t=re.sub(r'<[^>]+>','',html.unescape(m.group(2))).strip()
                if urllib.parse.urlparse(l).netloc!=host or l in seen: continue
                if not KEY.search(t+l): continue
                seen.add(l)
                if l.lower().split('?')[0].endswith('.pdf'):
                    if len(have)<400: save(l,t)
                elif len(seen)<150: queue.append((l,dep+1))
        print(code,'files',len(have),'pages',pages,flush=True)
main()
print('完了。次は _ai-out\\giketsu-batch\\crawl7 の中身を Claude に取り込ませてください。')
