"""Login med kode på mail, prøvet mod en RIGTIG Supabase, der kører lokalt (GitHub Actions: `supabase start`).
Det er den samme login-motor (GoTrue), PostgREST og Postgres som hos Supabase, med filerne i supabase/ lagt ind.
Mails bliver fanget af den lokale mailfanger (Mailpit), og testen læser koden derfra.
Den rigtige database bliver ikke rørt, og der sendes ingen rigtige mails: testen sender sidens kald videre til den lokale kopi.
Køres på GitHub i jobbet "Login mod Supabases egen motor". Lokalt kræver det Docker og Supabase CLI:
  supabase start  ·  psql "$DB_URL" -f supabase/schema.sql (og 002-006)  ·  python3 -m http.server 8811 &  ·  python3 tests/e2e_konto.py"""
import json,os,re,sys,time,base64,urllib.request,urllib.error
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright
URL=os.environ.get('SITE','http://localhost:8811/')
HOST='bbcegrufmzgfgzxazldr.supabase.co'   # adressen, siden kalder. Testen sender kaldene videre til den lokale kopi
def env(*names,default=''):
    for n in names:
        v=(os.environ.get(n) or '').strip().strip('"').strip("'")
        if v: return v
    return default
API=env('API_URL',default='http://127.0.0.1:54321').rstrip('/')
ANON=env('ANON_KEY','PUBLISHABLE_KEY'); SERVICE=env('SERVICE_ROLE_KEY','SECRET_KEY')
MAILS=env('MAILPIT_URL','INBUCKET_URL',default='http://127.0.0.1:54324').rstrip('/')
FREQ=int(env('MAIL_FREQ',default='3'))   # sekunder mellem to mails til samme bruger (auth.email.max_frequency i supabase/config.toml)
if not ANON or not SERVICE: print('Mangler ANON_KEY og SERVICE_ROLE_KEY fra `supabase status -o env`'); sys.exit(2)
key=lambda k,tok=None: {'apikey':k,**({'Authorization':'Bearer '+(tok or k)} if (tok or k.startswith('ey')) else {})}
R={}
def ok(k,v,info=''):
    R[k]=bool(v); print(('PASS ' if v else 'FAIL ')+k,'' if v else str(info)[:500],flush=True)
def http(url,method='GET',headers=None,body=None):
    data=None; h=dict(headers or {})
    if body is not None: data=json.dumps(body).encode(); h['Content-Type']='application/json'
    try:
        with urllib.request.urlopen(urllib.request.Request(url,method=method,headers=h,data=data),timeout=25) as r:
            t=r.read().decode(errors='replace')
            try: return r.status,(json.loads(t) if t else None)
            except Exception: return r.status,t[:400]
    except urllib.error.HTTPError as e:
        t=e.read().decode(errors='replace')
        try: return e.code,json.loads(t)
        except Exception: return e.code,t[:400]
    except Exception as e: return 0,str(e)
# som serveren (uden om ejer-reglerne): bruges kun til at se efter, hvad der står i databasen
adm=lambda path,method='GET',body=None: http(API+path,method,key(SERVICE),body)
rows=lambda tb,q: (lambda c,d: d if c==200 and isinstance(d,list) else [])(*adm(f'/rest/v1/{tb}?{q}&select=*'))
user=lambda uid: adm('/auth/v1/admin/users/'+uid)
# Sidens kald bliver kun sendt videre til den lokale kopi, mens testen står i et kald til Playwright. Derfor ventes der gennem en side (nap)
# og ikke med time.sleep. Ellers står siden stille, mens testen venter på, at den skal gemme noget.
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
def claims(tok):
    try: p=tok.split('.')[1]; return json.loads(base64.urlsafe_b64decode(p+'='*(-len(p)%4)))
    except Exception: return {}
# --- mailfangeren
def inbox(to):
    c,d=http(MAILS+'/api/v1/messages?limit=200')
    if c!=200 or not isinstance(d,dict): return []
    L=[m for m in d.get('messages',[]) if any((t.get('Address') or '').lower()==to.lower() for t in (m.get('To') or []))]
    return sorted(L,key=lambda m:m.get('Created',''),reverse=True)
