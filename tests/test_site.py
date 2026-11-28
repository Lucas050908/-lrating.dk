"""Hele siden klikket igennem på pc og mobil: tilføj øl, bedøm, ret, søg, del, genstande, temaer, backup, slet med fortryd, offline.
Kør: python3 -m http.server 8811 &  og derefter  python3 tests/test_site.py"""
import json,re,tempfile,base64
import os,sys
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)));sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
URL=os.environ.get('SITE','http://localhost:8811/')
from mock_supabase import Mock,HOST
# Safaris motor (WebKit) melder en forespørgsel, der bliver afbrudt, fordi testen skifter side midt i en synkronisering, som "... due to access control checks".
# Det er ikke en fejl på siden (Chromium og Firefox melder intet), så den besked tæller ikke med i WebKit.
WK_NOISE=lambda t: os.environ.get('BROWSER')=='webkit' and 'due to access control checks' in t
TMP=tempfile.mkdtemp()
from playwright.sync_api import sync_playwright
res=[]
# Et rigtigt foto (1600x1200) tegnes i browseren, så testen ikke kræver ekstra pakker
PHOTO=os.path.join(TMP,'oel.jpg')
def ean_y4m(code,w=640,h=480,frames=10):
    """En lille video (Y4M) med en EAN-13-stregkode i midten, til Chromiums falske kamera."""
    L=['0001101','0011001','0010011','0111101','0100011','0110001','0101111','0111011','0110111','0001011']
    G=['0100111','0110011','0011011','0100001','0011101','0111001','0000101','0010001','0001001','0010111']
    R=['1110010','1100110','1101100','1000010','1011100','1001110','1010000','1000100','1001000','1110100']
    P=['LLLLLL','LLGLGG','LLGGLG','LLGGGL','LGLLGG','LGGLLG','LGGGLL','LGLGLG','LGLGGL','LGGLGL']
    d=[int(x) for x in code]; bits='101'+''.join((L if P[d[0]][i]=='L' else G)[d[1+i]] for i in range(6))+'01010'+''.join(R[d[7+i]] for i in range(6))+'101'
    m=4; x0=(w-len(bits)*m)//2; row=bytearray([235]*w)
    for i,bt in enumerate(bits):
        if bt=='1': row[x0+i*m:x0+i*m+m]=bytes([16])*m
    Y=b''.join(bytes(row) if h//4<y<3*h//4 else bytes([235])*w for y in range(h)); UV=bytes([128])*(w*h//4)
    return f'YUV4MPEG2 W{w} H{h} F10:1 Ip A1:1 C420jpeg\n'.encode()+b''.join(b'FRAME\n'+Y+UV+UV for _ in range(frames))

def make_photo(b):
    pg=b.new_page();d=pg.evaluate("(()=>{const c=document.createElement('canvas');c.width=1600;c.height=1200;const x=c.getContext('2d');x.fillStyle='#284678';x.fillRect(0,0,1600,1200);x.fillStyle='#e6aa28';x.fillRect(600,200,400,900);for(let i=0;i<400;i++){x.fillStyle=`hsl(${i*7},60%,50%)`;x.fillRect((i*37)%1600,(i*53)%1200,30,30)}return c.toDataURL('image/jpeg',.92)})()");open(PHOTO,'wb').write(base64.b64decode(d.split(',')[1]));pg.close()
def check(n,c,x=''):
    res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n,'' if c else x)
