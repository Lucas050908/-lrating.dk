"""Midlertidig: finder, hvor Safaris motor (WebKit) går i stå i datotesten fra test_sync.py. Kun på en test-gren, ikke på main.
Kører datotesten alene i en frisk browser og skriver tid og tekstlængde for hver side."""
import json,os,sys,time
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from datetime import datetime
from zoneinfo import ZoneInfo
from mock_supabase import Mock,HOST
from playwright.sync_api import sync_playwright
URL=os.environ.get('SITE','http://localhost:8811/')
C={"look":4,"aroma":4,"taste":5,"feel":4,"overall":5}
ob=lambda i,n,img='':{"id":i,"name":n,"brewery":"Testbryg","style":"Pilsner","abv":5,"size":"33 cl flaske","date":"2026-11-20","addedBy":"Lucas","img":img}
sd={"beers":[ob('ud1','Dato-øl')],"reviews":[{"id":"rd1","beer":"ud1","who":"Lucas","date":"2026-10-24","s":C,"text":""}],"me":"Lucas",
    "tours":[{"id":"td1","name":"Fredagstur","date":"2026-11-28T19:30","meet":"Torvet","note":"","host":"Lucas","stops":[],"members":[{"name":"Lucas"}]}]}
T0=time.time()
def log(*a): print(f'{time.time()-T0:7.2f}s',*a,flush=True)
hang=[]
with sync_playwright() as p:
    b=getattr(p,os.environ.get('BROWSER','webkit')).launch()
    for fixed in [True,False]:
        for when in ['2027-01-01T00:30','2028-02-29T12:00','2026-03-29T02:30','2026-10-25T02:30','2026-12-31T23:59']:
            c=b.new_context(viewport={'width':390,'height':844},locale='da-DK',timezone_id='Europe/Copenhagen',service_workers='block'); MM=Mock(); c.route(f'https://{HOST}/**',MM.handle); pg=c.new_page()
            con=[]; pg.on('console',lambda m:con.append(m.type+': '+m.text[:160])); pg.on('pageerror',lambda e:con.append('pageerror: '+str(e)[:200])); pg.on('crash',lambda *_:con.append('CRASH'))
            if fixed: pg.clock.set_fixed_time(datetime.fromisoformat(when).replace(tzinfo=ZoneInfo('Europe/Copenhagen')))
            pg.add_init_script("if(!localStorage.getItem('olrating-v1'))localStorage.setItem('olrating-v1',%s);"%json.dumps(json.dumps(sd)))
            for h in ['','#aarets','#kalender','#toplisten','#profil','#dagbog','#beer-ud1','#byttur','#byttur-td1','#genstande']:
                t=time.time(); n0=len(MM.log)
                try:
                    pg.goto(URL+h,timeout=15000); tg=time.time()-t; pg.wait_for_timeout(250)
                    n=len(pg.inner_text('#app',timeout=8000)); log('ur' if fixed else 'rigtigt ur',when,h or '#forside','tekst',n,'goto %.2fs'%tg,'i alt %.2fs'%(time.time()-t),'kald',len(MM.log)-n0)
                except Exception as e:
                    hang.append((fixed,when,h)); log('HÆNGER','ur' if fixed else 'rigtigt ur',when,h or '#forside','%.2fs'%(time.time()-t),str(e).split('\n')[0][:160])
                    log('   kald til databasen under siden:',MM.log[n0:][-8:]); log('   konsol:',con[-8:])
                    try: log('   url:',pg.url)
                    except Exception as e2: log('   url fejlede',e2)
                    break
            try: c.close()
            except Exception as e: log('luk fejlede',e)
    b.close()
log('RESULTAT:','INGEN HÆNG' if not hang else 'HÆNG I '+str(hang))
sys.exit(1 if hang else 0)