def newest(to,n_before,sec=30):
    """Venter på en ny mail til adressen. Giver (emne, tekst, kode)."""
    t=time.time()
    while time.time()-t<sec:
        L=inbox(to)
        if len(L)>n_before:
            c,d=http(MAILS+'/api/v1/message/'+L[0]['ID'])
            if c==200 and isinstance(d,dict):
                txt=re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',d.get('HTML') or '')+' '+(d.get('Text') or ''))
                m=re.search(r'(?<!\d)(\d{6,10})(?!\d)',txt)
                return d.get('Subject',''),txt,(m.group(1) if m else '')
        nap(1)
    return '','',''
# --- siden taler med den lokale kopi
CORS={'access-control-allow-origin':'*','access-control-allow-headers':'*','access-control-allow-methods':'*','access-control-expose-headers':'*'}
DROP={'host','origin','referer','content-length','accept-encoding','connection'}
log=[]
def fwd(route,req,name=''):
    if req.method=='OPTIONS': return route.fulfill(status=204,headers=CORS)
    h={k:v for k,v in req.headers.items() if k.lower() not in DROP and not k.lower().startswith('sec-')}
    if 'apikey' in h: h['apikey']=ANON   # siden sender den rigtige sides offentlige nøgle. Den lokale kopi har sin egen
    try: r=route.fetch(url=req.url.replace('https://'+HOST,API),headers=h)
    except Exception as e:
        log.append(f'{name} {req.method} {urlparse(req.url).path} FEJL {str(e)[:80]}'); return route.abort()
    hd={k:v for k,v in r.headers.items() if k.lower() not in('content-encoding','content-length','transfer-encoding','connection') and not k.lower().startswith('access-control-')}
    body=r.body(); log.append(f'{name} {req.method} {urlparse(req.url).path} -> {r.status}'+('' if r.status<400 else ' '+body[:160].decode(errors='replace')))
    route.fulfill(status=r.status,headers={**hd,**CORS},body=body)
