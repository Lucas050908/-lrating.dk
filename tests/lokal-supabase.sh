#!/bin/sh
# Starter en lokal kopi af Supabase til tests/e2e_konto.py og lægger filerne i supabase/ ind i den.
# Kræver Docker og Supabase CLI (begge findes på GitHub). Skriver adresser og nøgler til den lokale kopi i /tmp/sb.env.
# Den rigtige database bliver ikke rørt.
set -e
cd "$(dirname "$0")/.."
# Kun det, login har brug for: database, login-motor, PostgREST, billedlager, indgang (Kong) og mailfanger
n=0
until supabase start -x studio,imgproxy,edge-runtime,logflare,vector,realtime,supavisor,postgres-meta; do
  n=$((n+1)); [ "$n" -ge 3 ] && { echo "Den lokale Supabase kunne ikke starte"; exit 1; }
  echo "Prøver igen om lidt ($n. gang)"; supabase stop --no-backup >/dev/null 2>&1 || true; sleep 8
done
supabase status -o env 2>/dev/null | grep -E '^[A-Z0-9_]+=' > /tmp/sb.env
. /tmp/sb.env
# client_min_messages=warning: ellers fylder "policy findes ikke, springer over" hele loggen første gang filerne køres
sql() { if command -v psql >/dev/null 2>&1; then PGOPTIONS='-c client_min_messages=warning' psql "$DB_URL" -v ON_ERROR_STOP=1 -q; else docker exec -i -e PGOPTIONS='-c client_min_messages=warning' supabase_db_olrating-test psql -U postgres -v ON_ERROR_STOP=1 -q; fi; }
# Samme filer og samme rækkefølge som i den rigtige database
for f in schema 002-slet-billeder 003-konto-mails-enig 004-mails 005-besoeg 006-graenser; do
  echo "== supabase/$f.sql"; sql < "supabase/$f.sql"
done
# Det planlagte mail-job fra 004 må ikke køre her: det kalder funktionen på den rigtige side
echo "select cron.unschedule('olrating-mails');" | sql >/dev/null 2>&1 || true
echo "notify pgrst, 'reload schema';" | sql
sleep 2
echo "Lokal Supabase klar: $API_URL"
