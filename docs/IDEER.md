# Idéer og ting, der venter

En liste over det, der ikke er lavet endnu, og hvorfor. Flyt et punkt til `CHANGELOG.md`, når det er lavet.

## Venter på Lucas
| Hvad | Hvad skal der til |
|---|---|
| Grænser mod spam | Kør `supabase/006-graenser.sql` i Supabase → SQL Editor (tager under et minut, se `DRIFT.md`) |
| Mails: tre DNS-linjer mangler hos one.com | MX og TXT på `send` og CNAME på `rsend` (DKIM er godkendt). De præcise værdier står i en tabel i `KONTO.md`, punkt 1.2. Tryk derefter Verify hos Resend, som lige nu står som "failed". Workflowet Tjek domæne skriver OK eller MANGLER ud for hver |
| Konto med kode på mail | Login er slået til på siden (09-12), men koderne kan kun sendes til jer selv, indtil mailtjenesten er sat op (`KONTO.md`, trin 1). Vil du prøve selv nu: lav punkt 1.4 (mailskabelonerne), som ikke kræver DNS |
| Hæv loftet for nye enheder | Supabase → Authentication → Rate Limits → anonyme brugere: fra 30 til fx 200 i timen. Ellers kan de sidste gæster til en stor smagning på samme wifi stå som "Ikke forbundet" (se `DRIFT.md`) |
| Dine egne øl ligger under to bruger-id'er | Du har tilføjet øl fra to enheder eller browsere, så den ene kan ikke rette den andens. Når kontoen er slået til, samles de ved at logge ind med samme mail begge steder. Har du ikke længere den ene enhed, kan Claude skrive en linje SQL, som du selv kører i Supabase |
| Mails om opdateringer | Opret funktionen `mails`, og kør `supabase/004-mails.sql` (`KONTO.md`, trin 2) |
| Android-appen skal kunne opdateres uden at blive afinstalleret | Lav en fast signeringsnøgle, og læg den i GitHub-secrets (se `DRIFT.md`) |
| Microsoft Store | Reservér navnet, og send de tre værdier fra Produktidentitet (se `STORE.md`). Bygningen af pakken er klar og mangler kun værdierne |
| Ret navn og by hos Punktum/one.com | "Lucas Valentin Ottesen" og "Nørresundby" |
| Nyt logo | Vælg et nummer fra 1 til 10.000 på plakaten. Så sætter `tools/logo-ud.py` det ind alle steder |
| Loading screen | Vælg et nummer fra 1 til 12 (nr. 7 bruges nu) |
| Ølspil med point | Ja eller nej. Bygges kun med point for at gætte og smage, ikke for at drikke |
| Kamera i Android-appen | Når man vælger billede i appen, åbnes kun galleriet, ikke kameraet. Skal appen også kunne tage billedet direkte? (Kræver en ændring i appen og en prøve på en rigtig telefon) |
| Når en øl slettes, forsvinder vennernes bedømmelser af den også | Sådan virker databasen nu (`on delete cascade`). Skal det være sådan, eller skal man ikke kunne slette en øl, andre har bedømt? |
| Prøv scanneren på en rigtig telefon | Tilføj øl → Scan, og Scan på forsiden. Er kun prøvet med et falsk kamera |

