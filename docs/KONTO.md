# Konto og mails – sådan slås det til

**Login er slået til på siden** fra 9. december 2026: alle kan se boksen **Konto** på Min profil.
Men indtil trin 1 er færdigt, kan siden kun sende koder til jer selv. Uden egen mailtjeneste sender Supabase kun til adresser, der er med i jeres Supabase-organisation (Organization → **Team**), og højst 2 mails i timen for hele projektet.
Alle andre får beskeden "Siden kan ikke sende koder til alle endnu. Prøv igen senere." Tingene herunder kan kun ejerne gøre, fordi de kræver login hos Supabase, one.com og en mailtjeneste.

**Vil du prøve login selv allerede nu?** Lav punkt 1.4 (mailskabelonerne). Det kræver ingen DNS. Så kan du logge ind med den mail, du er med i Supabase-organisationen med.

**Hvad er prøvet:** Selve login-forløbet er prøvet mod Supabases egen login-motor i en lokal kopi af Supabase (testen `tests/e2e_konto.py`, som kører på GitHub ved hver ændring): ny konto, login på flere enheder, log ud og slet konto.
Det, der ikke kan prøves på forhånd, er jeres egen opsætning: DNS-linjerne, afsenderen og mailskabelonerne. Derfor er sidste punkt i hvert trin at prøve det.

**Se, hvor langt I er:** GitHub → Actions → **Test** → Run workflow. Jobbet "Den rigtige database" skriver linjer, der starter med `STATUS`: hvilke database-filer der er kørt, og om indstillingerne for login er rigtige.
Workflowet **Tjek domæne** skriver OK eller MANGLER ud for hver DNS-linje.

Der er to trin. **Trin 1** giver login med kode på mail. **Trin 2** giver mails om opdateringer. Trin 2 kræver trin 1.

> **Vigtigt om nøgler:** En nøgle fra mailtjenesten er en adgangskode. Den må kun stå hos Resend og hos Supabase.
> Send den aldrig i en chat, og læg den aldrig på GitHub.

