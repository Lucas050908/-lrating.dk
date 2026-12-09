# Drift

## Domæne
- **ølrating.dk** (`xn--lrating-p1a.dk`) ejes af Lucas (Punktum bruger-id LVO64-DK) og udløber 24-11-2027.
- **Forhandler: one.com** (flyttet fra Simply.com den 25-11-2026, fordi Simply-kontoen ikke kunne kobles til Lucas' login).
- Navneservere: one.com (`ns01.one.com` og `ns02.one.com`), bekræftet hos .dk den 26-11-2026 kl. 00:00.
- **Huskeliste:** Ret registrantens navn til "Lucas Valentin Ottesen" og by til "Nørresundby" hos one.com/Punktum.

### DNS hos one.com
DNS → DNS records:

| Type | Navn | Værdi |
|---|---|---|
| A | (tom) | 185.199.108.153 |
| A | (tom) | 185.199.109.153 |
| A | (tom) | 185.199.110.153 |
| A | (tom) | 185.199.111.153 |
| CNAME | www | lucas050908.github.io |

Under "Standard DNS-indstillinger" er A for domænet og A for www **slået fra**. MX er slået til.
DNSSEC er slået fra under flytningen og kan slås til hos one.com, når alt kører stabilt.

### Tjek hvor domænet peger hen
Workflowet **Tjek domæne** (`.github/workflows/domaene.yml`) kan startes under Actions på GitHub. Det viser navneserverne hos .dk, hvad forhandlerens navneservere svarer, hvad de store DNS-tjenester ser, og om https virker. Til sidst tjekker det de fire DNS-linjer, Resend skal bruge til mails (`resend._domainkey`, MX og TXT på `send`, CNAME på `rsend`), og skriver OK eller MANGLER ud for hver. 28-11 kl. 15.35 sagde Resend: DKIM (`resend._domainkey`) er godkendt, de tre andre mangler.

## GitHub Pages
- Settings → Pages → Deploy from a branch → `main` / root.
- Filen `CNAME` indeholder `xn--lrating-p1a.dk`. Det kobler domænet på.
- **HTTPS:** Når certifikatet er udstedt, skal der være hak i **Enforce HTTPS** under Settings → Pages.
- Adresser i `index.html`, `robots.txt`, `sitemap.xml`, `404.html`, Android (`MainActivity`, `TopWidget`) og desktop (`main.js`) peger på `https://xn--lrating-p1a.dk/`.

## Fælles database (Supabase)
- **Konto:** Lucas, logger ind med GitHub. Organisation "olrating", gratis plan, projekt i EU.
- **Opsætning (gjort 25-11-2026 kl. 22:49–22:50):**
  1. SQL Editor → New query → indsæt `supabase/schema.sql` → Run.
  2. Authentication → Sign In / Providers → slå **Allow anonymous sign-ins** til.
- `supabase/002-slet-billeder.sql` er kørt (bekræftet af testen mod den rigtige database den 26-11-2026: billedet forsvinder, når en øl slettes).
- `supabase/003-konto-mails-enig.sql` (stemmer i "Enig eller uenig?", konto og mailvalg) er kørt (testen mod den rigtige database siger "kørt" 28-11-2026).
- **Mangler at blive kørt:** `supabase/004-mails.sql` (udsendelse af mails, se `docs/KONTO.md`) og `supabase/006-graenser.sql` (grænser mod spam).
- **Grænser mod spam:** `supabase/006-graenser.sql` gør, at én bruger højst kan oprette 40 øl i timen og 150 i døgnet, 60 bedømmelser i timen og 300 i døgnet, og lægge 60 billeder op i timen. Rettelser tæller ikke. Den anbefales, fordi alle kan skrive i databasen uden at logge ind, og siden henter alle øl. Kør den: Supabase → SQL Editor → indsæt hele filen → Run. Den kan køres flere gange. Testen mod den rigtige database skriver bagefter "supabase/006 (grænser mod spam): kørt".
- **Besøgstæller:** `supabase/005-besoeg.sql` slår tælleren til. Den er kørt (27-11-2026). Den kan køres igen uden skade: Supabase → SQL Editor → indsæt hele filen → Run.
- **Konto og mails:** Kræver en mailtjeneste (Resend), DNS-linjer hos one.com, to mailskabeloner og en funktion i Supabase. Hele opsætningen står trin for trin i `docs/KONTO.md`. Login er slået til på siden fra 09-12-2026. Indtil Resend er koblet til, sender Supabase kun til adresser i organisationens team, højst 2 mails i timen. Nøglen fra Resend må kun stå hos Resend og i Supabase. Login er prøvet mod Supabases egen login-motor i en lokal kopi (jobbet "Supabases egen motor" på GitHub). `supabase/config.toml` bruges kun af den test og ændrer ikke noget i den rigtige database.
- **Tjek at det virker:** Åbn ølrating.dk → Min profil. Nederst skal der stå "● Forbundet". Tilføj en øl på én enhed, og se den dukke op på en anden inden for et halvt minut.
- **Loft over nye anonyme brugere (bør hæves):** Hver ny enhed, der åbner siden, får en anonym bruger hos Supabase. Supabases login-motor tillader som standard kun 30 nye anonyme brugere i timen fra samme net (IP-adresse). Til en smagning eller byttur, hvor mange nye gæster åbner linket på samme wifi, kan loftet nås. De sidste gæster står så som "Ikke forbundet" (det, de laver, gemmes på deres egen enhed og deles senere), og der bliver kun plads til én ny enhed hvert andet minut. Hæv det under Supabase → Authentication → **Rate Limits**: feltet for anonyme brugere ("anonymous users"), til fx 200. Kan du ikke finde feltet, så skriv det til Claude. Indtil 04-12-2026 fik en ny enhed, der åbnede et link til en smagning, oprettet to brugere, så loftet blev nået efter 15 gæster. Det er rettet.
- **Max rows (Supabase → Project Settings → Data API):** Skal stå på 1000 (det er standard) eller mere. Siden henter øl og bedømmelser 1000 ad gangen og stopper, når et svar har færre end 1000. Sættes tallet lavere, tror siden, at den har fået det hele.
- **Moderation:** Alle kan tilføje øl. Brugere kan trykke "Anmeld" på andres øl og bedømmelser. Det sender en mail til fejlrapport-adressen med et id. Upassende indhold slettes i Supabase → Table Editor (`beers`, `reviews`, søg på id) eller Storage (`billeder`).
- Gratis-planen holder til 500 MB database og 1 GB billeder. Et projekt uden aktivitet i 7 dage bliver sat på pause og skal vækkes i dashboardet.

## Android-signering
For at opdateringer kan installeres oven i den gamle app, skal appen signeres med samme nøgle hver gang. Læg disse under Settings → Secrets and variables → Actions:
- `ANDROID_KEYSTORE_BASE64`: keystore-filen, base64-kodet
- `ANDROID_KEYSTORE_PASSWORD`: adgangskoden
- **Nøglen må aldrig committes.** `.gitignore` udelukker `*.keystore` og `*.jks`.

## Prøv de nye widgets på telefonen (2 minutter)
1. Afinstallér den gamle app. Hent `olrating.apk` fra GitHub-udgivelsen `android-app`, og installér den.
2. Åbn appen én gang, og vent til forsiden er vist. Så får widgets data og billeder.
3. Hold fingeren på hjemmeskærmen → Widgets → ølrating. Tilføj **Ugens øl med billede** og **Siden i tal**.
4. Tjek: Ugens øl viser et billede, hvis øllen har et. Siden i tal viser øl, bedømmelser og smagere. Besøg viser tallet fra databasen (`supabase/005-besoeg.sql` er kørt). En streg betyder, at appen ikke har hentet tallet endnu: åbn appen.
5. Tryk på hver widget. Ugens øl åbner øllen, og Siden i tal åbner Om.
6. Virker noget ikke, så tag et skærmbillede og send det. Skriv, hvilken telefon det er.

## Microsoft Store
Se [STORE.md](STORE.md) for trin for trin, tekster og skærmbilleder.
- Lucas har en Microsoft-udviklerkonto.
- **Det mangler:** Reservér navnet i Partner Center, og send de tre værdier fra *Produktidentitet* til udvikleren:
  - `Package/Identity/Name`
  - `Package/Identity/Publisher` (CN=…)
  - `PublisherDisplayName`
- **Derefter:** Desktop-workflowet bygger en `.appx`/`.msix`. Lucas uploader pakken i Partner Center og udfylder aldersvurdering (alkohol, 18+), privatlivspolitik (`https://ølrating.dk/#privatliv`) og skærmbilleder.

## Historik for hosting
- 25-11-2026 kl. 20:32: Siden kørte midlertidigt på `lucas050908.github.io/-lrating.dk`.
- 25-11-2026 ca. 22:00: Domænet blev flyttet til one.com. DNS virkede ca. kl. 22:03, og `CNAME` blev tilføjet kl. 22:04.

## Støtte og kontakter
- **Fejlrapporter:** andersenlucas84@gmail.com
- **one.com:** chat i kontrolpanelet, døgnåben
- **Simply.com:** ticket #862316 (gammel, kan lukkes)

## Besøgstælleren før og efter 005
005 blev kørt fredag 27-11-2026 kl. 14.50.
Før `supabase/005-besoeg.sql` er kørt, prøver hver enhed højst én gang i timen (husket i `localStorage` under `olrating-vis404`). Efter kørslen begynder tællingen derfor senest en time efter på enheder, der har prøvet før. Vil du se det med det samme på din egen telefon, så slet sidens data eller vent en time.

Testene tæller ikke med: De efterlignede tests har deres egen tæller, og testen mod den rigtige database svarer selv på kaldet til `besoeg` (fra 28-11-2026 kl. 16.30). Før det lagde hver kørsel omkring 5 besøg til.

## Test på GitHub: tjek hvert job
Jobbene for Safaris motor (WebKit) og Firefox må fejle uden at stoppe resten (`continue-on-error`). Så kan hele kørslen stå som grøn, selv om et af dem er rødt. Kig derfor på hvert job:
`gh run view <id> --json jobs -q '.jobs[]|"\(.name) \(.conclusion)"'`

Jobbet "Supabases egen motor" henter den nyeste udgave af Supabases værktøj og dens Docker-billeder hver gang (ca. 3 minutter i alt). Fejler det i trinnet "Start en lokal Supabase", er det som regel hentningen, der drillede: kør jobbet igen. Fejler et af tjekkene, uden at siden er ændret, kan Supabase have ændret noget i login-motoren. Så er det godt at vide, før det rammer den rigtige side: skriv det til Claude.

Safaris motor (WebKit) går i stå i flere sekunder ad gangen på GitHub, når mange vinduer er åbne i samme test og synkroniserer med den efterlignede database. Det er testmiljøet, ikke siden (prøvet 09-12-2026 med udgaven fra før login-ændringen: samme pauser). Derfor lukker `test_sync.py` hvert vindue, når testen er færdig med det. Laver du en ny del i `test_sync.py`, så luk dens vinduer til sidst (`side.context.close()`).

Kendt støj: I Safaris motor fejler tjekket "sprogmenuen skifter med det samme … og beholder stedet på siden" af og til på siden `#tilfoej` (set 04-12 og 09-12-2026). Det består, når jobbet køres igen, og i Chrome og Firefox.

Kendt støj: "Failed to load resource" i WebKit, når databasen svarer med en fejlkode, som testen selv fremkalder. Fra 28-11 tæller den kun ikke med, når der faktisk er kommet et fejlsvar fra databasen i den fane (`test_sync.py`).