def ls(pg): return json.loads(pg.evaluate("localStorage.getItem('olrating-v1')"))
VIEWS=['','#alle','#toplisten','#aarets','#swipe','#buddies','#hjul','#indstillinger','#galleri','#sammenlign','#byttur','#smagning','#venner','#nyt','#stilguide','#profil','#tilfoej','#kalender','#dagbog','#mad','#genstande','#privatliv','#om','#afmeld-00000000-0000-4000-a000-000000000001']
def run(b,name,vw):
    M=Mock(); errs=[]
    c=b.new_context(viewport={'width':vw[0],'height':vw[1]},accept_downloads=True,service_workers='block',locale='da-DK'); c.route(f'https://{HOST}/**',M.handle)
    pg=c.new_page(); pg.on('pageerror',lambda e:None if WK_NOISE(str(e)) else errs.append(str(e)))
    pg.on('console',lambda m:errs.append('console: '+m.text[:200]) if m.type=='error' and not WK_NOISE(m.text) else None)
    pg.add_init_script("window.__sh=[];navigator.share=async d=>{window.__sh.push(d)};window.confirm=()=>true;window.__w=[];window.__wi=[];window.OlratingApp={updateWidget:j=>window.__w.push(j),updateImages:j=>window.__wi.push(j)};")
    T=lambda n,cnd,x='':check(f'[{name}] {n}',cnd,x)
    over=lambda: pg.evaluate('document.documentElement.scrollWidth>innerWidth+1')
    pg.goto(URL); pg.wait_for_timeout(1500)
    T('empty site loads',pg.inner_text('h1')!='' and not errs,errs[:3])
    T('sprog: dansk er standard, og sprogvælgeren og valget i sidefoden findes',pg.evaluate('document.documentElement.lang')=='da' and pg.inner_text('#langCode')=='DA' and pg.is_visible('#langBtn') and pg.evaluate("document.getElementById('langSel').value")=='da' and pg.inner_text('#nav a >> nth=0')=='Alle øl' and not over())
    # --- add a beer through the form
    pg.goto(URL+'#tilfoej'); pg.wait_for_timeout(500)
    pg.click('#addBtn'); pg.wait_for_timeout(300)
    T('add: blocked without image',pg.evaluate('location.hash')=='#tilfoej')
    pg.set_input_files('#bImg',PHOTO); pg.wait_for_timeout(700)
    pg.fill('#bName','Skærgaard Pilsner'); pg.fill('#bBrew','Fanø Bryghus'); pg.fill('#bCity','Fanø')
    pg.select_option('#bStyle','Pilsner'); pg.fill('#bAbv','5,2'); pg.fill('#bIbu','30')
    pg.select_option('#bSize',index=1); pg.fill('#bPrice','25')
    T('add: abv hint updates',pg.inner_text('#abvHint')=='Normal styrke',pg.inner_text('#abvHint'))
    for k in ['look','aroma','taste','feel','overall']: pg.click(f'#addForm .rate[data-k="{k}"] [data-star="4"]')
    # kommatal: minus og plus retter med 0,1. 3,9 og 4,1 giver stadig 4,0 i snit
    pg.click('#addForm .rate[data-k="look"] [data-step="-1"]'); pg.click('#addForm .rate[data-k="aroma"] [data-step="1"]')
    pg.fill('#addForm #rWho','Lucas'); pg.click('#addBtn'); pg.wait_for_timeout(4500)
    h=pg.evaluate('location.hash'); bid=h[6:] if h.startswith('#beer-') else ''
    T('add: lands on beer page',bool(bid) and 'Skærgaard Pilsner' in pg.title(),h)
    s=ls(pg); T('add: saved with shrunk image',len(s['beers'])==1 and len(s['reviews'])==1 and (s['beers'][0]['img'].startswith('idb:') or s['beers'][0]['img'].startswith('https://')),s['beers'][0].get('img','')[:30] if s['beers'] else s)
    T('beer page: score 4,0 and info',pg.inner_text('#bigScore').strip()=='4,0' and 'Fanø Bryghus' in pg.inner_text('.info') and '5,2' in pg.inner_text('.info'),pg.inner_text('#bigScore'))
    T('beer page: image visible',pg.evaluate("[...document.querySelectorAll('img')].some(i=>/^(blob:|https:\\/\\/bbc)/.test(i.src)&&i.naturalWidth>0)"))
    T('sync: beer + image reached database',len(M.t['beers'])==1 and len(M.store)==1,(list(M.t['beers']),list(M.store)))
    sc=s['reviews'][0]['s'] if s['reviews'] else {}; db=[r['data'].get('s',{}) for r in M.t['reviews'].values()]
    T('kommatal: 3,9 og 4,1 er gemt på enheden og i databasen',sc.get('look')==3.9 and sc.get('aroma')==4.1 and sc.get('taste')==4 and db and db[0].get('look')==3.9 and db[0].get('aroma')==4.1,(sc,db))
    R='#revForm .rate[data-k="look"]'; rd=lambda: pg.evaluate("(q)=>{const r=document.querySelector(q),p=r.querySelector('.part');return [r.dataset.v,r.querySelector('.rnv').textContent,[...r.querySelectorAll('[data-star]')].map(b=>b.className).join('|'),p?p.style.getPropertyValue('--f'):'',r.querySelectorAll('[aria-checked=true]').length]}",R)
    pg.click(R+' [data-step="1"]'); v0=rd()
    pg.click(R+' [data-star="4"]'); v4=rd()
    for _ in range(3): pg.click(R+' [data-step="-1"]')
    v1=rd(); T('kommatal: 4 stjerner og tre gange minus giver 3,7 med en delvist fyldt stjerne',v4[:2]==['4','4,0'] and v4[4]==1 and v1==['3.7','3,7','on|on|on|part|','70%',0],(v4,v1))
    T('kommatal: plus uden en karakter starter på 3,0',v0[:2]==['3','3,0'],v0)
    pg.click(R+' [data-star="5"]'); pg.click(R+' [data-step="1"]'); hi=rd(); pg.click(R+' [data-star="1"]'); pg.click(R+' [data-step="-1"]'); lo=rd()
    T('kommatal: kan ikke komme over 5 eller under 1',hi[:2]==['5','5,0'] and lo[:2]==['1','1,0'],(hi,lo))
    # stjernerne er en radiogruppe: én Tab-plads pr. kategori (den valgte stjerne), og pilene, Home og End vælger
    pg.focus(R+' [data-star="1"]')
    for k in ['ArrowRight','ArrowRight','ArrowRight','ArrowLeft','End','ArrowRight','Home','ArrowUp','ArrowUp']: pg.keyboard.press(k)
    kb=rd(); foc=pg.evaluate("document.activeElement.dataset.star"); tabs=pg.evaluate("(q)=>[...document.querySelector(q).querySelectorAll('[data-star]')].map(b=>b.tabIndex).join(',')",R)
    T('stjerner: pile, Home og End vælger, og kun den valgte stjerne kan nås med Tab',kb[:2]==['3','3,0'] and kb[4]==1 and foc=='3' and tabs=='-1,-1,0,-1,-1',(kb,foc,tabs))
    # --- second review
    for k in ['look','aroma','taste','feel','overall']: pg.click(f'#revForm .rate[data-k="{k}"] [data-star="2"]')
    pg.fill('#revForm #rWho','Magnus'); pg.click('#revForm button[type=submit]'); pg.wait_for_timeout(1500)
    pg.goto(URL+'#beer-'+bid); pg.wait_for_timeout(2600)
    T('review: average is 3,0 of 2',pg.inner_text('#bigScore').strip()=='3,0' and len(ls(pg)['reviews'])==2,pg.inner_text('#bigScore'))
    # --- units from beer page
    pg.click('[data-unit]'); pg.wait_for_timeout(300); T('genstand: added from beer page',len(ls(pg)['units'])==1 and abs(ls(pg)['units'][0]['g']-1.1)<0.31,ls(pg)['units'])
    # --- share + card
    pg.click('#shareBtn'); pg.wait_for_timeout(300); T('share: link shared',pg.evaluate('window.__sh.length')==1 and '#beer-' in pg.evaluate('window.__sh[0].url'))
    pg.evaluate("navigator.canShare=undefined")
    with pg.expect_download(timeout=10000) as dl: pg.click('#cardBtn')
    pth=dl.value.path(); T('share card: jpg > 30 kB',os.path.getsize(pth)>30000,os.path.getsize(pth))
    # --- edit beer (name is now Magnus, so switch back to Lucas who added it)
    pg.goto(URL+'#profil'); pg.wait_for_timeout(400); pg.fill('#meName','Lucas'); pg.click('#meForm button'); pg.wait_for_timeout(400)
    pg.goto(URL+'#beer-'+bid); pg.wait_for_timeout(600)
    T('edit: button shown to owner',pg.query_selector('#editBeer') is not None)
    pg.click('#editBeer'); pg.wait_for_timeout(600); pg.fill('#bCity','Nordby'); pg.click('#addBtn'); pg.wait_for_timeout(1200)
    T('edit: city saved, image kept',ls(pg)['beers'][0]['city']=='Nordby' and ls(pg)['beers'][0]['img']!='' and len(ls(pg)['beers'])==1,ls(pg)['beers'][0])
    # --- search
    pg.goto(URL+'#alle'); pg.wait_for_timeout(600)
    cnt=lambda:pg.eval_on_selector_all('#grid .card','e=>e.length')
    r={}
    for q in ['skaergaard','fano','Skærgard','pilsnre','xyzzy']:
        pg.fill('#q',q); pg.wait_for_timeout(250); r[q]=cnt()
    T('search: typos and ae/oe/aa',r=={'skaergaard':1,'fano':1,'Skærgard':1,'pilsnre':1,'xyzzy':0},r)
    pg.fill('#q',''); pg.wait_for_timeout(200)
    # --- findes den allerede? (dubletter)
    pg.goto(URL+'#tilfoej'); pg.wait_for_timeout(400)
    pg.fill('#bName','Skærgard Pilsner'); pg.wait_for_timeout(500)
    vis=pg.is_visible('#dupHint') and 'Skærgaard Pilsner' in pg.inner_text('#dupHint') and pg.get_attribute('#dupHint a','href')=='#beer-'+bid
    pg.fill('#bBrew','Et helt andet bryggeri'); pg.wait_for_timeout(500); other=not pg.is_visible('#dupHint')
    pg.fill('#bBrew',''); pg.fill('#bName','Noget helt nyt'); pg.wait_for_timeout(500)
    T('dublet: forslag ved næsten samme navn, væk ved andet bryggeri eller nyt navn',vis and other and not pg.is_visible('#dupHint') and not over(),(vis,other))
    # --- every view renders without overflow or errors
    bad=[]
    for v in VIEWS+['#beer-'+bid,'#bryggeri-'+'Fan%C3%B8%20Bryghus']:
        pg.goto(URL+v); pg.wait_for_timeout(350)
        if over() or len(pg.inner_text('#app'))<40: bad.append(v)
    T('all views render, no sideways scroll',not bad,bad)
    pg.goto(URL+'#toplisten'); pg.wait_for_timeout(300); T('toplist shows beer','Skærgaard Pilsner' in pg.inner_text('#app'))
    pg.goto(URL+'#galleri'); pg.wait_for_timeout(500); T('gallery shows photo',pg.evaluate("[...document.querySelectorAll('#app img')].some(i=>i.naturalWidth>0)"))
    # billedvisningen dækker hele skærmen: Tab bliver i vinduet (resten er inert), Esc giver fokus tilbage, og telefonens tilbage-knap lukker den uden at forlade galleriet
    pg.focus('.gi >> nth=0'); pg.keyboard.press('Enter'); pg.wait_for_timeout(300); tabs=[]
    for _ in range(8): pg.keyboard.press('Tab'); tabs.append(pg.evaluate("(e=>e===document.body||!!e.closest('#lb'))(document.activeElement)"))
    pg.keyboard.press('Escape'); pg.wait_for_timeout(400); f1=pg.evaluate("document.activeElement.classList.contains('gi')")
    pg.click('.gi >> nth=0'); pg.wait_for_timeout(300); inert=pg.evaluate("document.getElementById('app').inert"); pg.go_back(); pg.wait_for_timeout(600)
    T('billedvisning: Tab bliver i vinduet, Esc giver fokus tilbage, tilbage-knappen lukker den',all(tabs) and f1 and inert and pg.is_hidden('#lb') and pg.evaluate('location.hash')=='#galleri' and not pg.evaluate("document.getElementById('app').inert") and pg.evaluate("document.body.style.overflow")=='',(tabs,f1,inert,pg.evaluate('location.hash')))
    pg.click('.gi >> nth=0'); pg.wait_for_timeout(300); pg.click('#lbs figure >> nth=0 >> [data-lbclose]'); pg.wait_for_timeout(900); h1=pg.evaluate('location.hash'); pg.go_back(); pg.wait_for_timeout(600)
    T('billedvisning: Se øllen åbner øllen, og tilbage fører til galleriet',h1.startswith('#beer-') and pg.is_hidden('#lb') and pg.evaluate('location.hash')=='#galleri',(h1,pg.evaluate('location.hash')))
    pg.goto(URL+'#stilguide'); pg.wait_for_timeout(300); pg.click('[data-brew]'); pg.wait_for_timeout(400); T('brewery page opens',pg.evaluate('location.hash').startswith('#bryggeri-') and 'Fanø Bryghus' in pg.inner_text('h2'))
    pg.goto(URL+'#dagbog'); pg.wait_for_timeout(300); T('diary lists my beer','Skærgaard' in pg.inner_text('#app'))
    # --- genstand-tæller
    pg.goto(URL+'#genstande'); pg.wait_for_timeout(300); pg.click('.gq button >> nth=0'); pg.wait_for_timeout(200)
    pg.fill('#uCl','50'); pg.fill('#uAbv','7,5'); pg.click('#unitForm button'); pg.wait_for_timeout(300)
    tot=round(sum(u['g'] for u in ls(pg)['units']),1); T('genstande: sum shown',pg.inner_text('.gbig .big >> nth=0').strip()==str(tot).replace('.',',').replace(',0',''),(pg.inner_text('.gbig .big >> nth=0'),tot))
    pg.click('[data-delunit] >> nth=0'); pg.wait_for_timeout(200); n=len(ls(pg)['units']); pg.click('#clearUnits'); pg.wait_for_timeout(200)
    T('genstande: remove one and reset',n==2 and len(ls(pg)['units'])==0,n)
    T('genstande: never sent to database',not any('unit' in l.lower() for l in M.log) and 'units' not in json.dumps(M.t))
    # --- themes
    pg.select_option('#seasonSel','jul'); pg.wait_for_timeout(300)
    T('tema: sæson kan skiftes, og der er intet valg af lyst tema',ls(pg)['season']=='jul' and pg.query_selector('#modeSel') is None); pg.select_option('#seasonSel','auto')
    # --- backup, wipe, restore
    pg.goto(URL+'#profil'); pg.wait_for_timeout(400)
    T('profile: shows connected','Forbundet' in pg.inner_text('.sbst') and 'Ikke' not in pg.inner_text('.sbst'),pg.inner_text('.sbst')[:30])
    with pg.expect_download(timeout=10000) as dl: pg.click('#exportBtn')
    bk=os.path.join(TMP,'backup-'+name+'.json'); dl.value.save_as(bk); B=json.load(open(bk))
    T('backup: has beers, reviews, embedded photo',len(B['beers'])==1 and len(B['reviews'])==2 and B['beers'][0]['img'].startswith('data:image/'),B['beers'][0]['img'][:30])
    # --- ret en gammel bedømmelse fra profilen
    pg.click('[data-goedit] >> nth=0'); pg.wait_for_timeout(900)
    rid=pg.get_attribute('#revForm','data-edit') or ''; old=[r for r in ls(pg)['reviews'] if r['id']==rid]
    T('profil: Ret åbner øllens side med bedømmelsen klar',pg.evaluate('location.hash').startswith('#beer-') and pg.inner_text('#rateTitle')=='Ret din anmeldelse' and old and pg.input_value('#rText')==(old[0].get('text') or ''),(pg.evaluate('location.hash'),pg.inner_text('#rateTitle'),rid))
    pg.fill('#rText','Rettet fra profilen'); pg.click('#editX'); pg.wait_for_timeout(400)
    T('profil: Fortryd ændringer gemmer ingenting og går tilbage til Min profil',[r.get('text') for r in ls(pg)['reviews'] if r['id']==rid]==[old[0].get('text')] and pg.evaluate('location.hash')=='#profil',pg.evaluate('location.hash'))
    pg.goto(URL+'#profil'); pg.wait_for_timeout(400); pg.click('[data-goedit] >> nth=0'); pg.wait_for_timeout(900)
    pg.fill('#rText','Rettet fra profilen'); pg.click('#revForm button[type=submit]'); pg.wait_for_timeout(1200)
    nw=[r for r in ls(pg)['reviews'] if r['id']==rid]
    T('profil: efter en rettelse kommer man tilbage til Min profil',pg.evaluate('location.hash')=='#profil',pg.evaluate('location.hash'))
    T('profil: rettet bedømmelse er gemt med samme id og dato',nw and nw[0]['text']=='Rettet fra profilen' and nw[0].get('edited')==1 and nw[0]['date']==old[0]['date'] and len(ls(pg)['reviews'])==2,nw)
    pg.goto(URL+'#beer-'+bid); pg.wait_for_timeout(600)
    nt=pg.inner_text('#myRevNote') if pg.query_selector('#myRevNote') else ''
    pg.click('#myRevNote [data-edit]'); pg.wait_for_timeout(700)
    T('øllens side: siger at du har bedømt den, og knappen åbner rettelsen','allerede bedømt' in nt and pg.inner_text('#rateTitle')=='Ret din anmeldelse' and pg.is_hidden('#myRevNote'),nt)
    # foto på en rettet bedømmelse: vises, når man retter, og kan fjernes igen
    pg.set_input_files('#rImg',PHOTO); pg.wait_for_timeout(700); pg.click('#revForm button[type=submit]'); pg.wait_for_timeout(1500)
    rimg=[r.get('img') for r in ls(pg)['reviews'] if r['id']==rid]
    pg.wait_for_timeout(9000); st1=len(M.store)
    pg.goto(URL+'#beer-'+bid); pg.wait_for_timeout(700); pg.click('#myRevNote [data-edit]'); pg.wait_for_timeout(700)
    T('ret: fotoet fra bedømmelsen vises, og kan fjernes',rimg and rimg[0] and pg.query_selector('#rImgPrev img') is not None and pg.query_selector('#rmRImg') is not None,rimg)
    pg.click('#rmRImg'); pg.wait_for_timeout(300); pg.click('#revForm button[type=submit]'); pg.wait_for_timeout(1500)
    pg.wait_for_timeout(9000)
    T('ret: fjernet foto er væk fra bedømmelsen og fra databasens lager',[r.get('img') for r in ls(pg)['reviews'] if r['id']==rid]==[''] and st1==2 and len(M.store)==1,(st1,len(M.store)))
    me0=ls(pg)['me']; pg.evaluate("()=>{const x=JSON.parse(localStorage.getItem('olrating-v1'));x.me='Helt Andet Navn';localStorage.setItem('olrating-v1',JSON.stringify(x))}")
    pg.goto(URL+'#profil'); pg.reload(); pg.wait_for_timeout(900)
    nn=pg.eval_on_selector_all('[data-goedit]','e=>e.length'); txt=pg.inner_text('#app')
    T('profil: dine bedømmelser under et gammelt navn står der stadig og kan rettes',nn>=1 and 'under et andet navn' in txt,(nn,me0))
    pg.click('[data-goedit] >> nth=0'); pg.wait_for_timeout(900); pg.click('#revForm button[type=submit]'); pg.wait_for_timeout(900)
    T('ret: at gemme en rettelse skifter ikke dit navn',ls(pg)['me']=='Helt Andet Navn' and any(r['who']==me0 for r in ls(pg)['reviews']),ls(pg)['me'])
    pg.evaluate("n=>{const x=JSON.parse(localStorage.getItem('olrating-v1'));x.me=n;localStorage.setItem('olrating-v1',JSON.stringify(x))}",me0); pg.reload(); pg.wait_for_timeout(700)
    pg.goto(URL+'#profil'); pg.wait_for_timeout(600); nb=pg.eval_on_selector_all('#myBeers [data-editbeer]','e=>e.length'); pg.click('#myBeers [data-editbeer]'); pg.wait_for_timeout(800)
    T('profil: dine egne øl står på en liste, og Ret åbner øllens oplysninger',nb==1 and pg.evaluate('location.hash')=='#tilfoej' and pg.input_value('#bName')=='Skærgaard Pilsner',(nb,pg.evaluate('location.hash')))
    pg.goto(URL+'#beer-'+bid); pg.wait_for_timeout(600)
    # --- delete review + undo, delete beer + undo
    pg.goto(URL+'#beer-'+bid); pg.wait_for_timeout(600)
    T('review actions on the reviews made on this device (Lucas and Magnus on the same phone)',pg.eval_on_selector_all('[data-delrev]','e=>e.length')==2)
    pg.click('[data-delrev]'); pg.wait_for_timeout(400); a=len(ls(pg)['reviews']); pg.click('.undo button'); pg.wait_for_timeout(500)
    T('delete review + undo',a==1 and len(ls(pg)['reviews'])==2,a)
    pg.click('#delBeer'); pg.wait_for_timeout(500); a=len(ls(pg)['beers']); pg.click('.undo button'); pg.wait_for_timeout(700)
    T('delete beer + undo',a==0 and len(ls(pg)['beers'])==1 and len(ls(pg)['reviews'])==2,a)
    pg.wait_for_timeout(11000)
    T('undo: nothing was deleted in database',len(M.t['beers'])==1 and len(M.t['reviews'])==2 and len(M.store)==1,(len(M.t['beers']),len(M.t['reviews']),len(M.store)))
    # --- wipe everything, check database, then restore from backup
    pg.goto(URL+'#profil'); pg.wait_for_timeout(400); pg.click('#wipeBtn'); pg.wait_for_timeout(200); pg.click('#wipeBtn'); pg.wait_for_timeout(14000)
    T('wipe: rows and photo removed from database',not M.t['beers'] and not M.t['reviews'] and not M.store,(list(M.t['beers']),list(M.t['reviews']),list(M.store)))
    pg.goto(URL+'#profil'); pg.wait_for_timeout(400); pg.set_input_files('#importFile',bk); pg.wait_for_timeout(4000)
    T('restore: backup brings beer, reviews and photo back',len(ls(pg)['beers'])==1 and len(ls(pg)['reviews'])==2 and len(M.t['beers'])==1 and len(M.store)==1,(len(ls(pg)['beers']),len(M.t['beers']),len(M.store)))
    # --- anbefalinger, enighed, alkoholfri, mærker og nedtælling (data lægges direkte ind)
    pg.evaluate("""(()=>{const S=JSON.parse(localStorage.getItem('olrating-v1'));const d='2026-11-20',s=v=>({look:v,aroma:v,taste:v,feel:v,overall:v});
      const B=(id,name,style,x={})=>S.beers.push({id,name,brewery:'Testbryg '+id,style,city:'Aalborg',country:x.country||'Danmark',abv:x.abv??5,af:!!x.af,size:'33 cl flaske',date:d,addedBy:'Magnus',img:''});
      B('ux1','Fjord IPA','IPA');B('ux2','Kaj Pilsner','Pilsner');B('ux3','Nul Komma','Pilsner',{abv:0.4});B('ux4','Havn Stout','Stout',{country:'Belgien'});B('ux5','Fri Hvede','Hvede',{abv:0,af:true,country:'Tyskland'});
      const R=(id,beer,who,v,tags)=>S.reviews.push({id,beer,who,date:d,s:s(v),tags:tags||[],again:1,text:''});
      R('rx1','ux1','Lucas',5,['Citrus']);R('rx2','ux4','Lucas',2,['Ristet']);R('rx3','ux1','Magnus',5);R('rx4','ux4','Magnus',2);R('rx5','ux2','Magnus',4,['Citrus']);R('rx6','ux3','Magnus',3);R('rx7','ux5','Magnus',4);R('rx8','ux3','Lucas',4);
      S.me='Lucas';S.mode='light';localStorage.setItem('olrating-v1',JSON.stringify(S))})()""")
    pg.goto(URL+'#profil'); pg.reload(); pg.wait_for_timeout(1500)
    T('tema: altid mørkt, også når et lyst tema er gemt fra før',pg.evaluate("document.documentElement.dataset.mode===undefined&&document.querySelector('meta[name=theme-color]').content==='#0f1d36'") and pg.evaluate("getComputedStyle(document.body).backgroundColor")=='rgb(15, 29, 54)',pg.evaluate("getComputedStyle(document.body).backgroundColor"))
    T('for dig: bedste forslag er Kaj Pilsner med begrundelse',pg.inner_text('.fy .mini >> nth=0 >> b >> nth=0')=='Kaj Pilsner' and 'pilsner' in pg.inner_text('.fy .mini >> nth=0').lower() and 'Havn Stout' not in pg.inner_text('.fy'),pg.inner_text('.fy')[:200])
    T('enighed: Magnus 81 % på 4 fælles øl','Magnus' in pg.inner_text('.agr') and '81 %' in pg.inner_text('.agr') and '4 fælles' in pg.inner_text('.agr'),pg.inner_text('.agr'))
    T('mærke: Klart hoved er optjent, Globetrotter ikke',pg.evaluate("[...document.querySelectorAll('.badge.got b')].map(x=>x.textContent)").count('Klart hoved')==1 and 'Globetrotter' not in pg.evaluate("[...document.querySelectorAll('.badge.got b')].map(x=>x.textContent)"))
    T('profil: ingen vandret scroll med nye bokse',not over())
    w=json.loads(pg.evaluate("window.__w.at(-1)"))
    T('widget-data: forslag, nedtælling, seneste, mig og genstande',w['rec']['name']=='Kaj Pilsner' and w['rec']['id']=='ux2' and re.match(r'^\d{4}-\d\d-\d\d$',w['next']['date']) and len(w['latest'])==4 and w['me']['name']=='Lucas' and 'todayN' in w['units'] and len(w['top'])==3,w)
    wi=json.loads(pg.evaluate("window.__wi.at(-1)||'{}'")); used={x.get('id') for x in [w['week'] or {},w['rec'] or {}]+w['top']+w['latest']}; withimg={b['id'] for b in ls(pg)['beers'] if b.get('img')}
    T('widget-data: øl har id, og siden sender tal for hele siden',all(x.get('id') for x in w['top']+w['latest']) and (w['week'] is None or w['week'].get('id')) and w['site']['visits']==M.visits and w['site']['today']==M.visits_today and w['site']['tasters']>=2 and w['beers']==len(ls(pg)['beers']),w.get('site'))
    T('widget-billeder: små JPEG-billeder af de øl, widgets viser, og kun dem',set(wi)==(used&withimg) and all(v.startswith('data:image/jpeg;base64,') and 500<len(v)<88000 for v in wi.values()) and (len(wi)>0 or not (used&withimg)),(sorted(wi),sorted(used&withimg)))
    pg.goto(URL+'#om'); pg.wait_for_timeout(1400); ot=pg.inner_text('#omTal')   # tallene tæller op i 0,7 sekund
    T('om: siden i tal viser besøg, øl, bedømmelser og smagere',pg.eval_on_selector_all('#omTal .ex-t','e=>e.length')==5 and f'{M.visits:,}'.replace(',','.') in ot and 'besøg i alt' in ot and 'besøg i dag' in ot and 'smagere' in ot and 'talt siden 26. november 2026' in pg.inner_text('#app') and not over(),ot)
    pg.goto(URL); pg.wait_for_timeout(700)
    T('forside: nedtælling og Noget for dig',pg.query_selector('.nextev') is not None and ('dage' in pg.inner_text('.nextev') or 'I dag' in pg.inner_text('.nextev') or 'I morgen' in pg.inner_text('.nextev')) and pg.query_selector('.fy.home') is not None and not over(),pg.inner_text('.nextev') if pg.query_selector('.nextev') else None)
    pg.goto(URL+'#alle'); pg.wait_for_timeout(500); pg.evaluate("document.getElementById('fAf').closest('details').open=true"); pg.check('#fAf'); pg.wait_for_timeout(300)
    names=pg.evaluate("[...document.querySelectorAll('#grid .card h3')].map(x=>x.textContent).sort()")
    T('alkoholfri: filter viser kun de to alkoholfri',names==['Fri Hvede','Nul Komma'] and 'Alkoholfri' in pg.inner_text('#grid .card >> nth=0'),names)
    pg.goto(URL+'#toplisten'); pg.wait_for_timeout(400); pg.click('.chip:has-text("Alkoholfri")'); pg.wait_for_timeout(300)
    T('alkoholfri: egen topliste',pg.eval_on_selector_all('.toplist li','e=>e.length')==2)
    # --- del toplisten som billede, og Årets øl
    pg.evaluate("navigator.canShare=undefined")
    with pg.expect_download(timeout=10000) as dl: pg.click('#topCard')
    T('topliste: del som billede (jpg > 40 kB)',dl.value.suggested_filename=='toplisten-olrating.jpg' and os.path.getsize(dl.value.path())>40000,os.path.getsize(dl.value.path()))
    pg.goto(URL+'#aarets'); pg.wait_for_timeout(400)
    if pg.query_selector('[data-year="2026"][aria-pressed="false"]'): pg.click('[data-year="2026"]'); pg.wait_for_timeout(300)
    aw=pg.inner_text('.awards')
    T('årets øl: vinder, næste på listen og priser',pg.inner_text('.winner h2')=='Fjord IPA' and pg.inner_text('.winner b.s')=='5,0' and pg.evaluate("[...document.querySelectorAll('.toplist li a')].map(x=>x.textContent)")==['Nul Komma','Skærgaard Pilsner','Havn Stout'] and 'Testbryg ux1' in aw and 'Pilsner' in aw and 'Fri Hvede' in aw and 'nykommer' not in aw.lower(),(pg.inner_text('.winner'),aw))
    T('årets øl: tal for året og ingen vandret scroll','10 bedømmelser af 6 forskellige øl fra 6 bryggerier, givet af 2 smagere' in pg.inner_text('#yearNums') and not over(),pg.inner_text('#yearNums'))
    pg.evaluate("navigator.canShare=undefined")
    with pg.expect_download(timeout=10000) as dl: pg.click('#yearCard')
    T('årets øl: del som billede (jpg > 40 kB)',dl.value.suggested_filename=='aarets-oel-2026-olrating.jpg' and os.path.getsize(dl.value.path())>40000,dl.value.suggested_filename)
    # --- byttur som minde: en gammel tur og en kommende
    pg.evaluate("""(()=>{const S=JSON.parse(localStorage.getItem('olrating-v1'));const st=[{name:'Søgaards Bryghus',time:'19:00',addr:''},{name:'John Bull Pub',time:'21:00',addr:'Østerågade 20'},{name:'Den Tatoverede Enke',time:'00:30',addr:''}];
      S.tours.push({id:'mem1test',name:'J-dag i Aalborg',date:'2026-11-20T19:00',meet:'Nytorv',note:'',host:'Lucas',stops:st,members:[{name:'Lucas'},{name:'Magnus'}]},{id:'fut1test',name:'Nytårstur',date:'2099-12-31T20:00',meet:'',note:'',host:'Lucas',stops:st.slice(0,1),members:[{name:'Lucas'}]});localStorage.setItem('olrating-v1',JSON.stringify(S))})()""")
    pg.goto(URL+'#byttur'); pg.reload(); pg.wait_for_timeout(1500)
    T('minde: gammel tur står under Minder, kommende tur gør ikke',pg.eval_on_selector_all('#tourOld .tcard','e=>e.length')==1 and 'J-dag i Aalborg' in pg.inner_text('#tourOld') and '5 øl bedømt' in pg.inner_text('#tourOld') and 'Nytårstur' not in pg.inner_text('#tourOld') and 'Nytårstur' in pg.inner_text('#app'),pg.inner_text('#app')[:300])
    pg.goto(URL+'#byttur-mem1test'); pg.wait_for_timeout(500); mm=pg.inner_text('#tourMemo')
    T('minde: rute, hold og turens bedste øl',"3 stop · 2 var med · 5 øl bedømt" in mm and pg.inner_text('#tourMemo .rk >> nth=0 >> b >> nth=0')=='Fjord IPA' and 'Turens bedste øl' in mm and 'bedømt af Lucas og Magnus' in mm and pg.query_selector('.safe') is None and 'Hvem var med (2)' in pg.inner_text('#app') and not over(),mm[:300])
    pg.evaluate("navigator.canShare=undefined")
    with pg.expect_download(timeout=10000) as dl: pg.click('#tourCard')
    T('minde: del som billede (jpg > 40 kB)',dl.value.suggested_filename=='J-dag-i-Aalborg-byttur-olrating.jpg' and os.path.getsize(dl.value.path())>40000,dl.value.suggested_filename)
    pg.goto(URL+'#byttur-fut1test'); pg.wait_for_timeout(500)
    T('minde: kommende tur har intet minde, men Kom sikkert hjem',pg.query_selector('#tourMemo') is None and pg.query_selector('.safe') is not None and 'Hvem er med (1)' in pg.inner_text('#app'))
    pg.goto(URL+'#beer-ux5'); pg.wait_for_timeout(500); a=pg.query_selector('[data-unit]') is None
    pg.goto(URL+'#beer-ux1'); pg.wait_for_timeout(500)
    T('alkoholfri: ingen +Genstand på 0 %, men på almindelig øl',a and pg.query_selector('[data-unit]') is not None)
    pg.goto(URL+'#tilfoej'); pg.wait_for_timeout(400); pg.fill('#bAbv','0,3'); T('tilføj: alkoholfri-felt og hint',pg.query_selector('#bAf') is not None and pg.inner_text('#abvHint')=='Alkoholfri',pg.inner_text('#abvHint'))
    # --- kort over bryggerier
    pg.goto(URL+'#stilguide'); pg.wait_for_timeout(500)
    T('kort: to byer på kortet, Aalborg med 5 bryggerier',pg.eval_on_selector_all('.bmap svg circle','e=>e.length')==2 and pg.text_content('.bmap svg text')=='5' and 'Aalborg' in pg.inner_text('.bml') and not over(),pg.inner_text('.bmap')[:200] if pg.query_selector('.bmap') else None)
    T('kort: besøgte bryggerier er markeret',pg.eval_on_selector_all('.bml a.v','e=>e.length')==4,pg.eval_on_selector_all('.bml a.v','e=>e.map(x=>x.textContent)'))
    pg.click('.bmap svg a[data-mapq]'); pg.wait_for_timeout(600)
    T('kort: tryk på en by viser byens øl',pg.evaluate('location.hash')=='#alle' and pg.eval_on_selector_all('#grid .card','e=>e.length')==5,pg.evaluate('location.hash'))
    pg.fill('#q',''); pg.goto(URL+'#stilguide'); pg.wait_for_timeout(400); pg.click('.bmap svg a:not([data-mapq])'); pg.wait_for_timeout(500)
    T('kort: tryk på et enkelt bryggeri åbner dets side',pg.evaluate('location.hash').startswith('#bryggeri-'))
    # --- menuen "Mere"
    pg.goto(URL); pg.wait_for_timeout(500)
    if vw[0]>1100:
        pg.click('#navMore'); pg.wait_for_timeout(200); vis=pg.is_visible('#navdd a[data-nav="smagning"]'); pg.click('#navdd a[data-nav="venner"]'); pg.wait_for_timeout(400)
        T('menu: Mere åbner og fører til Venner',vis and pg.evaluate('location.hash')=='#venner' and not pg.is_visible('#navdd') and pg.evaluate("document.querySelector('.navmore').classList.contains('cur')"))
        pg.focus('#navMore'); pg.keyboard.press('Enter'); pg.wait_for_timeout(200); pg.focus('#navdd a >> nth=0'); pg.keyboard.press('Escape'); pg.wait_for_timeout(200)   # focus() i stedet for Tab: Safari springer links over med Tab
        T('menu: Esc lukker Mere og giver fokus tilbage til knappen',not pg.is_visible('#navdd') and pg.evaluate('document.activeElement.id')=='navMore' and pg.get_attribute('#navMore','aria-expanded')=='false',(pg.evaluate('document.activeElement.id'),pg.get_attribute('#navMore','aria-expanded')))
    else:
        pg.click('#menuBtn'); pg.wait_for_timeout(250); vis=pg.is_visible('#navdd a[data-nav="smagning"]') and pg.is_visible('#nav a[data-nav="profil"]'); pg.click('#navdd a[data-nav="genstande"]'); pg.wait_for_timeout(400)
        T('menu: mobilmenuen viser alle sider og lukker efter valg',vis and pg.evaluate('location.hash')=='#genstande' and not pg.is_visible('#nav') and not over())
        pg.focus('#menuBtn'); pg.keyboard.press('Enter'); pg.wait_for_timeout(250); pg.focus('#nav a >> nth=0'); pg.keyboard.press('Escape'); pg.wait_for_timeout(250)
        T('menu: Esc lukker mobilmenuen og giver fokus tilbage til menuknappen',not pg.is_visible('#nav') and pg.evaluate('document.activeElement.id')=='menuBtn' and pg.get_attribute('#menuBtn','aria-expanded')=='false',(pg.evaluate('document.activeElement.id'),pg.get_attribute('#menuBtn','aria-expanded')))
    pg.focus('#langBtn'); pg.keyboard.press('Enter'); pg.wait_for_timeout(200); pg.focus('.langw [data-lang] >> nth=0'); inside=pg.evaluate("!!document.activeElement.closest('.langw')"); pg.keyboard.press('Escape'); pg.wait_for_timeout(200)
    T('menu: Esc lukker sprogvalget og giver fokus tilbage til knappen',inside and pg.evaluate('document.activeElement.id')=='langBtn' and pg.get_attribute('#langBtn','aria-expanded')=='false',(inside,pg.evaluate('document.activeElement.id')))
    # --- venner: smagerside, følg, feed
    pg.goto(URL+'#smager-Magnus'); pg.wait_for_timeout(500)
    T('smager: side med navn, antal og enighed',pg.inner_text('h1')=='Magnus' and '6 øl bedømt' in pg.inner_text('.thead') and '81 % enige' in pg.inner_text('.thead'),pg.inner_text('.thead'))
    pg.click('[data-follow]'); pg.wait_for_timeout(400)
    T('følg: gemt og knappen skifter',ls(pg)['follow']==['Magnus'] and 'Følger' in pg.inner_text('[data-follow]'))
    pg.goto(URL+'#venner'); pg.wait_for_timeout(500)
    T('venner: feed viser Magnus, og han foreslås ikke længere',pg.eval_on_selector_all('.cols .box >> nth=0 >> .rv','e=>e.length')==6 and pg.query_selector('.frow') is None and not over(),pg.inner_text('.cols')[:160])
    T('venner: sendes ikke til databasen','follow' not in json.dumps(M.t))
    # --- beer buddies: match i procent ud fra de øl, begge har bedømt
    pg.goto(URL+'#buddies'); pg.wait_for_timeout(500); bt=pg.inner_text('.buds') if pg.query_selector('.buds') else ''
    T('beer buddies: Magnus er bedste match med samme procent som på hans side',pg.eval_on_selector_all('.bud','e=>e.length')==1 and '81 %' in bt and 'Bedste match' in bt and 'Magnus' in bt and '4 øl til fælles' in bt and 'Mest enige om' in bt and 'Du: ' in bt and pg.query_selector('.bud .budl a[href^="#beer-"]') is not None and not over(),bt[:220])
    was=pg.inner_text('.bud [data-follow]'); pg.click('.bud [data-follow]'); pg.wait_for_timeout(400); mid=pg.inner_text('.bud [data-follow]'); pg.click('.bud [data-follow]'); pg.wait_for_timeout(400)
    T('beer buddies: man kan følge og holde op igen fra kortet',was=='Følger ✓' and mid=='Følg' and pg.inner_text('.bud [data-follow]')=='Følger ✓' and 'Magnus' in ls(pg)['follow'],(was,mid))
    pg.goto(URL+'#tilfoej'); pg.wait_for_timeout(400); pg.click('label[for=bAf]'); af1=pg.is_checked('#bAf'); foc=pg.evaluate('document.activeElement.id'); pg.click('label[for=bAf]')
    T('tilføj: et tryk på teksten Alkoholfri krydser af og flytter ikke markøren til procentfeltet',af1 and not pg.is_checked('#bAf') and foc!='bAbv' and not over(),(af1,foc))
    pg.goto(URL+'#indstillinger'); pg.wait_for_timeout(400); pg.focus('[data-look="pat:boelger"]'); pg.keyboard.press('Enter'); pg.wait_for_timeout(300); fk=pg.evaluate("document.activeElement.dataset.look||document.activeElement.tagName"); pg.keyboard.press('Shift+Tab'); pg.keyboard.press('Enter'); pg.wait_for_timeout(300)
    T('tastatur: fokus bliver på knappen, når siden tegnes igen efter et valg',fk=='pat:boelger' and pg.evaluate("document.documentElement.dataset.pat")=='bobler',(fk,pg.evaluate("document.documentElement.dataset.pat")))
    pg.click('[data-look="pat:none"]'); pg.wait_for_timeout(200)
    # --- loading screen: vises med det samme, er væk igen når siden er klar, og spærrer ikke for tryk
    pg.goto(URL+'#om'); pg.reload(wait_until='commit'); pg.wait_for_selector('#load .ldb',state='attached',timeout=4000); pe=pg.evaluate("getComputedStyle(document.getElementById('load')).pointerEvents")
    pg.wait_for_selector('#load',state='detached',timeout=6000)
    T('loading screen: vises ved start, spærrer ikke for tryk og fjerner sig selv',pe=='none' and pg.query_selector('#load') is None and pg.inner_text('h1')=='Om ølrating.dk' and not over(),pe)
    # --- design og farver: baggrund, farver og mønster skifter med det samme, gemmes på enheden og kan slås fra igen
    pg.goto(URL+'#indstillinger'); pg.wait_for_timeout(500)
    for v in ['bg:skov','acc:hav','pat:bobler']: pg.click(f'[data-look="{v}"]'); pg.wait_for_timeout(300)
    lk=pg.evaluate("[document.documentElement.dataset.bg,document.documentElement.dataset.acc,document.documentElement.dataset.pat,getComputedStyle(document.body).backgroundColor,getComputedStyle(document.documentElement).getPropertyValue('--sun').trim(),getComputedStyle(document.body).backgroundImage!=='none',document.querySelector('meta[name=theme-color]').content]")
    T('design: baggrund, farver og mønster skifter med det samme og gemmes',lk==['skov','hav','bobler','rgb(15, 36, 27)','#4cc2ff',True,'#0f241b'] and ls(pg)['look']=={'bg':'skov','acc':'hav','pat':'bobler'} and pg.get_attribute('[data-look="bg:skov"]','aria-pressed')=='true' and pg.get_attribute('[data-look="bg:nat"]','aria-pressed')=='false' and not over(),lk)
    pg.reload(); pg.wait_for_timeout(900)
    T('design: valget huskes, når siden åbnes igen',pg.evaluate("document.documentElement.dataset.bg+document.documentElement.dataset.acc+document.documentElement.dataset.pat")=='skovhavbobler' and pg.evaluate("getComputedStyle(document.body).backgroundColor")=='rgb(15, 36, 27)' and pg.evaluate("getComputedStyle(document.querySelector('.bar')).backgroundColor").startswith('rgba(15, 36, 27'),pg.evaluate("getComputedStyle(document.querySelector('.bar')).backgroundColor"))
    for v in ['bg:nat','acc:std','pat:none']: pg.click(f'[data-look="{v}"]'); pg.wait_for_timeout(250)
    T('design: tilbage til det normale',pg.evaluate("[document.documentElement.dataset.bg,document.documentElement.dataset.acc,document.documentElement.dataset.pat].every(x=>x===undefined)") and pg.evaluate("getComputedStyle(document.body).backgroundColor")=='rgb(15, 29, 54)' and pg.evaluate("document.querySelector('meta[name=theme-color]').content")=='#0f1d36')
    pg.click('[data-seas=jul]'); pg.wait_for_timeout(300); sj=pg.evaluate("[document.documentElement.dataset.season,document.getElementById('seasonSel').value,document.querySelector('[data-seas=jul]').getAttribute('aria-pressed')]"); pg.click('[data-seas=auto]'); pg.wait_for_timeout(300)
    T('indstillinger: tema efter højtid kan vælges og følger med i bunden af siden',sj==['jul','jul','true'] and ls(pg)['season']=='auto',sj)
    pg.click('[data-setlang=en]'); pg.wait_for_timeout(900); h_en=pg.inner_text('h1'); pg.click('[data-setlang=da]'); pg.wait_for_timeout(900)
    T('indstillinger: sprog kan skiftes begge veje',h_en=='Make the site your own' and pg.inner_text('h1')=='Gør siden til din egen' and pg.get_attribute('[data-setlang=da]','aria-pressed')=='true',h_en)
    pg.goto(URL+'#profil'); pg.wait_for_timeout(400)
    T('profil: link til indstillinger, og design ligger ikke på profilen',pg.query_selector('#setLink a[href="#indstillinger"]') is not None and pg.query_selector('#lookBox') is None)
    # --- lykkehjulet: hjulet vælger én øl, og resultatet er den øl, pilen peger på
    pg.goto(URL+'#hjul'); pg.wait_for_timeout(500); nseg=pg.eval_on_selector_all('#hjG text','e=>e.length'); ht=pg.inner_text('#app')
    T('lykkehjul: hjul med øl, fem grupper og en ansvarlig tekst',2<=nseg<=10 and pg.eval_on_selector_all('[data-hj]','e=>e.length')==5 and pg.eval_on_selector_all('[data-hj][aria-pressed=true]','e=>e.length')==1 and 'Alkolinjen' in ht and 'Sundhedsstyrelsen' in ht and pg.query_selector('.box a[href="#genstande"]') is not None and not over(),(nseg,ht[:120]))
    pg.click('#hjSpin'); pg.wait_for_selector('#hjRes .hjr',timeout=9000)
    hr=pg.evaluate("""(()=>{const g=document.getElementById('hjG'),rot=parseFloat(g.style.transform.match(/rotate\\(([-\\d.]+)deg/)[1]),L=[...g.querySelectorAll('text')].map(t=>t.textContent),n=L.length,i=Math.floor(((360-rot%360)%360)/(360/n))%n,nm=document.querySelector('#hjRes h2').textContent;return [nm,L[i],document.getElementById('hjSpin').textContent,document.querySelector('#hjRes a').getAttribute('href')]})()""")
    T('lykkehjul: resultatet er den øl, pilen peger på',(hr[0] if len(hr[0])<=15 else hr[0][:14]+'…')==hr[1] and hr[2]=='Drej igen' and hr[3].startswith('#beer-') and not over(),hr)
    wl=ls(pg).get('wish',[]); pg.click('[data-hj=wish]'); pg.wait_for_timeout(400); nw=pg.eval_on_selector_all('#hjG text','e=>e.length')
    T('lykkehjul: ønskelisten som gruppe viser kun de øl, eller en forklaring når den er tom',(nw==min(10,len(wl)) and pg.query_selector('#hjRes .hjr') is None) if wl else (pg.query_selector('.empty') is not None and pg.query_selector('#hjSpin') is None and 'ønskelisten' in pg.inner_text('.empty')),(len(wl),nw))
    # mens hjulet drejer, sletter en anden fane en øl: vinderen skal stadig være den øl, pilen peger på
    pg.click('[data-hj=alle]'); pg.wait_for_timeout(300); ids0=pg.evaluate("[...document.querySelectorAll('#hjG text')].map(t=>t.textContent)")
    if len(ids0)>=3:
        p2=c.new_page(); p2.goto(URL+'#om'); p2.wait_for_timeout(900); pg.wait_for_timeout(300)
        # Når den anden fane starter, gemmer den, og hjulsiden tegnes igen. Rammer trykket den gamle knap, går det tabt, så der trykkes igen, til drejet er i gang.
        for _ in range(5):
            pg.click('#hjSpin'); pg.wait_for_timeout(250)
            if pg.evaluate("!!document.getElementById('hjSpin')?.disabled"): break
        p2.evaluate("""(()=>{const S=JSON.parse(localStorage.getItem('olrating-v1'));const n=document.querySelectorAll('x').length;S.beers=S.beers.slice(1);localStorage.setItem('olrating-v1',JSON.stringify(S))})()""")
        pg.wait_for_selector('#hjRes .hjr',timeout=9000); p2.close()
        hr2=pg.evaluate("""(()=>{const g=document.getElementById('hjG'),rot=parseFloat(g.style.transform.match(/rotate\\(([-\\d.]+)deg/)[1]),L=[...g.querySelectorAll('text')].map(t=>t.textContent),n=L.length,i=Math.floor(((360-rot%360)%360)/(360/n))%n,h=document.querySelector('#hjRes h2'),nm=h?h.textContent:(document.getElementById('hjRes').textContent.includes('slettet')?'…':'(intet)');return [nm,L[i],n]})()""")
        T('lykkehjul: en anden fane ændrer øllene midt i et drej, og vinderen er stadig den, pilen peger på (blev netop den slettet, står det i stedet)',(hr2[0] if len(hr2[0])<=15 else hr2[0][:14]+'…')==hr2[1] and not over(),(len(ids0),hr2))
        pg.click('[data-hj=ny]'); pg.wait_for_timeout(200)
    pg.goto(URL+'#beer-ux1'); pg.wait_for_timeout(500); pg.click('.rv .who >> nth=0'); pg.wait_for_timeout(400)
    T('navn i en bedømmelse fører til smagerens side',pg.evaluate('location.hash').startswith('#smager-'))
    # --- lange ord uden mellemrum (fx et ølnavn fra en anden bruger) må ikke give vandret scroll
    pg.evaluate("""(()=>{const S=JSON.parse(localStorage.getItem('olrating-v1')),W='Etmegetlangtordudenmellemrumsomaldrigvilstoppe';
      S.beers.forEach((b,i)=>{if(i%2===0){b.name=W+b.name;b.brewery=W+'bryggeriet';b.city=W}});S.reviews.forEach((r,i)=>{if(i%3===0)r.text=W+W});
      S.tours.push({id:'langtur01',name:W+'tur',date:'2026-11-20T19:00',meet:W,note:W,host:'Lucas',stops:[{name:W+'bar',time:'19:00',addr:W+' 12'}],members:[{name:'Lucas'},{name:W.slice(0,38)}]});
      S.tast=[{id:'langsmag1',name:W,host:'Lucas',blind:false,revealed:true,beers:[W,'B'],votes:{Lucas:[5,4]}}];S.vq=[{t:'langsmag1',who:'Lucas',v:[5,4]}];localStorage.setItem('olrating-v1',JSON.stringify(S))})()""")
    pg.goto(URL+'#profil'); pg.reload(); pg.wait_for_timeout(1500); bad=[]
    for v in VIEWS+['#beer-ux1','#beer-ux2','#byttur-langtur01','#smagning-langsmag1','#smager-Lucas','#bryggeri-Etmegetlangtordudenmellemrumsomaldrigvilstoppebryggeriet']:
        pg.goto(URL+v); pg.wait_for_timeout(300)
        if over(): bad.append(v)
    T('lange ord uden mellemrum giver ikke vandret scroll',not bad,bad)
    # --- smagning som billede, smagning ud fra ønskelisten og "Vis flere" på profilen
    pg.goto(URL+'#smagning-langsmag1'); pg.wait_for_timeout(400); pg.evaluate("navigator.canShare=undefined")
    # delebillederne (1080 px brede): måler hver tekst, der tegnes, og melder, hvis den går ud over kanten
    pg.evaluate("()=>{window.__ov=[];window.__n=0;const f=CanvasRenderingContext2D.prototype.fillText;CanvasRenderingContext2D.prototype.fillText=function(t,x,y,m){if(this.canvas.width>=1000){window.__n++;const w=this.measureText(t).width,a=this.textAlign,l=a==='center'?x-w/2:(a==='right'||a==='end')?x-w:x;if(l<-1||l+w>this.canvas.width+1)window.__ov.push(String(t).slice(0,50))}return f.call(this,t,x,y,m)}}")
    with pg.expect_download(timeout=10000) as dl: pg.click('#tastCard')
    T('smagning: del resultatet som billede (jpg > 40 kB)',dl.value.suggested_filename.endswith('-smagning-olrating.jpg') and os.path.getsize(dl.value.path())>40000,dl.value.suggested_filename)
    for h,bt in (('beer-ux1','#cardBtn'),('byttur-langtur01','#tourCard'),('toplisten','#topCard')):
        pg.evaluate(f"location.hash='{h}'"); pg.wait_for_timeout(600); pg.evaluate("navigator.canShare=undefined")
        with pg.expect_download(timeout=10000) as dl: pg.click(bt)
    T('delebilleder: lange navne afkortes, så ingen tekst går ud over kanten',pg.evaluate('window.__n')>30 and not pg.evaluate('window.__ov'),(pg.evaluate('window.__n'),pg.evaluate('window.__ov')))
    # En synkronisering, der er i gang, kan nå at gemme hen over det, testen skriver i lageret. Derfor prøves der igen.
    for _ in range(5):
        pg.evaluate("""(()=>{const S=JSON.parse(localStorage.getItem('olrating-v1'));S.wish=['ux2','ux4','findesikke'];S.reviews=S.reviews.filter(r=>!String(r.id).startsWith('many'));for(let i=0;i<20;i++)S.reviews.push({id:'many'+i,beer:'ux2',who:'Lucas',date:'2026-11-2'+(i%5),s:{look:3,aroma:3,taste:3,feel:3,overall:3},tags:[],again:1,text:''});localStorage.setItem('olrating-v1',JSON.stringify(S))})()""")
        pg.goto(URL+'#smagning'); pg.reload(); pg.wait_for_timeout(1500)
        if ls(pg).get('wish')==['ux2','ux4','findesikke']: break
    lab=pg.inner_text('#wishTast'); pg.click('#wishTast'); pg.wait_for_timeout(200)
    T('smagning: ønskelisten fylder øllene ind','2 øl' in lab and pg.input_value('#sgBeers').count('\n')==1 and 'Havn Stout' in pg.input_value('#sgBeers'),(lab,pg.input_value('#sgBeers')[:80]))
    pg.goto(URL+'#profil'); pg.wait_for_timeout(500); n1=pg.eval_on_selector_all('.cols .box >> nth=1 >> .rv','e=>e.length'); more=pg.inner_text('#moreRev'); pg.click('#moreRev'); pg.wait_for_timeout(400)
    n2=pg.eval_on_selector_all('.cols .box >> nth=1 >> .rv','e=>e.length')
    T('profil: 15 bedømmelser ad gangen og Vis flere',n1==15 and 'mere' in more and n2>n1 and pg.query_selector('#moreRev') is None and not over(),(n1,more,n2))
    T('no JS or console errors',not errs,errs[:4])
    c.close()
