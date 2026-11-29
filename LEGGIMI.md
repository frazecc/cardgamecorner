# CardGameCorner buylist: come funziona

Il progetto legge la buylist Pokémon di CardGameCorner, la conserva in un database (Supabase) e la pubblica come
sito statico su GitHub Pages: <https://frazecc.github.io/cardgamecorner/>.

## Il percorso dei dati

1. **Scanner continuo** (`continuo.py`, workflow *Scanner continuo CardGameCorner*): legge il sito sorgente con un
   browser automatico, una ricerca per espansione (335 in tutto), e aggiorna carte e prezzi su Supabase. Un giro
   completo richiede circa 2 ore e si ripete di continuo.
2. **Supabase**: contiene l'archivio attivo (`cgc_cards`, `cgc_prices`) e lo stato dello scanner. Vedi `SUPABASE.md`.
3. **Pubblicazione** (`esporta_json.py`, workflow *Pubblica il sito e i dati*): ogni 20 minuti circa legge Supabase,
   scrive `data/*.json` e pubblica il sito (cartella `docs/`) su GitHub Pages.
4. **Il sito** (`docs/`): una pagina che legge solo quei file JSON (non interroga il database), tranne il semaforo
   di stato, che chiede a Supabase lo stato dello scanner con una chiave pubblica.

## Workflow

| Nome | Quando parte | A cosa serve |
|---|---|---|
| Scanner continuo CardGameCorner | si riavvia da solo (variabile `SCANNER_ATTIVO=true`), rete di sicurezza ai minuti 7 e 37 | tiene aggiornato il database |
| Pubblica il sito e i dati | minuti 5, 25 e 45 di ogni ora e a ogni modifica di `docs/` o `esporta_json.py` | aggiorna il sito |
| Backup del database | ogni notte alle 23:00 UTC | copia compressa di carte e prezzi (artefatto, resta 3 giorni) |
| Mantieni attive le esecuzioni programmate | ogni giorno | evita che GitHub disattivi le pianificazioni dopo 60 giorni senza attività |
| Buylist CardGameCorner in Supabase | solo a mano | scansione completa con importazione: strumento di emergenza |
| Prova lettura espansione | solo a mano | diagnostica: legge alcune espansioni senza scrivere sul database |

## Impostazioni su GitHub (Settings → Secrets and variables → Actions)

| Nome | Dove | Contenuto |
|---|---|---|
| `SUPABASE_SERVICE_ROLE_KEY` | Secret | chiave segreta (`sb_secret_...`): mai nel codice né nei file |
| `SUPABASE_URL` | Variable | indirizzo del progetto Supabase |
| `SUPABASE_PUBLISHABLE_KEY` | Variable | chiave pubblica (`sb_publishable_...`) per il semaforo; una chiave segreta viene rifiutata |
| `SCANNER_ATTIVO` | Variable | `true` = scanner acceso, `false` o assente = fermo |

## Il semaforo del sito

- **Verde**: scanner attivo, ultimo segnale entro 10 minuti.
- **Giallo**: segnale vecchio da 10 a 45 minuti, scanner in pausa o in riavvio; oppure sito non aggiornato da più di 3 ore.
- **Rosso**: errore grave segnalato dallo scanner, segnale fermo da oltre 45 minuti, oppure sito non aggiornato da più di 6 ore.
- **Grigio**: stato non disponibile.

## Operazioni comuni

- **Spegnere lo scanner**: `SCANNER_ATTIVO` = `false`, poi annulla l'esecuzione in corso da Actions.
- **Aggiornare il sito subito**: Actions → *Pubblica il sito e i dati* → Run workflow.
- **Rifare tutto da una scansione nuova**: Actions → *Buylist CardGameCorner in Supabase* → Run workflow
  (lascia vuota la casella `publish_only`). L'importazione viene riprovata da sola fino a 3 volte.
- **Controllare lo stato**: nel SQL Editor di Supabase, `select public.cgc_stato_pubblico();` (leggera) oppure
  `select * from public.cgc_salute;` (completa, ma impiega circa 30 secondi).

## Se qualcosa non va

| Sintomo | Cosa guardare |
|---|---|
| Semaforo rosso "Sito non aggiornato" | Actions → *Pubblica il sito e i dati*: ci sono esecuzioni recenti? Sono verdi? |
| Semaforo rosso o giallo per lo scanner | Actions → *Scanner continuo*: c'è un'esecuzione in corso? Controlla `SCANNER_ATTIVO` |
| Email "workflow failed" | apri l'esecuzione e il passaggio in rosso; l'errore è scritto nel log |
| Importazione fallita con codice `57014` | il limite di tempo del database è troppo basso: vedi `SUPABASE.md` |
| Scanner fermo con "il sito non restituisce carte" | il sito sorgente non risponde: riprova più tardi, non cancella nulla |

## Struttura del repository

- `continuo.py`, `scraper.py`: lettura del sito sorgente (browser automatico).
- `supabase_sync.py`: importazione di una scansione completa nel database.
- `esporta_json.py`: crea il sito e i dati JSON da Supabase.
- `backup_db.py`: backup notturno. `prova_lettura.py`: diagnostica.
- `docs/`: il sito (`index.html`, `style.css`, `filtri-buylist.js`, `dati-buylist.js`, `esporta-ricerca.js`).
- `supabase_schema.sql`, `supabase_incremental.sql`: parti dello schema del database (vedi `SUPABASE.md`).
- `tests/`: prove automatiche. Si lanciano da Actions ad ogni avvio dei workflow principali.
