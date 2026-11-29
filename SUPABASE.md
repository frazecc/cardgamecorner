# Supabase: cosa c'è nel database

Progetto gratuito (limite 500 MB). Dimensione tipica: circa 350 MB, con picchi fino a circa 430 MB durante una
scansione completa con importazione. Si controlla con `select pg_size_pretty(pg_database_size(current_database()));`.

## Tabelle principali

| Tabella | Contenuto |
|---|---|
| `cgc_cards` | una riga per carta dell'archivio attivo (con il dato grezzo del sito in `source`) |
| `cgc_prices` | una riga per variante (lingua, condizione, foil, prezzi); gli indici pesano più della tabella |
| `cgc_active`, `cgc_imports` | quale archivio è attivo e la cronologia |
| `cgc_scanner`, `cgc_scan_queries` | stato dello scanner e le 335 ricerche (ultima scansione, errori) |
| `cgc_sync_jobs`, `cgc_sync_changes`, `cgc_sync_seen` | appoggio dell'importazione completa: dopo l'importazione `changes` e `seen` tornano vuote |
| `cgc_stato_cache` | cache da 20 secondi della funzione pubblica di stato |

## Viste e funzioni

- `cgc_buylist` (vista): le righe del sito, lette da `esporta_json.py`.
- `cgc_salute`, `cgc_stato_ricerche` (viste): controllo dello scanner. `cgc_salute` è pesante (circa 30 secondi).
- `cgc_delta_open`, `cgc_delta_ingest`, `cgc_delta_complete`: importazione di una scansione completa.
- `cgc_live_*`: scanner continuo (registrazione, assegnazione ricerche, salvataggio, pulizia).
- `cgc_stato_pubblico()`: restituisce solo stato e ultimo segnale dello scanner; è l'unica funzione eseguibile
  dagli utenti pubblici (ruolo `anon`) ed è quella che usa il semaforo del sito.

## Tempo massimo delle operazioni

Il ruolo `service_role` (usato dai workflow) ha `statement_timeout = 15min` e `lock_timeout = 2min`.
Se un'importazione fallisce con `57014 canceling statement due to statement timeout`, controlla i valori con:

```sql
select rolname, rolconfig from pg_roles where rolname = 'service_role';
```

e se mancano reimpostali:

```sql
alter role service_role set statement_timeout = '15min';
alter role service_role set lock_timeout = '2min';
notify pgrst, 'reload config';
```

Il ruolo pubblico `anon` ha un limite di 3 secondi: per questo il semaforo usa una funzione leggera con cache.

## Pulizia dei job rimasti a metà

Se un'importazione fallisce, può restare un job in `LOADING` con dati d'appoggio. Con nessuna importazione in corso:

```sql
begin;
truncate table public.cgc_sync_changes, public.cgc_sync_seen;
delete from public.cgc_sync_jobs where state = 'LOADING';
commit;
```

## Backup

Il workflow *Backup del database* salva ogni notte `cgc_backup.jsonl.gz` (una riga JSON per carta e per prezzo,
con tutte le colonne) e `manifest.json`. Gli artefatti si scaricano dalla pagina dell'esecuzione e scadono dopo 3 giorni.
Non esiste uno script di ripristino: se serve, si scrive sul file del giorno desiderato; l'alternativa è
rifare una scansione completa (vedi `LEGGIMI.md`).

## Nota sugli schemi SQL del repository

`supabase_schema.sql` e `supabase_incremental.sql` descrivono parte dello schema (importazione completa). Lo scanner
continuo, le viste di controllo e la funzione pubblica sono stati creati direttamente nel SQL Editor e non sono
tutti riprodotti qui: prima di ricreare il progetto da zero conviene esportare lo schema completo da Supabase.