sess=lambda pg: json.loads(pg.evaluate("localStorage.getItem('olrating-sb')") or 'null')
ls=lambda pg: json.loads(pg.evaluate("localStorage.getItem('olrating-v1')") or '{}')
RID=format(int(time.time()),'x'); MAIL=f'lucas{RID}@olrating-test.dk'; K1,K2,K3='k1'+RID,'k2'+RID,'k3'+RID
kb=lambda i,n,me='Lucas':{"beers":[{"id":i,"name":n,"brewery":"Testbryg","style":"Pilsner","abv":5,"size":"33 cl flaske","date":time.strftime('%Y-%m-%d'),"addedBy":"Lucas","img":""}],"reviews":[],"me":me}
errs=[]
with sync_playwright() as p:
    b=p.chromium.launch()
    def ctx(name,state):
        c=b.new_context(viewport={'width':390,'height':844},locale='da-DK',service_workers='block'); c.route(f'https://{HOST}/**',lambda route,req: fwd(route,req,name)); pg=c.new_page(); PUMP.append(pg)
        pg.on('pageerror',lambda e:errs.append(name+': '+str(e)))
        pg.add_init_script("window.confirm=()=>true;if(!localStorage.getItem('olrating-v1'))localStorage.setItem('olrating-v1',%s);"%json.dumps(json.dumps(state))); return pg
    def expire(pg):   # enhedens login er udløbet og skal fornyes. Lageret rettes fra robots.txt, hvor sidens kode ikke kører
        pg.goto(URL+'robots.txt'); pg.evaluate("(()=>{const s=JSON.parse(localStorage.getItem('olrating-sb'));s.expires_at=1;localStorage.setItem('olrating-sb',JSON.stringify(s))})()"); pg.goto(URL+'#profil')
    def code_step(pg):
        pg.click('#acctForm button'); pg.wait_for_selector('#acCode',timeout=20000)
    toast=lambda pg: pg.inner_text('#toast')
    try:
        c,st=http(API+'/auth/v1/settings',headers=key(ANON)); c2,he=http(API+'/auth/v1/health',headers=key(ANON))
        print('STATUS login-motor:',(he or {}).get('version') if isinstance(he,dict) else he,'· indstillinger:',json.dumps({k:st.get(k) for k in('disable_signup','mailer_autoconfirm')} if isinstance(st,dict) else st),flush=True)
        ok('0 den lokale Supabase har anonyme brugere slået til, og en mail skal bekræftes (som den rigtige skal have)',c==200 and st['external']['anonymous_users'] and st['external']['email'] and st['mailer_autoconfirm'] is False,(c,st))
        # --- enhed A: fra anonym bruger til konto
        A=ctx('A',{**kb(K1,'Kontoøl et'),'wish':[K1],'follow':['Sofie']}); A.goto(URL+'#konto-test')
        sA=wait(lambda: sess(A),25); uidA=sA['user']['id']; r1=wait(lambda: rows('beers','id=eq.'+K1))
        ok('1 enheden får en anonym bruger, og dens øl gemmes i databasen',sA['user'].get('is_anonymous') is True and claims(sA['access_token']).get('is_anonymous') is True and r1 and r1[0]['owner']==uidA,(sA['user'],r1))
        hA=key(ANON,sA['access_token'])
        c1,d1=http(API+'/auth/v1/user','PUT',hA,{'email':MAIL}); c2,d2=http(API+'/auth/v1/user','PUT',hA,{'email':MAIL})
        ok('2 beder man om en kode to gange i træk, svarer Supabase 429 med antal sekunder (det, siden tæller ned efter)',c1==200 and c2==429 and re.search(r'after (\d+) second',json.dumps(d2)),(c1,d1,c2,d2))
        old=newest(MAIL,0); nap(FREQ+1)
        n0=len(inbox(MAIL)); A.fill('#acMail',MAIL.upper()); code_step(A); subj,txt,code=newest(MAIL,n0)
        ok('3 siden får sendt en kode på mail med skabelonen fra supabase/mail-skabelon.html',subj=='Din kode til ølrating.dk' and re.fullmatch(r'\d{6}',code or '') and 'Her er din kode' in txt and A.is_disabled('#acAgain'),(subj,code,txt[:200]))
        A.fill('#acCode',old[2] if old[2] and old[2]!=code else '000000'); A.click('#acctCode button'); A.wait_for_timeout(2500); cu,du=user(uidA)
        ok('4 en gammel kode virker ikke, når der er sendt en ny, og siden siger det',A.query_selector('#acCode') is not None and 'passer ikke' in toast(A) and isinstance(du,dict) and du.get('is_anonymous') is True,(toast(A),cu,du))
        A.fill('#acCode',code[:3]+' '+code[3:]); A.click('#acctCode button')
        wait(lambda: (sess(A) or {}).get('user',{}).get('email'),20); s2=sess(A); cl=claims(s2['access_token'])
        A.wait_for_selector('#mp_my_beer',timeout=20000)
        ok('5 koden logger ind: samme bruger-id, nu med mail og ikke længere anonym (heller ikke i det, databasen ser)',s2['user']['id']==uidA and s2['user'].get('email')==MAIL and s2['user'].get('is_anonymous') is False and cl.get('is_anonymous') is False and cl.get('email')==MAIL and 'Logget ind som' in A.inner_text('#acctBox'),(s2['user'],cl))
        A.check('#mp_my_beer'); pr=wait(lambda: rows('mail_prefs','user_id=eq.'+uidA),20)
        ok('6 kontoen kan gemme mailvalg (databasens regler godkender den nye konto)',pr and pr[0]['my_beer'] is True and pr[0]['name']=='Lucas' and pr[0]['lang']=='da',(pr,toast(A)))
        kd=wait(lambda: rows('konto_data','user_id=eq.'+uidA),45)
        ok('7 navn, ønskeliste og dem, man følger, gemmes på kontoen',kd and kd[0]['data'].get('me')=='Lucas' and kd[0]['data'].get('wish')==[K1] and kd[0]['data'].get('follow')==['Sofie'],kd)
        # --- enhed B: logger ind på den samme konto. Dens øl skal følge med
        B=ctx('B',{**kb(K2,'Kontoøl to',me=''),'wish':[K2]}); B.goto(URL+'#konto-test')
        sB=wait(lambda: sess(B),25); uidB=sB['user']['id']; rb=wait(lambda: rows('beers','id=eq.'+K2))
        n0=len(inbox(MAIL)); B.fill('#acMail',MAIL); code_step(B); subj,txt,code=newest(MAIL,n0)
        ok('8 findes mailen i forvejen, får den anden enhed en login-kode med samme skabelon',uidB!=uidA and rb and rb[0]['owner']==uidB and subj=='Din kode til ølrating.dk' and re.fullmatch(r'\d{6}',code or ''),(subj,code,rb,toast(B)))
        B.fill('#acCode',code); B.click('#acctCode button'); wait(lambda: (sess(B) or {}).get('user',{}).get('id')==uidA,20)
        rb=wait(lambda: [r for r in rows('beers','id=eq.'+K2) if r['owner']==uidA],25); cu,du=user(uidB)
        ok('9 samme konto på den anden enhed: dens øl er flyttet over på kontoen, og den anonyme bruger er slettet',sess(B)['user']['id']==uidA and rb and cu==404,(sess(B)['user'],rows('beers','id=eq.'+K2),cu,du,toast(B)))
        lb=wait(lambda: (lambda l: l if l.get('me')=='Lucas' and set(l.get('wish') or [])=={K1,K2} else None)(ls(B)),45)
        ok('10 den nye enhed får navn og ønskeliste fra kontoen, og dens egne lægges til',bool(lb),(ls(B).get('me'),ls(B).get('wish')))
        B.goto(URL+'#beer-'+K1); B.wait_for_selector('#editBeer',timeout=25000); B.click('#editBeer'); B.wait_for_selector('#addForm #bName',timeout=10000); B.fill('#bName','Kontoøl et rettet'); B.click('#addBtn')
        r1=wait(lambda: [r for r in rows('beers','id=eq.'+K1) if r['name']=='Kontoøl et rettet'],35)
        ok('11 den anden enhed kan rette den første enheds øl (databasen godkender kontoen på begge enheder)',bool(r1),(rows('beers','id=eq.'+K1),toast(B)))
        # --- afmeld-linket fra en mail (uden login)
        pr=rows('mail_prefs','user_id=eq.'+uidA); B.goto(URL+'#afmeld-'+(pr[0]['unsub'] if pr else 'x')); B.wait_for_selector('#unsubGo',timeout=10000); B.click('#unsubGo')
        off=wait(lambda: [r for r in rows('mail_prefs','user_id=eq.'+uidA) if not r['my_beer']],20); said=wait(lambda: 'Du er afmeldt' in B.inner_text('#unsubBox'),10,0.3)
        ok('12 afmeld-linket nederst i en mail slår mails fra uden login',bool(off) and said,(rows('mail_prefs','user_id=eq.'+uidA),B.inner_text('#app')[:150]))
        # --- log ud på én enhed
        oldref=sess(B)['refresh_token']; B.goto(URL+'#profil'); B.wait_for_selector('#acOut',timeout=20000); B.click('#acOut'); wait(lambda: (sess(B) or {}).get('user',{}).get('is_anonymous') is True,25)
        cr,dr=http(API+'/auth/v1/token?grant_type=refresh_token','POST',{'apikey':ANON},{'refresh_token':oldref})
        expire(A); a=wait(lambda: (lambda s: s if s and s.get('expires_at',0)>time.time()+120 else None)(sess(A)),25)
        ok('13 Log ud lukker kun den ene enheds login. Den anden er stadig logget ind og kan forny sit login',cr==400 and a and a['user'].get('email')==MAIL and a['user']['id']==uidA,(cr,dr,a and a['user']))
        # --- enhed C: logger ind og vælger "Log ud på alle enheder"
        C=ctx('C',kb(K3,'Kontoøl tre',me='')); C.goto(URL+'#konto-test'); wait(lambda: sess(C),25); wait(lambda: rows('beers','id=eq.'+K3)); nap(FREQ+1)
        n0=len(inbox(MAIL)); C.fill('#acMail',MAIL); code_step(C); code=newest(MAIL,n0)[2]
        C.fill('#acCode',code); C.click('#acctCode button'); wait(lambda: (sess(C) or {}).get('user',{}).get('id')==uidA,20)
        C.wait_for_selector('#acOutAll',timeout=20000); C.click('#acOutAll'); tC=wait(lambda: toast(C) if 'alle enheder' in toast(C) else None,12,0.3) or toast(C); wait(lambda: (sess(C) or {}).get('user',{}).get('is_anonymous') is True,25)
        expire(A); a=wait(lambda: (lambda s: s if s and s['user'].get('is_anonymous') else None)(sess(A)),30)
        try: A.wait_for_selector('#acLost',timeout=10000)
        except Exception: pass
        box=A.inner_text('#acctBox') if A.query_selector('#acctBox') else ''
        ok('14 Log ud på alle enheder lukker også de andre enheders login, og de får det at vide','alle enheder' in tC and a and a['user']['id']!=uidA and 'Du er blevet logget ud af '+MAIL in box and A.input_value('#acMail')==MAIL,(tC,a and a['user'],box[:200]))
        # --- log ind igen og slet kontoen
        nap(FREQ+1); n0=len(inbox(MAIL)); code_step(A); code=newest(MAIL,n0)[2]; A.fill('#acCode',code); A.click('#acctCode button'); wait(lambda: (sess(A) or {}).get('user',{}).get('id')==uidA,20)
        ok('15 man kan logge ind igen bagefter',sess(A)['user']['id']==uidA and 'lost' not in ls(A),(sess(A)['user'],toast(A)))
        A.wait_for_selector('#acDel',timeout=20000); A.click('#acDel'); wait(lambda: (sess(A) or {}).get('user',{}).get('is_anonymous') is True,25)
        cu,du=user(uidA); pr=rows('mail_prefs','user_id=eq.'+uidA); kd=rows('konto_data','user_id=eq.'+uidA); br=rows('beers',f'id=in.({K1},{K2},{K3})')
        ok('16 Slet min konto fjerner login, mailvalg og det, der lå på kontoen. Øllene bliver stående',cu==404 and not pr and not kd and len(br)==3,(cu,du,pr,kd,len(br),toast(A)))
        ok('17 ingen fejl i siden undervejs',not errs,errs[:4])
        ns=sum(1 for l in log if 'POST /auth/v1/signup -> 200' in l); print('STATUS anonyme brugere oprettet af siden:',ns,'(3 enheder, og en ny hver gang en enhed bliver logget ud: B én gang, C én gang, A to gange = 7)')
        ok('18 hver enhed får kun oprettet én anonym bruger ad gangen',ns==7,[l for l in log if 'signup' in l or '/token' in l])
        print('STATUS manual linking er slået FRA i den lokale kopi, og en enhed uden login kunne alligevel blive til en konto')
    except Exception as e:
        ok('testen kørte til ende',False,repr(e)[:400])
        for nm,pg in [(n,v) for n,v in list(locals().items()) if n in('A','B','C')]:
            try: print(f'  {nm}: {pg.evaluate("location.hash")} · besked: {toast(pg)[:120]!r} · side: {pg.inner_text("#app")[:200]!r}')
            except Exception: pass
    finally:
        if not all(R.values()):
            print('--- kald fra siden (enhed, kald, svar):'); print('\n'.join(log[-400:]))
            c,d=http(MAILS+'/api/v1/messages?limit=20'); print('--- mails:',[(m.get('Subject'),[t.get('Address') for t in m.get('To') or []]) for m in (d.get('messages',[]) if isinstance(d,dict) else [])][:10])
        b.close()
print('ALL PASS' if R and all(R.values()) else f'{list(R.values()).count(False)} FAILED of {len(R)}')
sys.exit(0 if R and all(R.values()) else 1)