## Større ting, der kræver en beslutning
| Idé | Hvorfor den ikke bare er lavet |
|---|---|
| **Scan etiketten** (appen læser navn og alkoholprocent fra et billede) | Kræver tekstgenkendelse. Det bibliotek, der kan køre i browseren, fylder flere MB og skal ligge på siden. Alternativet er en betalt tjeneste. Stregkoden henter allerede navn, bryggeri og alkohol fra Open Food Facts, når øllen findes der. |
| **Smartwatch** (genstand-tæller på uret) | Kræver en helt separat app til Wear OS, som skal bygges og testes på et rigtigt ur. |
| **iPhone-app med widgets** | Kræver en Apple-udviklerkonto og en Mac til at bygge på. |
| **Når databasen bliver stor: gem den fælles liste i IndexedDB** | Alle øl og bedømmelser fra databasen ligger i localStorage, som højst kan rumme omkring 5 MB. Målt 28-11: 2.000 øl og 8.000 bedømmelser fylder 2 MB og virker fint (alle sider tegnes på under 0,1 sekund). 6.000 øl og 24.000 bedømmelser kan ikke gemmes. Når grænsen nås, kan man ikke gemme nye øl, og beskeden siger forkert, at billedet er for stort. Løsningen er at gemme databasens kopi i IndexedDB og kun egne ting i localStorage, og at hente kun det, der er ændret siden sidst (`updated_at`), i stedet for alt hvert 30. sekund. Målt med en telefon, der er 6 gange langsommere end en pc: 1.000 øl og 3.000 bedømmelser giver en synkronisering på 0,6 sekund hvert 30. sekund, også når intet er ændret (alt hentes, flettes og gemmes igen). Det er en større ombygning af synkroniseringen, og der er langt til grænsen. |
| **Kobl to enheder sammen uden mail** | I dag er hver enhed sin egen bruger, indtil kontoen med mail er slået til. Et alternativ, der ikke kræver mailtjeneste og DNS: enhed 1 viser en kode (eller en QR-kode), enhed 2 skriver den, og så kan begge rette de samme øl. Kræver en ny funktion i databasen (en SQL-fil, du skal køre) og en beslutning om to ting: skal enhed 2's ting flyttes over på enhed 1's bruger (enkelt, men kan ikke fortrydes), og hvad sker der, når en telefon bliver væk (uden mail er der ingen måde at komme ind igen). Kontoen med mail løser begge dele, så det er kun værd at bygge, hvis mailen trækker ud. |
| **Gmail som afsender af login-mails** | En genvej, hvis DNS-linjerne hos one.com driller: Supabase kan sende login-koderne gennem en Gmail-konto i stedet for Resend. Det kræver ingen DNS. Du laver selv en app-adgangskode i Google og sætter den ind i Supabase. Ulemper: afsenderen bliver Gmail-adressen og ikke domænet, og Gmail tillader kun et begrænset antal mails om dagen. Mails om opdateringer (trin 2 i `KONTO.md`) skal stadig bruge Resend. |
| **Google Play** | Kræver en udviklerkonto hos Google (engangsbeløb) og en fast signeringsnøgle. |

## Mindre idéer
- **Afstemning om Årets øl ("Folkets valg"):** Siden Årets øl kårer vinderen ud fra årets bedømmelser. En rigtig afstemning i december, hvor alle kan stemme på én af årets fem bedste, kunne være et tillæg. Kræver en lille tabel i databasen og en beslutning om, hvordan man undgår, at nogen stemmer flere gange.
- **Prøv siden på en rigtig iPhone:** Testene kører nu i Safaris motor på GitHub, men det er ikke det samme som en iPhone i hånden. Især swipe, deling af billeder og installation på hjemmeskærmen bør prøves.
- **Besked på telefonen når en ven bedømmer en øl** (notifikationer i appen). I dag kan man få det som mail, når kontoen er slået til.
- **Fælles ønskeliste til en smagning:** Lav en smagning ud fra de øl, gruppen har på ønskelisten.
- **Moderator-side:** En skjult side, hvor ejerne kan se anmeldt indhold og slette det uden at åbne Supabase.
- **Flyt fokus til overskriften ved sideskift:** Når man skifter side, bliver fokus på linket i menuen. En skærmlæser siger derfor ikke, at der er kommet en ny side. Mange sider af denne slags flytter fokus til den nye sides overskrift. Det ændrer, hvordan Tab opfører sig efter et sideskift, så det bør prøves med en rigtig skærmlæser (VoiceOver eller TalkBack) først.
- **Billeder fra før et login på en ekstra enhed kan ikke slettes af kontoen:** Når en enhed logger ind på en konto, der findes i forvejen, flyttes dens øl over på kontoen. Billederne bliver liggende i den gamle brugers mappe i lageret, og reglen siger, at man kun kan slette i sin egen mappe. Sletter man senere sådan en øl, forsvinder øllen, men billedfilen bliver liggende (ingen kan se den, men den fylder). Løsning: en regel mere i databasen, der lader ejeren af øllen slette dens billede. Gælder ikke en ny konto (den beholder sit bruger-id).
- **Login uden kode (passkey: fingeraftryk eller ansigt):** Ville gøre login på en ny enhed hurtigere end en kode på mail. Ikke undersøgt, om Supabase kan det endnu.
- **Flere byer på kortet,** eller et kort hvor man selv kan sætte prikken.
