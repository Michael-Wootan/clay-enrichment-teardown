#!/usr/bin/env python3
"""Contact-email crawler: homepage + contact/legal pages, mailto, Cloudflare decode, [at] obfuscation. Resumable.

Usage:  pip install requests
        python3 crawler.py TARGETS.csv RESULTS.csv SECONDS
TARGETS.csv needs a Domain column and a Website column (any capitalisation).
Re-run the same command to resume: domains already in RESULTS.csv are skipped.
"""
import csv,re,sys,os,time,html
from urllib.parse import urljoin,urlparse
from concurrent.futures import ThreadPoolExecutor,as_completed
import requests
TARGETS,RESULTS,BUDGET=sys.argv[1],sys.argv[2],int(sys.argv[3])
START=time.time()
UA={'User-Agent':'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36','Accept-Language':'de,fr,en;q=0.8'}
EMAIL=re.compile(r'(?<![a-zA-Z0-9._%+-])[a-zA-Z0-9._%+-]{1,64}@[a-zA-Z0-9-]{1,63}(?:\.[a-zA-Z0-9-]{1,63}){0,4}\.[a-zA-Z]{2,24}')
OBF=re.compile(r'(?<![a-zA-Z0-9._%+-])([a-zA-Z0-9._%+-]{2,64}) {0,3}(?:\[at\]|\(at\)|\{at\}|\[arobase\]|\(arobase\)) {0,3}([a-zA-Z0-9-]{1,63}(?: {0,2}(?:\.|\[dot\]|\(dot\)|\[punkt\]|\(punkt\)|\[point\]) {0,2}[a-zA-Z0-9-]{1,63}){1,4})',re.I)
CF=re.compile(r'data-cfemail="([0-9a-f]+)"|/cdn-cgi/l/email-protection#([0-9a-f]+)',re.I)
LINK=re.compile(r'href=["\']([^"\'#]+)["\']',re.I)
WANT=re.compile(r'kontakt|contact|impressum|mentions|legal|imprint|about|ueber|uber-uns|a-propos|apropos|qui-sommes|nous|cgv|agb|datenschutz|privacy|boutique|magasin|filiale|store|shop-finder',re.I)
BADEXT=('.png','.jpg','.jpeg','.gif','.webp','.svg','.css','.js','.woff','.woff2','.ico','.pdf')
BADDOM=re.compile(r'sentry|wixpress|example\.|domain\.|email\.com$|yourdomain|sentry\.io|shopify\.com|godaddy|schema\.org|w3\.org|wordpress\.|gravatar|jimdo|squarespace|cloudflare|googleapis|placeholder|test\.',re.I)
def cfdecode(h):
    try:
        k=int(h[:2],16); return ''.join(chr(int(h[i:i+2],16)^k) for i in range(2,len(h),2))
    except Exception: return ''
def extract(text):
    out=set()
    t=html.unescape(text).replace('%40','@')
    for m in EMAIL.findall(t): out.add(m)
    for a,b in CF.findall(t):
        d=cfdecode(a or b)
        if EMAIL.fullmatch(d or ''): out.add(d)
    for u,d in OBF.findall(t):
        d=re.sub(r'\s*(?:\[dot\]|\(dot\)|\[punkt\]|\(punkt\)|\[point\])\s*','.',d,flags=re.I).replace(' ','')
        e=f'{u}@{d}'
        if EMAIL.fullmatch(e) and len(u)>1: out.add(e)
    good=set()
    for e in out:
        e=e.strip('.').lower()
        if e.endswith(BADEXT) or BADDOM.search(e.split('@')[1]) or len(e)>80: continue
        if re.search(r'\d+x\d*\.|@\dx',e): continue
        good.add(e)
    return good
def get(s,u):
    try:
        r=s.get(u,timeout=(5,8),allow_redirects=True)
        if r.status_code<400 and 'text' in r.headers.get('content-type','text'):
            return r.text[:400000],r.url
    except Exception as ex:
        return None,type(ex).__name__
    return None,f'http{r.status_code}'
def crawl(domain,website):
    if time.time()-START>BUDGET: return None
    s=requests.Session(); s.headers.update(UA)
    emails=set(); pages=0; status='ok'
    start=website if website.startswith('http') else 'https://'+domain
    root=f'https://{domain}/'
    txt,fin=get(s,root)
    if txt is None:
        txt,fin=get(s,'http://'+domain+'/')
    if txt is None:
        txt,fin=get(s,start)
    if txt is None: return domain,'',0,f'unreachable:{fin}'
    pages=1; emails|=extract(txt)
    base=fin; host=urlparse(fin).netloc.replace('www.','')
    cand=[]
    for h in LINK.findall(txt):
        u=urljoin(base,h)
        p=urlparse(u)
        if p.scheme.startswith('http') and p.netloc.replace('www.','')==host and WANT.search(p.path) and not p.path.lower().endswith(BADEXT):
            if u not in cand: cand.append(u)
    for g in ('kontakt','contact','impressum','mentions-legales','pages/contact','policies/legal-notice','policies/contact-information'):
        u=urljoin(base,'/'+g)
        if u not in cand: cand.append(u)
    cand.sort(key=lambda u:(0 if re.search(r'kontakt|contact|impressum|mentions|legal|imprint',u,re.I) else 1,len(u)))
    for u in cand[:6]:
        t,_=get(s,u)
        if t: pages+=1; emails|=extract(t)
    own=[e for e in emails if host.split('.')[-2] in e.split('@')[1]] if '.' in host else []
    return domain,';'.join(sorted(emails)),pages,('ok' if emails else 'no_email')+('|own' if own else '')
done=set()
if os.path.exists(RESULTS):
    with open(RESULTS) as f: done={r['domain'] for r in csv.DictReader(f)}
todo=[]
with open(TARGETS) as f:
    for r in csv.DictReader(f):
        r={k.strip().lower():v for k,v in r.items()}
        d=r.get('domain','').strip(); site=r.get('website') or r.get('website (as listed)') or ''
        if d and d not in done: todo.append((d,site))
new=not os.path.exists(RESULTS)
out=open(RESULTS,'a',newline=''); w=csv.writer(out)
if new: w.writerow(['domain','emails','pages','status'])
n=0
with ThreadPoolExecutor(max_workers=32) as ex:
    futs={}
    for d,site in todo:
        futs[ex.submit(crawl,d,site)]=d
    for fu in as_completed(futs):
        try: row=fu.result()
        except Exception as e: row=(futs[fu],'',0,'error:'+type(e).__name__)
        if row is None: continue
        w.writerow(row); out.flush(); n+=1
print('processed',n,'remaining',len(todo)-n,'elapsed',int(time.time()-START))