# logoforslagene: numrene 1-10000 peger på de rigtige motiver og stilarter, og hver form giver gyldig SVG
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','tools'))
import logoer, xml.dom.minidom as _md
_ok=[logoer.nr(1)[1][0]=='nat',logoer.nr(200)[0][0]=='skumkronen',logoer.nr(201)[1][0]==logoer.STIL2[0][0],logoer.nr(1000)[0][0]=='skumkronen',logoer.nr(1001)[1]==logoer.STIL3[0],logoer.nr(10000)[0][0]=='skumkronen']
_files=sorted(os.listdir(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','img','logoer','1000')))
_ok.append(all(f'-{logoer.nr(i+1)[0][0]}-{logoer.nr(i+1)[1][0]}.svg' in f for i,f in enumerate([x for x in _files if x.endswith('.svg')])))
_shapes=set()
for _n in (1,4,204,224,1001,1002,1100,1200,9999,10000):
    (_ms,_mn,_mf),_st=logoer.nr(_n); _md.parseString(logoer.build(_mf,_st)); _shapes.add(_st[2])
check('logoer: nr. 1-10000 peger på rigtige motiver, filerne i img/logoer/1000 passer, og alle former er gyldig SVG',all(_ok) and len(set(s[2] for s in logoer.STIL3))==10 and len(logoer.STIL3)==225,(_ok,sorted(_shapes)))
try:
    logoer.nr(10001); check('logoer: nr. over 10000 afvises',False)
except ValueError: check('logoer: nr. over 10000 afvises',True)
with sync_playwright() as p:
    b=getattr(p,os.environ.get('BROWSER','chromium')).launch(); make_photo(b)
    run(b,'pc',(1280,900)); run(b,'mobil',(390,844))
    # billeder, der ikke er almindelige fotos: et gennemsigtigt PNG, en tekstfil kaldt .jpg og en tom fil
    import zlib,struct
    def png(w,h):   # helt gennemsigtigt PNG (RGBA med alfa 0)
        raw=b''.join(b'\x00'+b'\x00\x00\x00\x00'*w for _ in range(h)); ch=lambda t,d:struct.pack('>I',len(d))+t+d+struct.pack('>I',zlib.crc32(t+d)&0xffffffff)
        return b'\x89PNG\r\n\x1a\n'+ch(b'IHDR',struct.pack('>IIBBBBB',w,h,8,6,0,0,0))+ch(b'IDAT',zlib.compress(raw))+ch(b'IEND',b'')
    c=b.new_context(viewport={'width':390,'height':844},service_workers='block'); c.route(f'https://{HOST}/**',Mock().handle); pg=c.new_page(); pg.goto(URL+'#tilfoej'); pg.wait_for_timeout(800)
    pg.set_input_files('#bImg',files=[{'name':'logo.png','mimeType':'image/png','buffer':png(40,30)}]); pg.wait_for_timeout(800)
    px=pg.evaluate("""()=>new Promise(r=>{const i=document.querySelector('#bImgPrev img');if(!i)return r(null);const go=()=>{const c=document.createElement('canvas');c.width=i.naturalWidth;c.height=i.naturalHeight;const x=c.getContext('2d');x.drawImage(i,0,0);r([...x.getImageData(c.width>>1,c.height>>1,1,1).data].slice(0,3))};i.complete?go():i.onload=go})""")
    check('billede: et gennemsigtigt PNG får hvid bund (ikke sort)',px and min(px)>240,px)
    for nm,mt,buf in [('noter.jpg','image/jpeg',b'ikke et billede'),('tom.png','image/png',b''),('tekst.txt','text/plain',b'hej')]:
        pg.evaluate("document.getElementById('toast').textContent=''")
        pg.set_input_files('#rImg' if pg.query_selector('#rImg') else '#bImg',files=[{'name':nm,'mimeType':mt,'buffer':buf}]); pg.wait_for_timeout(700)
        check(f'billede: {nm} giver en besked og ingen fejl','kunne ikke læses' in pg.inner_text('#toast'),pg.inner_text('#toast'))
    c.close()
    # dobbelttryk på Gem (sker let på en telefon) må kun gemme én gang
    c=b.new_context(viewport={'width':390,'height':844},service_workers='block'); c.route(f'https://{HOST}/**',Mock().handle); pg=c.new_page(); pg.goto(URL+'#tilfoej'); pg.wait_for_timeout(800)
    pg.set_input_files('#bImg',PHOTO); pg.wait_for_timeout(700); pg.fill('#bName','Dobbelttryk'); pg.fill('#bBrew','Bryg')
    for k in ['look','aroma','taste','feel','overall']: pg.click(f'#addForm .rate[data-k="{k}"] [data-star="4"]')
    pg.fill('#addForm #rWho','Lucas'); pg.evaluate("()=>{const b=document.getElementById('addBtn');b.click();setTimeout(()=>b.click(),150);setTimeout(()=>b.click(),400)}"); pg.wait_for_timeout(2500)
    st=ls(pg); nb=sum(1 for x in st['beers'] if x['name']=='Dobbelttryk'); nr=len(st['reviews'])
    pg.goto(URL+'#beer-'+[x['id'] for x in st['beers'] if x['name']=='Dobbelttryk'][0]); pg.wait_for_timeout(800)
    for k in ['look','aroma','taste','feel','overall']: pg.click(f'#revForm .rate[data-k="{k}"] [data-star="3"]')
    pg.evaluate("()=>{const b=document.querySelector('#revForm button[type=submit]');b.click();setTimeout(()=>b.click(),150);setTimeout(()=>b.click(),400)}"); pg.wait_for_timeout(2500)
    nr2=len(ls(pg)['reviews'])
    check('dobbelttryk: Gem tre gange hurtigt giver én øl og én bedømmelse',nb==1 and nr==1 and nr2==2,(nb,nr,nr2))
    for k in ['look','aroma','taste','feel','overall']: pg.click(f'#revForm .rate[data-k="{k}"] [data-star="2"]') if pg.query_selector('#revForm') else None
    pg.wait_for_timeout(1800); pg.click('#revForm button[type=submit]'); pg.wait_for_timeout(1500)
    check('dobbelttryk: bagefter kan man godt gemme en ny',len(ls(pg)['reviews'])==3,len(ls(pg)['reviews']))
    c.close()
    # browseren lader ikke siden gemme (alle cookies og data blokeret): siden skal stadig virke og sige det
    c=b.new_context(viewport={'width':390,'height':844},service_workers='block'); c.route(f'https://{HOST}/**',Mock().handle); pg=c.new_page(); perr=[]
    pg.on('pageerror',lambda e:None if WK_NOISE(str(e)) else perr.append(str(e)))
    pg.add_init_script("Object.defineProperty(window,'localStorage',{configurable:true,get(){throw new DOMException('Access is denied for this document.','SecurityError')}})")
    pg.goto(URL); pg.wait_for_timeout(1500); bad=[]
    for h in ['#alle','#toplisten','#profil','#tilfoej','#indstillinger','#genstande']:
        pg.goto(URL+h); pg.wait_for_timeout(400)
        if len(pg.inner_text('#app'))<100: bad.append(h)
    pg.goto(URL+'#profil'); pg.wait_for_timeout(400); note=pg.query_selector('#noLS') is not None
    check('lager blokeret: siden virker og siger på Min profil, at intet bliver gemt',not perr and not bad and note,(perr[:2],bad,note))
    c.close()
    # søgning efter tal (stregkode og årstal) skal passe præcist; stavefejl tåles kun i ord
    c=b.new_context(viewport={'width':390,'height':844},service_workers='block'); c.route(f'https://{HOST}/**',Mock().handle); pg=c.new_page()
    pg.add_init_script("if(!localStorage.getItem('olrating-v1'))localStorage.setItem('olrating-v1',JSON.stringify({me:'Lucas',reviews:[],beers:[{id:'k1',name:'Kodeøl',brewery:'Bryg',style:'Pilsner',abv:5,size:'33 cl flaske',date:'2026-11-20',addedBy:'Lucas',img:'',code:'5740600001234'},{id:'k2',name:'Julebryg 2025',brewery:'Bryg',style:'Juleøl',abv:6,size:'33 cl flaske',date:'2026-11-20',addedBy:'Lucas',img:''}]}))")
    pg.goto(URL+'#alle'); pg.wait_for_timeout(800); r={}
    for q in ['5740600001234','5740600001235','2025','2026','julebrg']:
        pg.fill('#q',q); pg.wait_for_timeout(250); r[q]=pg.eval_on_selector_all('#grid .card[href^="#beer-"]','e=>e.length')
    check('søgning: tal skal passe præcist (en stregkode med ét forkert ciffer eller et andet år findes ikke), stavefejl i ord tåles stadig',r=={'5740600001234':1,'5740600001235':0,'2025':1,'2026':0,'julebrg':1},r)
    pg.goto(URL); pg.wait_for_timeout(600); pg.focus('#q'); ring=pg.evaluate("(()=>{const cs=getComputedStyle(document.querySelector('.search'));return cs.outlineStyle+' '+cs.outlineWidth})()")
    check('fokus: søgefeltet på forsiden får en synlig ring, når det har fokus',ring.startswith('solid') and not ring.endswith(' 0px'),ring)
    sc=pg.evaluate("(()=>{const b=document.getElementById('scanSearch');if(!b)return 'ingen knap';const s=b.querySelector('svg');return [getComputedStyle(b).backgroundColor,s.getAttribute('stroke'),getComputedStyle(b.closest('.search')).backgroundColor]})()")
    check('scan-knappen i søgefeltet: ikonet kan ses (gennemsigtig knap på den lyse pille, ikke mørkt på mørkt)',sc!='ingen knap' and sc[0] in ('rgba(0, 0, 0, 0)','transparent') and sc[2].startswith('rgba(255, 255, 255'),sc)
    pg.goto(URL+'#toplisten'); pg.reload(); pg.wait_for_timeout(900)   # genindlæst, så Tab starter fra toppen af siden
    pg.keyboard.press('Tab'); sk=pg.evaluate("(()=>{const e=document.activeElement,r=e.getBoundingClientRect();return [e.id,r.top>=0&&r.height>20]})()")
    pg.keyboard.press('Enter'); pg.wait_for_timeout(200); hd=pg.evaluate("(()=>{const e=document.activeElement;return [e.tagName,!!e.closest('#app')]})()")
    check('fokus: første Tab viser "Gå til indhold", og Enter springer menuen over til sidens overskrift',sk==['skipBtn',True] and hd==['H1',True],(sk,hd))
    c.close()
    # ord må ikke knække midt i (uden bindestreg) i sidens egne tekster: smagningens "Øl A" ved 768 px, "Sortér" og overskrifterne i Sammenlign ved 320 px
    BROKEN=r"""q=>[...document.querySelectorAll(q)].flatMap(el=>{const out=[];const w=document.createTreeWalker(el,NodeFilter.SHOW_TEXT);let n;while((n=w.nextNode())){const re=/[^\s-]+/g;let m;while((m=re.exec(n.nodeValue))){const r=document.createRange();r.setStart(n,m.index);r.setEnd(n,m.index+m[0].length);const rs=[...r.getClientRects()].filter(x=>x.width>.5);if(rs.length>1&&Math.abs(rs[0].top-rs[1].top)>3&&!/-$/.test(n.nodeValue.slice(0,m.index+m[0].length)))out.push(m[0])}}return out})"""
    st_w={'me':'Lucas','beers':[{'id':'w1','name':'Ølen','brewery':'Bryg','style':'Pilsner','abv':5,'size':'33 cl flaske','date':'2026-11-20','addedBy':'Lucas','img':''},{'id':'w2','name':'Anden','brewery':'Bryg','style':'IPA','abv':6,'size':'33 cl flaske','date':'2026-11-20','addedBy':'Lucas','img':''}],'reviews':[],
          'tast':[{'id':'tw1','name':'Smagning','host':'Lucas','blind':True,'revealed':False,'beers':['A','B'],'votes':{}}]}
    bw={}
    for w,h,q in [(768,'#smagning-tw1','#voteForm .rate>span'),(1280,'#alle','label[for=sort]'),(320,'#sammenlign','#app th')]:
        c=b.new_context(viewport={'width':w,'height':900},service_workers='block'); c.route(f'https://{HOST}/**',Mock().handle); pg=c.new_page()
        pg.add_init_script("if(!localStorage.getItem('olrating-v1'))localStorage.setItem('olrating-v1',%s);"%json.dumps(json.dumps(st_w)))
        pg.goto(URL+h); pg.wait_for_timeout(900)
        if h=='#sammenlign': pg.select_option('#cmp0','w1'); pg.select_option('#cmp1','w2'); pg.wait_for_timeout(400)
        if q=='#app th': bw[h]=(pg.eval_on_selector_all(q,'e=>e.length'),[x for x in pg.eval_on_selector_all(q,'e=>e.map(t=>{const cs=getComputedStyle(t);return cs.overflowWrap+"/"+cs.hyphens})') if x!='normal/auto'])   # her må ord kun deles ved bindestreg (hyphens:auto), ikke hvor som helst
        else: bw[h]=(pg.eval_on_selector_all(q,'e=>e.length'),pg.evaluate(BROKEN,q))
        c.close()
    check('ord: ingen ord knækker midt i på smagningens stemmeseddel eller ved Sortér, og Sammenlign har plads til overskrifterne',all(n>0 and not r for n,r in bw.values()),bw)
    # adresser, der er skrevet forkert eller er blevet ødelagt undervejs (fx et % der ikke er kodet), må ikke få siden til at gå ned
    c=b.new_context(viewport={'width':390,'height':844},service_workers='block'); c.route(f'https://{HOST}/**',Mock().handle); pg=c.new_page(); perr=[]
    pg.on('pageerror',lambda e:None if WK_NOISE(str(e)) else perr.append(str(e))); pg.goto(URL); pg.wait_for_timeout(800); badh=[]
    for h in ['#smager-100%','#bryggeri-%E0%A4%A','#beer-%','#byttur-%zz','#smagning-%','#afmeld-%','#byttur-join-%%%','#konto-%','#smager-','#bryggeri-','#beer-'+'x'*3000,'#ukendt-side']:
        n=len(perr); pg.goto(URL+h); pg.wait_for_timeout(300)
        if len(perr)>n or len(pg.inner_text('#app'))<25: badh.append(h[:30])
    check('adresser: ødelagte links giver ingen fejl, og siden viser noget',not badh,(badh,perr[:2]))
    c.close()
    # uden IndexedDB (som i Safaris private vindue og i WebKit i testen) må to ting med samme billede ikke dele én fil i lageret
    M2=Mock(); c=b.new_context(viewport={'width':390,'height':844},service_workers='block'); c.route(f'https://{HOST}/**',M2.handle)
    c.add_init_script("Object.defineProperty(window,'indexedDB',{value:undefined})"); pg=c.new_page(); pg.goto(URL+'#tilfoej'); pg.wait_for_timeout(800)
    pg.set_input_files('#bImg',PHOTO); pg.wait_for_timeout(700); pg.fill('#bName','Samme Billede'); pg.fill('#bBrew','Bryg')
    for k in ['look','aroma','taste','feel','overall']: pg.click(f'#addForm .rate[data-k="{k}"] [data-star="4"]')
    pg.fill('#addForm #rWho','Lucas'); pg.click('#addBtn'); pg.wait_for_timeout(4500)
    pg.set_input_files('#rImg',PHOTO); pg.wait_for_timeout(700)
    for k in ['look','aroma','taste','feel','overall']: pg.click(f'#revForm .rate[data-k="{k}"] [data-star="3"]')
    pg.click('#revForm button[type=submit]'); pg.wait_for_timeout(10000); n1=len(M2.store); st=ls(pg)
    rid=[r['id'] for r in st['reviews'] if r.get('img')][0]; bk=st['beers'][0]['img'].split('/billeder/')[-1]
    pg.click(f'.revact [data-edit="{rid}"]'); pg.wait_for_timeout(700); pg.click('#rmRImg'); pg.click('#revForm button[type=submit]'); pg.wait_for_timeout(10000)
    check('uden IndexedDB: øl og bedømmelse med samme billede får hver sin fil, og at fjerne den ene sletter ikke den anden',n1==2 and len(M2.store)==1 and bk in M2.store,(n1,len(M2.store),bk in M2.store))
    c.close()
    # browsere, der ikke kan gemme en Blob i IndexedDB (fx Safaris private vindue): billedet gemmes som ArrayBuffer og vises stadig efter genindlæsning
    c=b.new_context(viewport={'width':390,'height':844},service_workers='block'); c.route(f'https://{HOST}/**',lambda r:r.abort())
    c.add_init_script("const P=IDBObjectStore.prototype.put;IDBObjectStore.prototype.put=function(v,k){if(v instanceof Blob)throw new DOMException('Blob nej','DataCloneError');return P.call(this,v,k)}")
    pg=c.new_page(); pg.goto(URL+'#tilfoej'); pg.wait_for_timeout(800)
    pg.set_input_files('#bImg',PHOTO); pg.wait_for_timeout(700); pg.fill('#bName','Uden Blob'); pg.fill('#bBrew','Bryg')
    for k in ['look','aroma','taste','feel','overall']: pg.click(f'#addForm .rate[data-k="{k}"] [data-star="4"]')
    pg.fill('#addForm #rWho','Lucas'); pg.click('#addBtn'); pg.wait_for_timeout(2500); im=ls(pg)['beers'][0]['img']
    pg.reload(); pg.wait_for_timeout(1500); shown=pg.evaluate("[...document.querySelectorAll('.ph img')].some(i=>i.src.startsWith('blob:')&&i.naturalWidth>0)")
    check('uden Blob i IndexedDB: billedet gemmes alligevel i IndexedDB og vises efter genindlæsning',im.startswith('idb:') and shown,(im[:20],shown))
    c.close()
    # et filter fra Ølkalenderen eller Stilguiden må ikke være skjult på forsiden
    c=b.new_context(viewport={'width':390,'height':844},service_workers='block'); c.route(f'https://{HOST}/**',lambda r:r.abort()); pg=c.new_page()
    pg.goto(URL+'robots.txt'); pg.evaluate("""()=>localStorage.setItem('olrating-v1',JSON.stringify({beers:[{id:'j1',name:'Julebryg',brewery:'Skovlyst',style:'Juleøl',addedBy:'A',date:'2026-11-26',img:''},{id:'t1',name:'Tuborg Grøn',brewery:'Tuborg',style:'Pilsner',addedBy:'A',date:'2026-11-26',img:''},{id:'g1',name:'Guinness',brewery:'Guinness',style:'Stout',addedBy:'A',date:'2026-11-26',img:''}],reviews:[]}))""")
    pg.goto(URL+'#stilguide'); pg.wait_for_timeout(900); pg.click('.gcard[data-style="Juleøl"]'); pg.wait_for_timeout(1200)
    note=pg.inner_text('#fNote') if pg.is_visible('#fNote') else ''; n1=pg.eval_on_selector_all('#grid .card','e=>e.length')
    vis=pg.evaluate("(()=>{const c=document.querySelector('#chips .chip[aria-pressed=\"true\"]').getBoundingClientRect(),r=document.getElementById('chips').getBoundingClientRect();return c.left>=r.left-1&&c.right<=r.right+1})()")
    pg.click('#fClear'); pg.wait_for_timeout(800); n2=pg.eval_on_selector_all('#grid .card','e=>e.length')
    check('forsiden: et filter fra Stilguiden står tydeligt, knappen kan ses, og "Vis alle øl" viser alle igen','Juleøl' in note and '1 af 3' in note and n1==1 and vis and n2==3 and pg.is_hidden('#fNote'),(note,n1,vis,n2))
    c.close()
    # widget i programmet til Windows og Linux (desktop/widget.html): dansk som standard, engelsk når siden er sat til engelsk
    c=b.new_context(viewport={'width':340,'height':300}); pg=c.new_page()
    pg.add_init_script("window.W={onData(f){window.__f=f},onImages(){},open(){},addUnit(){},close(){},pin(){}}")
    pg.goto(URL+'desktop/widget.html'); pg.wait_for_timeout(300)
    d={'week':{'id':'a1','name':'Limfjordsporter','brewery':'Thisted Bryghus','score':'4,2'},'top':[],'latest':[],'beers':3,'reviews':5,'units':{'todayN':1,'weekN':3},'me':{'name':'Lucas','beers':2,'avg':'4,0','style':'Porter'},'site':{'visits':1234,'today':5,'tasters':2}}
    pg.evaluate("d=>window.__f(d)",{**d,'lang':'da'}); da=pg.inner_text('body')
    pg.evaluate("d=>window.__f(d)",{**d,'lang':'en'}); en=pg.inner_text('body'); pg.click('[data-v="3"]'); en3=pg.inner_text('body')
    check('desktop-widget: dansk som standard og engelsk, når siden er på engelsk','3 øl · 5 bedømmelser' in da and 'nyt' in da.lower() and '3 beers · 5 ratings' in en and 'new' in en.lower() and 'units today' in en3 and '+1 unit' in en3,(da[:80],en[:80],en3[:80]))
    c.close()
    # stregkodelæseren (js/scan.js) i den browser, testen kører i: på GitHub også Safaris motor (som på iPhone) og Firefox
    c=b.new_context(service_workers='block'); c.route(f'https://{HOST}/**',Mock().handle); pg=c.new_page(); pg.goto(URL); pg.wait_for_timeout(500)
    y=ean_y4m('5741000001233',frames=1); W,H=640,480; Yp=list(y[y.index(b'FRAME\n')+6:][:W*H])
    got=pg.evaluate("""([Y,W,H])=>new Promise(ok=>{const sc=document.createElement('script');sc.src='js/scan.js';sc.onload=()=>{const im=new ImageData(W,H);for(let i=0;i<W*H;i++){im.data[i*4]=im.data[i*4+1]=im.data[i*4+2]=Y[i];im.data[i*4+3]=255}ok(window.olScan(im))};sc.onerror=()=>ok('kunne ikke hentes');document.head.appendChild(sc)})""",[Yp,W,H])
    check('stregkodelæseren (js/scan.js) læser en EAN-13 i denne browser',got=='5741000001233',got); c.close()
    # scanneren med et falsk kamera, der viser en stregkode. Chromium har ikke BarcodeDetector på Linux, så her prøves js/scan.js (det samme som på iPhone).
    if os.environ.get('BROWSER','chromium')=='chromium':
        y4m=os.path.join(TMP,'stregkode.y4m'); open(y4m,'wb').write(ean_y4m('5741000001233'))
        b2=p.chromium.launch(args=['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream','--use-file-for-fake-video-capture='+y4m])
        c=b2.new_context(viewport={'width':390,'height':844},service_workers='block',permissions=['camera']); c.route(f'https://{HOST}/**',Mock().handle)
        c.route('https://*.openfoodfacts.org/**',lambda r:r.fulfill(status=200,content_type='application/json',headers={'Access-Control-Allow-Origin':'*'},body=json.dumps({'status':1,'product':{'product_name':'Fjordens IPA','brands':'Limfjordens Bryghus'}})))
        pg=c.new_page(); errs=[]; pg.on('console',lambda m: errs.append(m.text) if m.type=='error' and not WK_NOISE(m.text) else None)
        pg.goto(URL+'#tilfoej'); pg.wait_for_timeout(800); pg.click('#scanAdd'); pg.wait_for_timeout(5000)
        check('scanner: kameraet læser stregkoden, og felterne bliver udfyldt',pg.input_value('#bCode')=='5741000001233' and pg.input_value('#bName')=='Fjordens IPA' and pg.is_hidden('#scan'),(pg.input_value('#bCode'),pg.input_value('#bName')))
        pg.goto(URL); pg.wait_for_timeout(800); pg.click('#scanSearch'); pg.wait_for_timeout(5000)
        check('scanner: en ukendt øl fra forsiden åbner Tilføj øl med koden og oplysningerne',pg.evaluate('location.hash')=='#tilfoej' and pg.input_value('#bCode')=='5741000001233' and pg.input_value('#bName')=='Fjordens IPA',(pg.evaluate('location.hash'),pg.input_value('#bName') if pg.query_selector('#bName') else ''))
        check('scanner: ingen fejl i konsollen',not errs,errs[:3]);
        c.close()
        # telefoner med browserens egen BarcodeDetector (Android): efterlignet. Før denne rettelse gav scanneren aldrig en kode tilbage.
        c=b2.new_context(viewport={'width':390,'height':844},service_workers='block',permissions=['camera']); c.route(f'https://{HOST}/**',Mock().handle); c.route('https://*.openfoodfacts.org/**',lambda r:r.abort())
        c.add_init_script("window.BarcodeDetector=class{static async getSupportedFormats(){return['ean_13','ean_8']}constructor(){this.n=0}async detect(){return ++this.n>5?[{rawValue:'5701234567899'}]:[]}}")
        pg=c.new_page(); pg.goto(URL+'#tilfoej'); pg.wait_for_timeout(800); pg.click('#scanAdd'); pg.wait_for_timeout(2500)
        check('scanner: med browserens egen BarcodeDetector kommer koden i feltet',pg.input_value('#bCode')=='5701234567899' and pg.evaluate('!window.olScan'),(pg.input_value('#bCode'),pg.evaluate('!!window.olScan')))
        # en kendt øl scannet fra forsiden: øllens side åbner ved Bedøm
        pg.goto(URL+'robots.txt'); pg.evaluate("()=>{const x=JSON.parse(localStorage.getItem('olrating-v1'));x.beers=[{id:'kend1',name:'Kendt Øl',brewery:'Bryg',style:'Pilsner',code:'5701234567899',addedBy:'A',date:'2026-11-01',img:''}];localStorage.setItem('olrating-v1',JSON.stringify(x))}")
        pg.goto(URL); pg.wait_for_timeout(900); pg.click('#scanSearch'); pg.wait_for_timeout(2500)
        top=pg.evaluate("Math.round(document.getElementById('rate').getBoundingClientRect().top)")
        check('scanner: en kendt øl åbner øllens side ved Bedøm',pg.evaluate('location.hash')=='#beer-kend1' and -50<top<300,(pg.evaluate('location.hash'),top))
        c.close()
        c=b2.new_context(viewport={'width':390,'height':844},service_workers='block',permissions=['camera']); c.route(f'https://{HOST}/**',Mock().handle)
        c.add_init_script("window.BarcodeDetector=class{static async getSupportedFormats(){return['ean_13']}async detect(){return[]}}")
        pg=c.new_page(); pg.clock.install(); pg.goto(URL+'#tilfoej'); pg.clock.run_for(1500); pg.click('#scanAdd'); pg.wait_for_selector('#scan:not([hidden])',timeout=8000); pg.wait_for_timeout(800); t0=pg.inner_text('#scanTip'); pg.clock.run_for(13000); t1=pg.inner_text('#scanTip')
        foc=pg.evaluate('document.activeElement.id'); pg.click('#scanX'); pg.clock.run_for(500); foc2=pg.evaluate('document.activeElement.id')
        check('scanner: fokus flytter til Luk og tilbage til Scan bagefter',foc=='scanX' and foc2=='scanAdd',(foc,foc2))
        check('scanner: efter 12 sekunder uden kode kommer et råd, og Luk lukker kameraet',t0=='Hold stregkoden inden for rammen' and 'Kan den ikke læses' in t1 and pg.is_hidden('#scan') and pg.input_value('#bCode')=='',(t0,t1))
        c.close()
        # telefonens tilbage-knap lukker kameraet og bliver på Tilføj øl, så det, man har skrevet, ikke forsvinder
        c=b2.new_context(viewport={'width':390,'height':844},service_workers='block',permissions=['camera']); c.route(f'https://{HOST}/**',Mock().handle)
        c.add_init_script("window.BarcodeDetector=class{static async getSupportedFormats(){return['ean_13']}async detect(){return[]}}")
        pg=c.new_page(); pg.goto(URL+'#alle'); pg.wait_for_timeout(600); pg.goto(URL+'#tilfoej'); pg.wait_for_timeout(600); pg.fill('#bName','Halvt udfyldt'); pg.click('#scanAdd'); pg.wait_for_selector('#scan:not([hidden])',timeout=8000)
        inert=pg.evaluate("document.getElementById('app').inert"); pg.go_back(); pg.wait_for_timeout(700)
        st=(inert,pg.is_hidden('#scan'),pg.evaluate('location.hash'),pg.input_value('#bName'),pg.evaluate("document.getElementById('app').inert"),pg.evaluate('document.activeElement.id'),pg.evaluate("document.getElementById('scanV').srcObject.getTracks().every(t=>t.readyState==='ended')"))
        check('scanner: tilbage-knappen lukker kameraet og bliver på siden med det, man har skrevet',st==(True,True,'#tilfoej','Halvt udfyldt',False,'scanAdd',True),st)
        pg.click('#scanAdd'); pg.wait_for_selector('#scan:not([hidden])',timeout=8000); pg.keyboard.press('Escape'); pg.wait_for_timeout(700); h1=pg.evaluate('location.hash'); pg.go_back(); pg.wait_for_timeout(700)
        check('scanner: efter Esc fører tilbage-knappen til siden før',h1=='#tilfoej' and pg.evaluate('location.hash')=='#alle',(h1,pg.evaluate('location.hash')))
        c.close(); b2.close()
    # tvungne farver (fx Windows' høj kontrast): valgte stjerner og valgte knapper skal stadig se anderledes ud end de andre. Kun Chromium kan efterligne det.
    if os.environ.get('BROWSER','chromium')=='chromium':
        c=b.new_context(viewport={'width':390,'height':844},service_workers='block',forced_colors='active',reduced_motion='reduce'); c.route(f'https://{HOST}/**',Mock().handle); pg=c.new_page()
        pg.goto(URL+'robots.txt'); pg.evaluate("()=>localStorage.setItem('olrating-v1',JSON.stringify({me:'Lucas',langSet:1,beers:[{id:'fc1',name:'Kontrastøl',brewery:'Bryg',style:'Pilsner',addedBy:'A',date:'2026-11-01',img:''}],reviews:[]}))")
        pg.goto(URL+'#beer-fc1'); pg.wait_for_timeout(900); pg.click('.rate >> nth=0 >> [data-star="3"]'); pg.wait_for_timeout(200)
        st=pg.evaluate("(()=>{const r=document.querySelector('.rate'),c=s=>getComputedStyle(r.querySelector(s)).color;return [c('[data-star=\"1\"]'),c('[data-star=\"5\"]')]})()")
        pg.goto(URL+'#toplisten'); pg.wait_for_timeout(500)
        ch=pg.evaluate("[getComputedStyle(document.querySelector('[data-tab][aria-pressed=true]')).backgroundColor,getComputedStyle(document.querySelector('[data-tab][aria-pressed=false]')).backgroundColor]")
        check('tvungne farver: valgte stjerner og valgte knapper kan skelnes fra de andre',st[0]!=st[1] and ch[0]!=ch[1],(st,ch))
        c.close()
    # siden må ikke hoppe, mens den indlæses (Cumulative Layout Shift under 0,1, som Google kalder god). Måles kun i Chromium.
    if os.environ.get('BROWSER','chromium')=='chromium':
        cls={}
        for vw,h in [((390,844),''),((390,844),'#alle'),((1280,900),''),((1280,900),'#alle'),((390,844),'#om')]:
            c=b.new_context(viewport={'width':vw[0],'height':vw[1]},service_workers='block'); c.route(f'https://{HOST}/**',Mock().handle); pg=c.new_page()
            c.new_cdp_session(pg).send('Emulation.setCPUThrottlingRate',{'rate':4})
            pg.goto(URL); pg.wait_for_timeout(600)
            pg.add_init_script("window.__cls=0;new PerformanceObserver(l=>{for(const e of l.getEntries())if(!e.hadRecentInput)window.__cls+=e.value}).observe({type:'layout-shift',buffered:true})")
            pg.goto(URL+h); pg.wait_for_timeout(200); pg.evaluate('scrollTo(0,1200)'); pg.reload(); pg.wait_for_timeout(2000); cls[f'{vw[0]}{h or "#"}']=round(pg.evaluate('__cls'),3); c.close()
        check('siden hopper ikke, mens den indlæses (CLS under 0,1)',max(cls.values())<0.1,cls)
    # en ondsindet backup-fil må ikke ødelægge siden: forkerte typer, kode i navne, en ønskeliste, der ikke er en liste
    c=b.new_context(viewport={'width':390,'height':844},service_workers='block'); c.route(f'https://{HOST}/**',Mock().handle); pg=c.new_page(); perr=[]; pg.on('pageerror',lambda e:None if WK_NOISE(str(e)) else perr.append(str(e)))
    pg.goto(URL); pg.wait_for_timeout(1200); pg.evaluate("(()=>{const S=JSON.parse(localStorage.getItem('olrating-v1'));S.me='';S.wish=['x9'];localStorage.setItem('olrating-v1',JSON.stringify(S))})()"); pg.reload(); pg.wait_for_timeout(800)
    bad=os.path.join(tempfile.gettempdir(),'ond-backup.json')
    json.dump({'app':'olrating','me':{'x':1},'wish':{'a':1},'beers':[{'id':'ond1','name':'<img src=x onerror=window.__ond=1>','brewery':7,'style':None,'abv':'x'},'ikke et objekt',None],'reviews':[{'id':'ondr','beer':'ond1','who':['x'],'s':'x'},7]},open(bad,'w'))
    pg.goto(URL+'#profil'); pg.wait_for_timeout(400); pg.set_input_files('#importFile',bad); pg.wait_for_timeout(1500)
    st=json.loads(pg.evaluate("localStorage.getItem('olrating-v1')"))
    for h in ['','#profil','#alle','#buddies']: pg.goto(URL+h); pg.wait_for_timeout(300)
    check('backup: en ondsindet fil ødelægger ikke navn, ønskeliste eller siden',st.get('me')=='' and st.get('wish')==['x9'] and all(isinstance(r.get('who'),str) for r in st['reviews']) and not pg.evaluate('window.__ond') and not perr and len(pg.inner_text('#app'))>100,(st.get('me'),st.get('wish'),perr[:2]))
    json.dump({'app':'olrating','me':'  Sofie  ','wish':['x9','ok-2',{'x':1},'<script>'],'beers':[],'reviews':[]},open(bad,'w')); pg.goto(URL+'#profil'); pg.wait_for_timeout(300); pg.set_input_files('#importFile',bad); pg.wait_for_timeout(1200)
    st=json.loads(pg.evaluate("localStorage.getItem('olrating-v1')"))
    check('backup: et gyldigt navn og gyldige øl-id\'er bliver taget med',st.get('me')=='Sofie' and st.get('wish')==['x9','ok-2'],(st.get('me'),st.get('wish')))
    c.close()
    # navne, der også er navne på indbyggede ting i JavaScript, må ikke få siden til at gå ned
    c=b.new_context(viewport={'width':390,'height':844},service_workers='block'); c.route(f'https://{HOST}/**',Mock().handle); pg=c.new_page(); perr=[]; pg.on('pageerror',lambda e:None if WK_NOISE(str(e)) else perr.append(str(e)))
    pg.goto(URL); pg.wait_for_timeout(1200)
    pg.evaluate("""(()=>{const d=new Date().toISOString().slice(0,10),S=JSON.parse(localStorage.getItem('olrating-v1'));S.me='Lucas';
      S.beers=[{id:'p1',name:'constructor',brewery:'constructor',style:'toString',abv:5,date:d},{id:'p2',name:'hasOwnProperty',brewery:'__proto__',style:'valueOf',abv:5,date:d}];
      const r=(id,b,w,v,t)=>({id,beer:b,who:w,date:d,s:{look:v,aroma:v,taste:v,feel:v,overall:v},tags:t,again:1,text:''});
      S.reviews=[r('q1','p1','Lucas',4,['constructor']),r('q2','p2','Lucas',3,['__proto__']),r('q3','p1','constructor',4,['toString']),r('q4','p2','constructor',3,[]),r('q5','p1','__proto__',2,[]),r('q6','p2','__proto__',5,[]),r('q7','p1','toString',4,[])];
      S.follow=['constructor'];localStorage.setItem('olrating-v1',JSON.stringify(S))})()""")
    seen={}
    for h in ['','#buddies','#venner','#aarets','#toplisten','#beer-p1','#profil','#smager-constructor','#hjul']:
        pg.goto(URL+h); pg.wait_for_timeout(350); seen[h or '#']=len(pg.inner_text('#app'))>80
    check('navne som constructor, toString og __proto__ får ikke siden til at gå ned',not perr and all(seen.values()) and 'constructor' in pg.evaluate("(location.hash='#buddies',new Promise(r=>setTimeout(()=>r(document.getElementById('app').innerText),400)))"),(perr[:3],seen))
    c.close()
    # tekst fra brugerne må aldrig blive til kode på siden: alle felter får et forsøg på at køre et script
    c=b.new_context(viewport={'width':390,'height':844},service_workers='block'); c.route(f'https://{HOST}/**',Mock().handle); pg=c.new_page(); perr=[]; pg.on('pageerror',lambda e:None if WK_NOISE(str(e)) else perr.append(str(e)))
    pg.goto(URL); pg.wait_for_timeout(1200)
    pg.evaluate("""(()=>{const X=n=>`<img src=x onerror="window.__xss=(window.__xss||[]).concat('${n}')">"'><svg onload="window.__xss=(window.__xss||[]).concat('${n}s')">`,d=new Date().toISOString().slice(0,10),S=JSON.parse(localStorage.getItem('olrating-v1'));
      S.me='Lucas';S.beers=[{id:'x1',name:X('navn'),brewery:X('bryg'),style:X('stil'),abv:5,date:d,city:X('by'),note:X('note'),place:X('sted'),desc:X('beskr'),size:X('str'),country:X('land'),addedBy:'Lucas'},{id:'x2',name:'Almindelig',brewery:'Bryg',style:'Pilsner',abv:5,date:d}];
      const r=(id,b,w,v)=>({id,beer:b,who:w,date:d,s:{look:v,aroma:v,taste:v,feel:v,overall:v},tags:[X('tag')],again:1,text:X('tekst')});
      S.reviews=[r('y1','x1','Lucas',4),r('y2','x2','Lucas',3),r('y3','x1',X('smager'),4),r('y4','x2',X('smager'),3)];S.follow=[X('foelg')];S.wish=['x1'];S.tours=[{id:'tx1',name:X('tur'),date:d+'T20:00',meet:X('mød'),note:X('turnote'),host:'Lucas',stops:[{name:X('stop'),time:'20:00',addr:X('adr')}],members:[{name:X('med')},{name:'Lucas'}]}];localStorage.setItem('olrating-v1',JSON.stringify(S))})()""")
    pg.reload(); pg.wait_for_timeout(900)
    for lang in ('da','en'):   # den engelske udgave bygger nogle tekster om, så den testes også
        if lang=='en': pg.goto(URL+'#indstillinger'); pg.wait_for_timeout(300); pg.click('[data-setlang=en]'); pg.wait_for_timeout(900)
        for h in ['','#alle','#toplisten','#aarets','#swipe','#buddies','#hjul','#venner','#profil','#beer-x1','#sammenlign','#galleri','#smagning','#nyt','#dagbog','#kalender','#stilguide','#om','#genstande','#mad','#byttur','#byttur-tx1','#tilfoej']:
            pg.goto(URL+h); pg.wait_for_timeout(300)
        pg.goto(URL+'#beer-x1'); pg.wait_for_timeout(300)
        if pg.query_selector('#editBeer'): pg.click('#editBeer'); pg.wait_for_timeout(400)   # rettelsen fylder felterne med teksten
        for sel in ['.rv a[href^="#smager-"]','a[href^="#bryggeri-"]']:
            pg.goto(URL+'#beer-x1'); pg.wait_for_timeout(300)
            if pg.query_selector(sel): pg.click(sel); pg.wait_for_timeout(300)
    if pg.query_selector('#hjSpin'): pg.goto(URL+'#hjul'); pg.wait_for_timeout(300); pg.click('[data-hj=alle]'); pg.wait_for_timeout(200); pg.click('#hjSpin'); pg.wait_for_timeout(5200)
    xs=pg.evaluate("window.__xss||[]")
    check('ingen tekst fra brugerne bliver kørt som kode på nogen side',not xs and not perr,(xs[:6],perr[:3]))
    c.close()
    # mindre bevægelse: lykkehjulet vælger med det samme, og der er hverken loading screen eller drys
    c=b.new_context(viewport={'width':390,'height':844},service_workers='block',reduced_motion='reduce'); c.route(f'https://{HOST}/**',Mock().handle); pg=c.new_page()
    pg.goto(URL+'#hjul'); pg.wait_for_timeout(900); ld=pg.evaluate("getComputedStyle(document.getElementById('load')||document.body).display")
    if pg.query_selector('#hjSpin'): pg.click('#hjSpin'); pg.wait_for_timeout(250)
    check('mindre bevægelse: ingen loading screen, hjulet viser resultatet med det samme og uden drys',(pg.query_selector('#load') is None or ld=='none') and (pg.query_selector('#hjSpin') is None or pg.query_selector('#hjRes .hjr') is not None) and pg.query_selector('.dot') is None,ld)
    c.close()
    # widgets uden billeder: en øl uden billede sendes ikke, og widget-data virker stadig, også uden besøgstæller
    M0=Mock(); M0.has_besoeg=False; c=b.new_context(viewport={'width':390,'height':844},service_workers='block'); c.route(f'https://{HOST}/**',M0.handle); pg=c.new_page()
    pg.add_init_script("window.__w=[];window.__wi=[];window.OlratingApp={updateWidget:j=>window.__w.push(j),updateImages:j=>window.__wi.push(j)};")
    pg.goto(URL); pg.wait_for_timeout(2500); w0=json.loads(pg.evaluate("window.__w.at(-1)||'{}'")); wi0=pg.evaluate("window.__wi.length?JSON.parse(window.__wi.at(-1)):{}")
    pg.goto(URL+'#om'); pg.wait_for_timeout(500)
    check('uden besøgstæller og billeder: widget-data har ingen besøgstal, og Om viser tre tal',w0.get('site',{}).get('visits') is None and isinstance(wi0,dict) and pg.eval_on_selector_all('#omTal .ex-t','e=>e.length')==3,(w0.get('site'),wi0))
    c.close()
    # genstande fra Android-widgetten: tryk på "+1" i widgetten hentes ind, når siden åbnes. Forkerte værdier (tekst, null, et tidspunkt i fremtiden) må ikke ødelægge tælleren
    c=b.new_context(viewport={'width':390,'height':844},service_workers='block'); c.route(f'https://{HOST}/**',Mock().handle); pg=c.new_page()
    pg.add_init_script("window.__tk=0;window.OlratingApp={updateWidget:()=>{},updateImages:()=>{},takeUnits:()=>window.__tk++?'[]':JSON.stringify([Date.now()-60000,9e15,'x',null,{}])};")
    pg.goto(URL+'#genstande'); pg.wait_for_timeout(1500); un=ls(pg).get('units',[])
    check('widget: to tryk fra widgetten bliver til to genstande, og et tidspunkt i fremtiden bliver til nu',len(un)==2 and all(u['n']=='Fra widget' and u['t']<=__import__('time').time()*1000+5000 for u in un) and 'Fra widget' in pg.inner_text('#app'),un)
    c.close()
    # "Del som billede" i Android-appen gemmer billedet i telefonens Billeder gennem broen
    c=b.new_context(viewport={'width':390,'height':844},service_workers='block'); c.route(f'https://{HOST}/**',Mock().handle); pg=c.new_page()
    pg.add_init_script("window.__img=[];Object.defineProperty(navigator,'share',{value:undefined,configurable:true});window.OlratingApp={updateWidget:()=>{},updateImages:()=>{},saveImage:(d,n)=>{window.__img.push([d.slice(0,23),n]);return true}};if(!localStorage.getItem('olrating-v1'))localStorage.setItem('olrating-v1',JSON.stringify({me:'Lucas',beers:[{id:'ap1',name:'Appøl',brewery:'Bryg',style:'Pilsner',abv:5,size:'33 cl flaske',date:'2026-11-20',addedBy:'Lucas',img:''}],reviews:[]}))")
    pg.goto(URL+'#beer-ap1'); pg.wait_for_timeout(1200); pg.click('#cardBtn'); pg.wait_for_timeout(2500); sv=pg.evaluate('window.__img')
    check('app: Del som billede gemmer et JPEG-billede i telefonens Billeder og siger det',len(sv)==1 and sv[0][0]=='data:image/jpeg;base64,' and sv[0][1].endswith('.jpg') and 'gemt i Billeder' in pg.inner_text('#toast'),(sv,pg.inner_text('#toast')))
    c.close()
    # stregkode → Open Food Facts (efterlignet; testen rører aldrig den rigtige tjeneste)
    OFFQ=[]
    def off(route):
        u=route.request.url; OFFQ.append(u)
        if 'images.openfoodfacts.org' in u: return route.fulfill(status=200,content_type='image/jpeg',body=open(PHOTO,'rb').read(),headers={'Access-Control-Allow-Origin':'*'})
        code=u.split('/product/')[1].split('.json')[0]
        if code=='5741000001233': body={'status':1,'product':{'product_name':'Fjordens IPA','brands':'Limfjordens Bryghus, Coop','nutriments':{'alcohol_100g':6.2},'quantity':'33 cl','categories_tags':['en:beers','en:india-pale-ales'],'packaging_tags':['en:can'],'image_front_url':'https://images.openfoodfacts.org/images/products/574/100/000/1233/front_da.3.400.jpg'}}
        elif code=='5700000000011': body={'status':1,'product':{'product_name':'Fri Pilsner','brands':'Svaneke','categories_tags':['en:beers','en:non-alcoholic-beers']}}
        else: body={'status':0}
        route.fulfill(status=200,content_type='application/json',body=json.dumps(body),headers={'Access-Control-Allow-Origin':'*'})
    c=b.new_context(viewport={'width':390,'height':844},service_workers='block'); c.route(f'https://{HOST}/**',Mock().handle); c.route('https://*.openfoodfacts.org/**',off); pg=c.new_page()
    errs=[]; pg.on('console',lambda m: errs.append(m.text) if m.type=='error' and not WK_NOISE(m.text) else None)
    pg.goto(URL+'#tilfoej'); pg.wait_for_timeout(800)
    pg.fill('#bCode','5741000001234'); pg.wait_for_timeout(1200)
    check('stregkode: et nummer med forkert kontrolciffer slås ikke op',not OFFQ,OFFQ)
    pg.fill('#bCode','5741000001233'); pg.wait_for_timeout(2500)
    vals=pg.evaluate("['bName','bBrew','bAbv','bStyle','bSize'].map(i=>document.getElementById(i).value)")
    check('stregkode: navn, bryggeri, alkohol, stil, størrelse og billede bliver udfyldt',vals==['Fjordens IPA','Limfjordens Bryghus','6,2','IPA','33 cl dåse'] and pg.query_selector('#bImgPrev img') is not None and 'Hentet fra Open Food Facts' in pg.inner_text('#offHint'),(vals,pg.inner_text('#offHint')))
    check('stregkode: kun nummeret sendes',all(('5741000001233' in u and 'product' in u) or 'images.' in u for u in OFFQ) and len(OFFQ)==2,OFFQ)
    for k in ['look','aroma','taste','feel','overall']: pg.click(f'#addForm .rate[data-k="{k}"] [data-star="4"]')
    pg.fill('#addForm #rWho','Lucas'); pg.click('#addBtn'); pg.wait_for_timeout(2500)
    nb=[x for x in ls(pg)['beers'] if x.get('code')=='5741000001233']
    check('stregkode: øllen gemmes, og billedet krediteres Open Food Facts med link',nb and nb[0].get('imgBy')=='off' and pg.query_selector('#imgBy a[href="https://world.openfoodfacts.org/product/5741000001233"]') is not None,nb[:1])
    pg.goto(URL+'#'); pg.wait_for_timeout(300); pg.goto(URL+'#tilfoej'); pg.wait_for_timeout(600); pg.fill('#bName','Min egen'); pg.fill('#bCode','5701234567899'); pg.wait_for_timeout(2000)
    check('stregkode: ukendt nummer siger det, og det man selv har skrevet bliver stående',pg.input_value('#bName')=='Min egen' and 'findes ikke' in pg.inner_text('#offHint'),pg.inner_text('#offHint'))
    pg.goto(URL+'#'); pg.wait_for_timeout(300); pg.goto(URL+'#tilfoej'); pg.wait_for_timeout(600); pg.fill('#bCode','5700000000011'); pg.wait_for_timeout(2000)
    check('stregkode: en alkoholfri øl uden alkoholtal får hak i Alkoholfri',pg.is_checked('#bAf') and pg.input_value('#bName')=='Fri Pilsner' and 'alkoholfri' in pg.inner_text('#offHint'),pg.inner_text('#offHint'))
    pg.goto(URL); pg.wait_for_timeout(700); pg.fill('#q','5741000001233'); pg.wait_for_timeout(700)
    nb_known=pg.query_selector('[data-addcode]') is None   # øllen med den kode blev gemt ovenfor, så den findes
    pg.fill('#q','5700000000028'); pg.wait_for_timeout(700); pg.click('[data-addcode]'); pg.wait_for_timeout(1500)
    check('søgning: en ukendt stregkode tilbyder at tilføje øllen med koden',nb_known and pg.evaluate('location.hash')=='#tilfoej' and pg.input_value('#bCode')=='5700000000028',(nb_known,pg.evaluate('location.hash')))
    pg.goto(URL); pg.wait_for_timeout(700); pg.fill('#q','Helt Ukendt Øl'); pg.wait_for_timeout(700); pg.click('[data-addname]'); pg.wait_for_timeout(900)
    check('søgning: et ukendt navn tilbyder at tilføje øllen med navnet udfyldt',pg.input_value('#bName')=='Helt Ukendt Øl',pg.input_value('#bName'))
    check('stregkode: ingen fejl i konsollen',not errs,errs[:3])
    c.close()
    # offline via service worker
    # Her skal service workeren være med. Kald fra en side med service worker kan gå uden om den efterlignede database (set i WebKit),
    # så siden får at vide, at den er offline, og prøver slet ikke at synkronisere. Så rører testen aldrig den rigtige database.
    c=b.new_context(); c.route(f'https://{HOST}/**',Mock().handle); pg=c.new_page(); pg.add_init_script("Object.defineProperty(Navigator.prototype,'onLine',{get:()=>false})"); pg.goto(URL); pg.wait_for_timeout(3500)
    sw=pg.evaluate("navigator.serviceWorker.getRegistration().then(r=>!!(r&&r.active))")
    # en adresse, der ikke findes, må ikke erstatte forsiden i service workerens lager
    try: pg.goto(URL+'findes-ikke'); pg.wait_for_timeout(500)
    except Exception: pass
    c.set_offline(True); ok=False; how=[]
    for navn,nav in (('genindlæs',lambda: pg.reload()),('åbn igen',lambda: pg.goto(URL))):   # i Firefox fejlede genindlæsning uden net i testen. Derfor prøves også at åbne siden igen, og resultatet af begge skrives ud
        try: nav(); pg.wait_for_timeout(1200); ok=len(pg.inner_text('#app'))>100; how.append((navn,ok))
        except Exception as e: ok=False; how.append((navn,str(e)[:80]))
        if ok: break
    # I Firefox afviser testværktøjet al navigation uden net (NS_ERROR_OFFLINE), før service workeren bliver spurgt. Der kan tjekket ikke bruges.
    if os.environ.get('BROWSER')=='firefox': print('SPRING OVER [offline]: kan ikke prøves i Firefox i testen. Service worker aktiv:',sw)
    else: check('[offline] service worker active and page loads without net',sw and ok,(sw,how))
    c.close(); b.close()
# static checks
root=ROOT+'/'; s=open(root+'index.html').read(); sw=open(root+'sw.js').read()
miss=[f for f in re.findall(r"'\./?([\w./-]+\.\w+)'",sw.split('SHELL=')[1].split(']')[0]) if not os.path.exists(root+f)]
check('[filer] everything the service worker caches exists',not miss,miss)
loc=set(re.findall(r'(?:src|href)="((?:img|fonts|js)/[^"#?]+)"',s))|set(re.findall(r"url\(((?:img|fonts)/[^)]+)\)",s))|set(re.findall(r"'((?:img|js)/[\w./-]+)'",s))
miss=[f for f in loc if not os.path.exists(root+f)]; check('[filer] all referenced images, fonts and scripts exist',not miss,miss)
m=json.load(open(root+'manifest.webmanifest')); miss=[i['src'] for i in m['icons'] if not os.path.exists(root+i['src'])]; check('[filer] manifest valid, icons exist',not miss,miss)
dkc=s[s.index('const DKC='):s.index('};',s.index('const DKC='))]; pts=re.findall(r'\[([\d.]+),([\d.]+)\]',dkc); out=[q for q in pts if not(8.0<=float(q[0])<=15.3 and 54.5<=float(q[1])<=57.8)]
check('[kort] over 250 byer i tabellen, og alle ligger i Danmark',len(pts)>250 and not out,(len(pts),out[:3]))
check('[links] downloads point at fixed tags, none at latest','releases/latest' not in s and s.count('releases/download/android-app/olrating.apk')>=2 and 'desktop-app/olrating-windows.exe' in s)
check('[sikkerhed] no secret keys in repo',os.system(f"cd {root} && git grep -nIE 'sb_secret_|service_role|BEGIN (RSA |EC )?PRIVATE KEY|storePassword *= *\"[^\"]' -- . ':!docs' ':!CLAUDE.md' ':!supabase' ':!tests' >/dev/null")!=0)
print('ALL PASS' if all(res) else f'{res.count(False)} FAILED of {len(res)}')
sys.exit(0 if all(res) else 1)