## Det skal du bruge
- Login til [Supabase](https://supabase.com/dashboard) (projektet til ølrating.dk)
- Login til one.com (for at tilføje DNS-linjer)
- En gratis konto hos [Resend](https://resend.com). Gratis er nok til 100 mails om dagen og 3.000 om måneden.

---

## Trin 1: Login med kode på mail

> **Genvej, hvis du bare vil se det virke først:** Lav 1.1, 1.4 og 1.5, og spring 1.2 og 1.3 over. Så sender Supabase selv koden,
> men kun til den mailadresse, du selv bruger hos Supabase (den fra din GitHub), og højst 2 mails i timen.
> Det er nok til at prøve 1.6. Resend (1.2 og 1.3) skal til, før andre end dig kan få en kode.

### 1.1 Kør database-filen 003 (hvis du ikke allerede har gjort det)
1. Åbn filen: <https://raw.githubusercontent.com/Lucas050908/-lrating.dk/main/supabase/003-konto-mails-enig.sql>
2. Markér alt, og kopiér.
3. Supabase → **SQL Editor** → sæt ind → **Run**. Kommer der en advarsel om "Potential issues", så tryk Run alligevel.

Filen er sidst ændret den 26-11-2026 kl. 13:01. Har du kørt den før det, så kør den igen. Den kan køres flere gange uden at gøre skade.

### 1.2 Domænet hos Resend og DNS-linjerne
Kontoen hos Resend er oprettet, og domænet `xn--lrating-p1a.dk` blev oprettet dér den 26-11-2026 i region EU (Irland).
Resend tog imod domænet med ø uden problemer.

Tilbage er DNS. Der skal 4 linjer til. Den første (`resend._domainkey`) er lavet og godkendt. **Disse 3 mangler** (tjekket hos Resend 04-12-2026):

| Type | Navn (host) | Værdi | Prioritet |
|---|---|---|---|
| MX | `send` | `feedback-smtp.eu-west-1.amazonses.com` | 10 |
| TXT | `send` | `v=spf1 include:amazonses.com ~all` | |
| CNAME | `rsend` | `send.forge.rmta.net` | |

1. one.com → **DNS → DNS records**. Opret de tre linjer præcis som i tabellen. De rører ikke ved selve siden.
   Tallene kan også ses hos Resend → **Domains** → klik på domænet.
2. Resend står lige nu med status "failed", fordi linjerne har manglet i over tre dage. Når linjerne er lavet: tryk **Verify** hos Resend (eller skriv det til Claude, som kan trykke for dig).
   Det kan tage fra et par minutter til nogle timer, før den bliver grøn.

### 1.3 Kobl Resend til Supabase
1. Resend → **Settings → Integrations → Supabase → Connect**.
2. Vælg projektet til ølrating.dk og domænet. Afsender: navn `ølrating.dk`, adresse `hej@xn--lrating-p1a.dk`.
3. Resend udfylder selv mail-indstillingerne i Supabase. Du skal ikke kopiere nogen nøgle.

Tjek bagefter i Supabase → **Authentication → Emails → SMTP Settings**, at "Enable Custom SMTP" er slået til.

<details><summary>Hvis koblingen ikke virker: udfyld selv</summary>

Resend → **API Keys → Create API Key** (Sending access). Kopiér nøglen direkte over i Supabase → Authentication → Emails → SMTP Settings:

| Felt | Værdi |
|---|---|
| Sender email | `hej@xn--lrating-p1a.dk` |
| Sender name | `ølrating.dk` |
| Host | `smtp.resend.com` |
| Port | `465` |
| Username | `resend` |
| Password | nøglen fra Resend |
</details>

### 1.4 Få mailen til at vise en kode
Supabase → **Authentication → Emails → Templates**. Der skal rettes to skabeloner: **Change Email Address** og **Magic Link**.

For hver af de to:
1. Emne (Subject): `Din kode til ølrating.dk`
2. Indhold (Body): slet det, der står, og sæt indholdet af denne fil ind:
   <https://raw.githubusercontent.com/Lucas050908/-lrating.dk/main/supabase/mail-skabelon.html>
3. Gem.

Det vigtige er, at der står `{{ .Token }}` i indholdet. Det er det sted, koden bliver sat ind.

### 1.5 Tjek to indstillinger i Supabase
Supabase → **Authentication → Sign In / Providers**. Begge står rigtigt som standard, så det er kun et tjek:
1. **Allow anonymous sign-ins** skal være slået til (det er den i forvejen).
2. Under **Email**: **Confirm email** skal være slået til. Ellers kan alle skrive en hvilken som helst mailadresse og få kontoen uden en kode.

Testen mod den rigtige database skriver en linje `STATUS login:` med OK eller MANGLER for begge.

Der er to ting, I **ikke** behøver at røre (de stod her før):
- *Allow manual linking* skal ikke slås til. Login er prøvet mod Supabases egen motor med den slået fra.
- *Email OTP Length* må stå på hvad som helst fra 6 til 10. Siden tager imod alle længder.

### 1.6 Prøv det
1. Åbn <https://ølrating.dk> på din telefon, og gå til **Min profil**. Der er en boks, der hedder **Konto**.
2. Skriv din mail, og tryk på knappen. Der skal komme en mail med en kode inden for et minut.
3. Skriv koden. Der skal nu stå "Logget ind som …".
4. Prøv også på en anden enhed med samme mail. Så skal øllene fra begge enheder kunne rettes fra begge.

**Virker det** med en mail, der ikke er med i jeres Supabase-organisation, så er login klar for alle. Det er allerede slået til på siden (`KONTO=true` i `index.html`).

**Virker det ikke:**
| Det sker | Prøv |
|---|---|
| Der står "Siden kan ikke sende koder til alle endnu" | Resend er ikke koblet til Supabase endnu (1.3), så Supabase sender kun til adresser i jeres organisation. Til jer selv: brug den mail, I er med i organisationen med (Organization → Team). |
| Der kommer ingen mail | Resend → **Emails**: står mailen der? Hvis nej: tjek 1.3. Hvis ja med fejl: tjek at domænet er grønt (1.2). |
| Mailen har et link i stedet for en kode | Skabelonen mangler `{{ .Token }}` (1.4). |
| Der står "Vent … sek." | Det er normalt. Supabase sender højst én kode i minuttet til samme bruger. Knappen "Send koden igen" tæller ned. |
| "Koden passer ikke", selvom den er rigtig | Har du bedt om en ny kode, virker kun den nyeste. Ellers: skriv det til Claude. |
| "Der er sendt for mange mails" | Supabase → Authentication → **Rate Limits** → hæv "Rate limit for sending emails". |

---

## Trin 2: Mails om opdateringer

En bruger med konto kan slå fire slags mails til: nyheder om siden, når nogen bedømmer en øl man har tilføjet,
når en man følger bedømmer en øl, og når nogen melder sig til ens byttur eller stemmer i ens smagning.

### 2.1 Opret funktionen
1. Åbn filen: <https://raw.githubusercontent.com/Lucas050908/-lrating.dk/main/supabase/functions/mails/index.ts>. Markér alt, og kopiér.
2. Supabase → **Edge Functions → Deploy a new function → Via Editor**.
3. Navn: `mails` (præcis sådan, med små bogstaver).
4. Slet det, der står i editoren, sæt indholdet ind, og tryk **Deploy**.
5. Åbn funktionen → fanen **Details** → slå **Verify JWT with legacy secret** **fra** → gem.
   (Tjek den igen, hvis du senere retter funktionen. Nogle har oplevet, at den slår sig til igen.)

### 2.2 Giv funktionen en nøgle til Resend
1. Resend → **API Keys → Create API Key**. Navn: `mails`. Permission: **Sending access**.
2. Kopiér nøglen. Supabase → **Edge Functions → Secrets** → ny hemmelighed:
   - Navn: `RESEND_API_KEY`
   - Værdi: nøglen
3. Gem. Nøglen skal ikke gemmes andre steder.

To valgfri hemmeligheder samme sted:
- `MAIL_REPLY_TO`: en mailadresse, som svar på mailene skal havne i. Uden den ender svar hos `hej@…`, som ingen læser, medmindre I laver den postkasse hos one.com.
- `MAIL_FROM`: hvis mails skal komme fra en anden adresse, fx `ølrating.dk <nyt@xn--lrating-p1a.dk>`.

### 2.3 Kør database-filen 004
1. Åbn filen: <https://raw.githubusercontent.com/Lucas050908/-lrating.dk/main/supabase/004-mails.sql>
2. Markér alt, kopiér, sæt ind i Supabase → **SQL Editor** → **Run**.

Filen sætter et job op, så databasen selv kalder funktionen hvert 10. minut, men kun når der er noget at sende.

### 2.4 Prøv det
1. Log ind på din konto på siden, og sæt flueben ved **Nyheder om siden**.
2. Supabase → **Table Editor → mail_news → Insert row**. Udfyld `subject_da` (emne) og `body_da` (tekst). Gem.
3. Læs rækken igennem. Sæt så feltet **send** til `TRUE` (flueben), og gem.
4. Inden for 10 minutter skal mailen komme. Nederst i mailen er der et link til at afmelde.

Kommer den ikke: Supabase → Edge Functions → mails → **Logs**, og Resend → **Emails**.

---

## Sådan sender I en nyhed senere
Det er det samme som 2.4: Ny række i `mail_news`, læs den igennem, og sæt `send` til `TRUE`.

- `subject_en` og `body_en` er den engelske udgave. Er de tomme, får alle den danske.
- Teksten er almindelig tekst. En tom linje giver et nyt afsnit. Links, der starter med `https://`, bliver klikbare.
- **Den kan ikke fortrydes,** når fluebenet er sat. Den går til alle, der har slået nyheder til.

## Regler, som systemet selv holder
- En bruger får højst **én mail i timen**. Sker der flere ting, bliver de samlet i én mail.
- "En, jeg følger, har bedømt en øl" kommer højst **én gang om dagen**.
- Slår brugeren en slags mail fra, bliver det, der venter, slettet.
- Hver mail har et afmeld-link. Det virker uden login. Mailprogrammer som Gmail kan også vise deres egen afmeld-knap.
- Ingen får mail uden selv at have slået det til.

## Hvor ligger hvad
| Hvad | Hvor |
|---|---|
| Mailadresser og valg | Supabase (EU), tabellen `mail_prefs` og Supabases egne login-tabeller |
| Navn, ønskeliste og følger på kontoen | Supabase, tabellen `konto_data` (kun kontoen selv kan læse sin række) |
| Køen med mails | Supabase, tabellen `mail_queue` (ryddes selv op) |
| Udsendelsen | Supabase Edge Function `mails` (`supabase/functions/mails/index.ts`) |
| Selve afsendelsen | Resend |
| Teknisk forklaring | `docs/TEKNIK.md`, afsnittet Konto og afsnittet Mails |
