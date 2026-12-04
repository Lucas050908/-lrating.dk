"""Fælles hjælp til de test, der kører mod en lokal kopi af Supabase (startet med tests/lokal-supabase.sh).
Siden kalder altid den rigtige sides adresse. Testen fanger kaldene og sender dem videre til den lokale kopi, så den rigtige database ikke bliver rørt."""
import os,time
from urllib.parse import urlparse
HOST='bbcegrufmzgfgzxazldr.supabase.co'; PUB='https://'+HOST   # adressen, siden kalder (står også i billedadresser)
def env(*names,default=''):
    for n in names:
        v=(os.environ.get(n) or '').strip().strip('"').strip("'")
        if v: return v
    return default
API=env('API_URL',default='http://127.0.0.1:54321').rstrip('/')
ANON=env('ANON_KEY','PUBLISHABLE_KEY'); SERVICE=env('SERVICE_ROLE_KEY','SECRET_KEY')
MAILS=env('MAILPIT_URL','INBUCKET_URL',default='http://127.0.0.1:54324').rstrip('/')
CORS={'access-control-allow-origin':'*','access-control-allow-headers':'*','access-control-allow-methods':'*','access-control-expose-headers':'*'}
DROP={'host','origin','referer','content-length','accept-encoding','connection'}
log=[]   # hvert kald fra siden: enhed, kald og svar (med fejlteksten, hvis svaret er en fejl)
def fwd(route,req,name=''):
    """Sender et kald fra siden videre til den lokale kopi og giver siden svaret."""
    if req.method=='OPTIONS': return route.fulfill(status=204,headers=CORS)
    h={k:v for k,v in req.headers.items() if k.lower() not in DROP and not k.lower().startswith('sec-')}
    if 'apikey' in h: h['apikey']=ANON   # siden sender den rigtige sides offentlige nøgle. Den lokale kopi har sin egen
    try: r=route.fetch(url=req.url.replace(PUB,API),headers=h)
    except Exception as e:
        log.append(f'{name} {req.method} {urlparse(req.url).path} FEJL {str(e)[:80]}'); return route.abort()
    hd={k:v for k,v in r.headers.items() if k.lower() not in('content-encoding','content-length','transfer-encoding','connection') and not k.lower().startswith('access-control-')}
    body=r.body(); log.append(f'{name} {req.method} {urlparse(req.url).path} -> {r.status}'+('' if r.status<400 else ' '+body[:160].decode(errors='replace')))
    route.fulfill(status=r.status,headers={**hd,**CORS},body=body)
def route_local(context,name=''):
    context.route(PUB+'/**',lambda route,req: fwd(route,req,name))
# Sidens kald bliver kun sendt videre, mens testen står i et kald til Playwright. Derfor ventes der gennem en side (nap) og ikke med time.sleep.
# Ellers står siden stille, mens testen venter på, at den skal gemme noget.
PUMP=[]
def nap(s):
    if PUMP: PUMP[0].wait_for_timeout(int(s*1000))
    else: time.sleep(s)
def wait(fn,sec=35,step=1.0):
    t=time.time(); v=None
    while time.time()-t<sec:
        try: v=fn()
        except Exception: v=None
        if v: return v
        nap(step)
    return v
