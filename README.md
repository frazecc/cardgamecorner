# CardGameCorner buylist

Sito che mostra, filtra e ordina la **buylist Pokémon di CardGameCorner** (i prezzi a cui il negozio acquista le carte),
aggiornato in automatico 24 ore su 24.

- **Sito pubblico:** <https://frazecc.github.io/cardgamecorner/>
- **Repository:** <https://github.com/frazecc/cardgamecorner> (pubblico)
- **Fonte dei dati:** <https://www.cardgamecorner.com/it/buylist-2026?game=pokemon>
- **Ultimo aggiornamento di questo documento:** 1 dicembre 2026
- **Stato del progetto:** concluso e funzionante. Questo file raccoglie tutto ciò che serve per capirlo, usarlo,
  mantenerlo e ricostruirlo.

Per chi è di fretta: vai a [Operazioni comuni](#operazioni-comuni) e a [Se qualcosa non va](#se-qualcosa-non-va).

---

## Indice

1. [Cos'è e come funziona in breve](#1-cosè-e-come-funziona-in-breve)
2. [Numeri di riferimento](#2-numeri-di-riferimento)
3. [Il percorso dei dati](#3-il-percorso-dei-dati)
4. [Struttura del repository](#4-struttura-del-repository)
5. [Workflow di GitHub Actions](#5-workflow-di-github-actions)
6. [Impostazioni su GitHub](#6-impostazioni-su-github)
7. [Il sito: funzioni per l'utente](#7-il-sito-funzioni-per-lutente)
8. [Formato dei file dati](#8-formato-dei-file-dati)
9. [Lo scanner continuo](#9-lo-scanner-continuo)
10. [L'importazione completa (strumento di emergenza)](#10-limportazione-completa-strumento-di-emergenza)
11. [Il database Supabase](#11-il-database-supabase)
12. [Il semaforo di stato](#12-il-semaforo-di-stato)
13. [Backup](#13-backup)
14. [Operazioni comuni](#operazioni-comuni)
15. [Se qualcosa non va](#se-qualcosa-non-va)
16. [Limiti, rischi e cose da tenere d'occhio](#16-limiti-rischi-e-cose-da-tenere-docchio)
17. [Sicurezza](#17-sicurezza)
18. [Prove automatiche](#18-prove-automatiche)
19. [Ricostruire tutto da zero](#19-ricostruire-tutto-da-zero)
20. [Storia del progetto, decisioni e lezioni imparate](#20-storia-del-progetto-decisioni-e-lezioni-imparate)
21. [Idee scartate e cose non fatte](#21-idee-scartate-e-cose-non-fatte)
22. [Glossario](#22-glossario)
23. [Appendice: definizioni SQL non presenti altrove](#23-appendice-definizioni-sql-non-presenti-altrove)

---

## 1. Cos'è e come funziona in breve

CardGameCorner pubblica una buylist online: per ogni carta indica quanto paga **in contanti (Cash)** e quanto
**in buono (Buono)**. Il sito ufficiale è lento da consultare e non permette di filtrare come serve, quindi questo
progetto:

1. **legge** il sito ufficiale con un browser automatico (Playwright), una ricerca per espansione;
2. **salva** carte e prezzi in un database (Supabase);
3. **pubblica** ogni 20 minuti circa una copia statica dei dati e una pagina web veloce con filtri avanzati,
   visualizzazione a elenco o a griglia, lista da vendere ed esportazione in Excel/CSV.

Tutto gira su **GitHub Actions** (gratuito perché il repository è pubblico) e **Supabase** (piano gratuito).
Non c'è nessun server da gestire. Il sito pubblicato **non interroga il database**: legge solo file JSON statici;
l'unica eccezione è il semaforo di stato, che chiede a Supabase una piccola informazione (vedi [§12](#12-il-semaforo-di-stato)).

---

## 2. Numeri di riferimento

| Cosa | Valore (inizio dicembre 2026) |
|---|---|
| Ricerche dello scanner | 335 (1 generale + 334 espansioni) |
| Carte | circa 34.400 |
| Varianti (righe di prezzo) | circa 224.700 |
| Giro completo dello scanner | circa 2 ore |
| Dimensione del database | circa 350 MB su 500 MB (picco circa 430 MB durante un'importazione completa) |
| Backup notturno | circa 18 MB compresso, conservato 3 giorni |
| Pubblicazione del sito | ogni 20 minuti circa (avviata dallo scanner), circa 4-5 minuti di lavoro ciascuna |
| Prove automatiche | circa 130 |

---

## 3. Il percorso dei dati

```
CardGameCorner (sito Angular)
        │  lettura con browser automatico (Playwright)
        ▼
 Scanner continuo  ──────►  Supabase (carte, prezzi, stato dello scanner)
 (continuo.py)                     │
                                   │ ogni 20 minuti
                                   ▼
                       esporta_json.py ── scrive data/*.json
                                   │
                                   ▼
                       GitHub Pages: sito statico (docs/ + data/)
                                   ▲
                                   │ solo lo stato (semaforo), chiave pubblica
                                   └── Supabase: funzione cgc_stato_pubblico()
```

Altri flussi:
- **Backup**: ogni notte `backup_db.py` salva carte e prezzi in un file compresso (artefatto di GitHub, 3 giorni).
- **Importazione completa** (a mano): `scraper.py` raccoglie tutto in un file di controllo, poi `supabase_sync.py`
  lo importa in Supabase. È uno strumento di emergenza: lo scanner continuo basta da solo.

---

## 4. Struttura del repository

```
.github/workflows/
    supabase_continuo.yml   scanner continuo (sempre acceso)
    pagine.yml              pubblicazione del sito (3 volte all'ora)
    backup.yml              backup notturno del database
    mantieni-attivo.yml     evita la disattivazione delle pianificazioni
    supabase.yml            scansione completa + importazione (solo a mano)
    prova_lettura.yml       diagnostica: legge alcune espansioni (solo a mano)
docs/                       il sito (copiato in sito/ e pubblicato)
    index.html              pagina e logica
    style.css               stile (tema chiaro e scuro)
    dati-buylist.js         caricamento dei file dati
    filtri-buylist.js       logica di filtri e ordinamenti
    esporta-ricerca.js      esportazione Excel/CSV dei risultati
continuo.py                 scanner continuo
scraper.py                  lettura del sito sorgente (usato dallo scanner e dall'importazione completa)
supabase_sync.py            importazione completa in Supabase
esporta_json.py             crea i file dati e il sito pubblicato
backup_db.py                backup notturno
prova_lettura.py            diagnostica (nessuna scrittura sul database)
supabase_schema.sql         parte dello schema (importazione completa)
supabase_incremental.sql    funzioni dell'importazione incrementale (cgc_delta_*)
requirements.txt            librerie Python (playwright, pandas, openpyxl, requests)
tests/                      prove automatiche (Python e JavaScript)
LEGGIMI.md, SUPABASE.md     versioni brevi di questa documentazione
README.md                   questo file
```

> **Attenzione:** lo schema SQL completo del database **non** è tutto nel repository. Vedi
> [§19](#19-ricostruire-tutto-da-zero) e l'[Appendice](#23-appendice-definizioni-sql-non-presenti-altrove).

---

## 5. Workflow di GitHub Actions

| Nome in Actions | File | Quando parte | Cosa fa |
|---|---|---|---|
| **Scanner continuo CardGameCorner** | `supabase_continuo.yml` | si riavvia da solo finché `SCANNER_ATTIVO=true`; rete di sicurezza ai minuti 7 e 37 di ogni ora; avvio manuale possibile | legge le 335 ricerche in cicli da circa 2 ore e aggiorna il database; ogni run dura al massimo circa 5 ore e ne parte un altro |
| **Pubblica il sito e i dati** | `pagine.yml` | **avviata dallo scanner ogni 20 minuti** (job `avvia-pubblicazioni` in `supabase_continuo.yml`); in più minuti 5, 25 e 45 di ogni ora (pianificazione di GitHub, **inaffidabile**); a ogni modifica di `docs/**`, `esporta_json.py` o del workflow; manuale | legge Supabase, scrive `data/*.json` e pubblica su GitHub Pages; è diviso in due job (`costruisci` e `pubblica`, come nel modello ufficiale di GitHub) con un secondo tentativo se GitHub risponde "0 artefatti" |
| **Backup del database** | `backup.yml` | ogni notte alle 23:00 UTC (mezzanotte in inverno, l'una d'estate); manuale | salva carte e prezzi in `cgc_backup.jsonl.gz` come artefatto, conservato 3 giorni |
| **Mantieni attive le esecuzioni programmate** | `mantieni-attivo.yml` | ogni giorno alle 04:17 UTC | se l'ultimo commit ha più di 20 giorni fa un commit vuoto; chiede a GitHub di riattivare le pianificazioni |
| **Buylist CardGameCorner in Supabase** | `supabase.yml` | solo a mano | scansione completa e importazione in Supabase (fino a 3 tentativi automatici); casella `publish_only` per riutilizzare una scansione già raccolta |
| **Prova lettura espansione** | `prova_lettura.yml` | solo a mano | legge alcune espansioni e salva screenshot e dettagli, **senza scrivere** sul database |
| *pages-build-deployment* | (automatico di GitHub) | — | costruzione standard di Pages; compare in Actions ma non è un nostro file |

Tutti i workflow principali eseguono prima le prove automatiche (circa 10 secondi). GitHub manda una **email quando un
workflow fallisce**: è il sistema di allarme principale.

---

## 6. Impostazioni su GitHub

Percorso: repository → **Settings** → **Secrets and variables** → **Actions**.

| Nome | Tipo | Contenuto |
|---|---|---|
| `SUPABASE_SERVICE_ROLE_KEY` | **Secret** | chiave segreta di Supabase (`sb_secret_…`). Mai nel codice, mai nei file, mai in una Variable |
| `SUPABASE_URL` | Variable | indirizzo del progetto Supabase (`https://…supabase.co`) |
| `SUPABASE_PUBLISHABLE_KEY` | Variable | chiave **pubblica** (`sb_publishable_…`) usata dal semaforo; `esporta_json.py` rifiuta qualsiasi chiave che non cominci così |
| `SCANNER_ATTIVO` | Variable | `true` = scanner acceso e che si riavvia da solo; `false` o assente = fermo |

Altre impostazioni:
- **Settings → Pages → Build and deployment → Source** deve essere **GitHub Actions** (non "Deploy from a branch").
- **Notifiche:** `github.com/settings/notifications`, sezione **Actions**, per ricevere le email di errore.

---

## 7. Il sito: funzioni per l'utente

### Ricerca e filtri
- **Nome carta**: cerca senza badare agli accenti, anche nel nome inglese. Il campo sta subito sopra l'elenco dei risultati.
- **Espansione**: tendina a scelta multipla con ricerca scrivendo. All'inizio sono tutte selezionate. Pulsanti
  *Seleziona tutte*, *Deseleziona tutte* e *Solo queste* (compare scrivendo). Accanto a ogni nome c'è il numero di carte
  (secondo gli stati scelti); le espansioni senza carte compaiono in grigio.
- **Numero / Serial**, **Cash min**, **Buono min** (predefinito 0,01 €, per escludere le righe senza prezzo).
- **Filtri avanzati** (riga a scomparsa con contatore dei filtri attivi): **Cash max**, **Buono max**, **Foil**,
  **1ª edizione**.
- **Lingua**, **Condizione**, **Rarità** (elenco scorrevole) e **Solo Hot card**.
- **Stato offerta**: *Prezzo disponibile*, *Valutazione su richiesta*, *Senza prezzo*, *Esclusa*.
- **Azzera filtri** (con il numero di modifiche) e **Copia link**: i filtri finiscono nell'indirizzo (`#f=…`), quindi
  un link riapre la stessa ricerca.

### Ordinamento
In cima le voci più usate: *Buono ↓/↑*, *Cash ↓/↑*, *Nome A-Z*, *Nome Z-A*, *Senza ordine*. Sotto, "Altri ordinamenti":
differenza Buono−Cash (↓/↑), rapporto Buono/Cash (↓/↑), espansione. Le righe senza i prezzi necessari vanno in fondo.

### Visualizzazione
- **Griglia** (predefinita) o **Elenco**, con un doppio pulsante sempre visibile sopra i risultati; la scelta resta
  salvata nel browser.
- **Griglia**: carta grande con **Cash in basso a sinistra** e **Buono in basso a destra**; colonne automatiche
  (2 su telefono, 3 da 600 px, 4 da 900 px, 5 da 1300 px) oppure fisse da 1 a 6 in *Impostazioni*.
- **Elenco**: tabella compatta con righe alternate e riga evidenziata al passaggio del mouse; le colonne si possono
  nascondere dal menu *Colonne* (scelta salvata nel browser).
- Un clic su un'immagine la ingrandisce.

### Lista da vendere
Il pulsante con il **carrello** su ogni riga o scheda aggiunge quella variante alla lista; la barra in basso mostra
quantità e totali **Cash** e **Buono**. Dal pannello si cambiano le quantità, si tolgono righe, si esporta in **CSV**
(con separatore `;` e prezzi in formato italiano) e si svuota. La lista resta salvata nel browser (non è condivisa).

### Altro
- **Esporta Excel / CSV** dei risultati filtrati.
- **Impostazioni**: tema chiaro/scuro, righe per pagina, colonne in griglia.
- **Semaforo di stato** e riga "Dati aggiornati il …".
- Le **carte doppie** (stessa carta e stessa variante con gli stessi prezzi, che il sito sorgente elenca due volte) si
  vedono una sola volta.

---

## 8. Formato dei file dati

`esporta_json.py` scrive nella cartella `data/` del sito:

| File | Contenuto |
|---|---|
| `prezzi.json` | carte con stato *PREZZO DISPONIBILE* |
| `richiesta.json` | *VALUTAZIONE SU RICHIESTA* |
| `senza-prezzo.json` | *SENZA PREZZO BUYLIST* |
| `escluse.json` | *ESCLUSA DALLA BUYLIST* |
| `meta.json` | data di generazione, conteggi, valori per le caselle dei filtri, elenco espansioni |
| `stato.json` | stato dello scanner al momento della pubblicazione (per il semaforo statico) |
| `config.json` | indirizzo di Supabase e chiave **pubblica** (solo se `SUPABASE_PUBLISHABLE_KEY` è valida) |

**File dei gruppi** (raggruppati per carta):

```json
{
  "campi_variante": ["language","condition","foil","first_edition","buylist","credit","status"],
  "carte": [
    { "k": "chiave-carta", "n": "Nome", "en": "Nome inglese", "e": "Espansione", "s": "numero",
      "i": "indirizzo-immagine", "ra": "Rare Holo", "h": 1,
      "v": [["Italiano","NM/M","","",1.4,3,"PREZZO DISPONIBILE"]] }
  ]
}
```
`ra` (rarità) e `h` (Hot card) compaiono solo se la carta li ha. `buylist` è il Cash, `credit` il Buono; i prezzi
mancanti sono `null`.

**`meta.json`**: `generato_il`; `conteggi` (`righe` totali e per gruppo); `valori_filtri` (per gruppo: lingua,
condizione, foil, prima edizione, rarità, ciascuno come coppie `[valore, numero di righe]`); `espansioni`
(`[{n, c:{gruppo: numero di carte}}]`, comprese le espansioni vuote, prese dalle ricerche dello scanner);
`dati_controllati_dal` / `dati_controllati_fino_al`.

**Regole dell'esportazione:**
- Le righe sono lette dalla vista `cgc_buylist` a blocchi di 1000, con "keyset" (nessun OFFSET).
- Si rifiuta di pubblicare se legge meno di 1000 righe, per non svuotare il sito per errore.
- Le righe **identiche in tutto** (stessa carta, variante e prezzi) vengono mostrate una volta sola; righe con prezzi
  diversi restano entrambe. Nel database non cambia nulla.
- Rarità e Hot card vengono dal dato grezzo della carta (`source->product->>Rarity` e `HotBuyList`); il punto finale della
  rarità viene tolto ("Rare Holo." → "Rare Holo"). Se non sono leggibili il sito funziona comunque.
- Lo stato dello scanner è letto con la funzione leggera `cgc_stato_pubblico`; se manca, ripiega sulla vista pesante `cgc_salute`.

---

## 9. Lo scanner continuo

File: `continuo.py` (usa `scraper.py` per leggere il sito e `supabase_sync.py` per il client).

**Come lavora.** All'avvio apre il sito con Chromium e registra le 335 ricerche. Poi in ciclo: chiede al database
quale ricerca è più "vecchia" (`cgc_live_claim`), la legge pagina per pagina, salva le carte a blocchi di 50
(`cgc_live_save_page`), segna la ricerca completata (`cgc_live_finish`) e lancia la pulizia delle carte sparite
(`cgc_live_clean`). Ogni pagina ha un tempo massimo di 120 secondi. Un run dura al massimo circa 5 ore (19.000 s) più
un margine, poi il job `riavvia` ne lancia un altro.

**Protezioni contro un sito che non risponde** (introdotte dopo l'incidente del 25 novembre, vedi [§20](#20-storia-del-progetto-decisioni-e-lezioni-imparate)):
1. una ricerca che restituisce **zero carte** viene ricontrollata con una **sessione nuova** del browser;
2. se è ancora vuota, si legge una **ricerca di controllo** (di solito una piccola: *Southern Islands*, *Jungle*, *Base*
   o *Fossil*). Se anche quella è vuota il sito è "muto": lo scanner **si ferma senza segnare nulla come completato** e
   senza cancellare niente (run rosso → email);
3. la **sessione del browser si rinnova ogni 30 minuti**;
4. dopo 6 errori consecutivi lo scanner si ferma;
5. se in un run vengono tolte **più di 500 carte**, il lavoro viene completato (il database segue la realtà) ma il run
   termina "rosso" come **avviso** (email): serve a controllare che il sito sorgente le abbia davvero tolte.

**Accensione.** Variabile `SCANNER_ATTIVO` = `true`. Se è `false` o assente, restano possibili solo avvii manuali.

---

## 10. L'importazione completa (strumento di emergenza)

Workflow *Buylist CardGameCorner in Supabase*. Non ha una pianificazione: lo scanner continuo rilegge già tutto.
Serve per ripartire da zero o per un controllo.

1. `scraper.py` legge tutte le 335 ricerche (circa 2 ore) e scrive un file di controllo (checkpoint) e un Excel.
2. `supabase_sync.py` importa il checkpoint a blocchi con le funzioni `cgc_delta_open`, `cgc_delta_ingest` e
   `cgc_delta_complete`: carica solo le differenze rispetto all'archivio attivo e alla fine lo sostituisce in modo atomico.
3. Il passaggio finale (`cgc_delta_complete`) è una sola transazione che può durare a lungo: il programma **ritenta ogni
   30 secondi per fino a 60 minuti**; dopo 5 errori consecutivi di tempo massimo (`57014`) si ferma con un messaggio
   che spiega come correggere il limite del database.
4. Il workflow riprova l'intera importazione **fino a 3 volte** (pausa di 3 minuti) sullo stesso checkpoint; l'importazione
   è idempotente.

Opzioni: `publish_only` (usa un checkpoint di un run precedente) con `source_run_id` (numero dell'esecuzione). I
checkpoint restano tra gli artefatti per 30 giorni.

---

## 11. Il database Supabase

Progetto gratuito (limite 500 MB). Tabelle, viste e funzioni (tutte con prefisso `cgc_`):

**Tabelle**

| Tabella | Contenuto |
|---|---|
| `cgc_cards` | una riga per carta dell'archivio attivo; `source` contiene il dato grezzo del sito (con `product`, `Rarity`, `HotBuyList`, …) |
| `cgc_prices` | una riga per variante (lingua, condizione, foil, 1ª edizione, `buylist`, `credit`, `evaluation`, `excluded`, `id_occurrences`, dato grezzo) |
| `cgc_active`, `cgc_imports` | archivio attivo e cronologia delle importazioni |
| `cgc_scanner` | stato dello scanner (ultimo segnale, ricerca in corso, ultima pulizia, …) |
| `cgc_scan_queries` | le 335 ricerche (ultima scansione completata, errori, `active`) |
| `cgc_sync_jobs`, `cgc_sync_changes`, `cgc_sync_seen` | appoggio dell'importazione completa; dopo l'importazione `changes` e `seen` tornano vuote |
| `cgc_stato_cache` | cache da 20 secondi della funzione pubblica di stato |

**Viste**: `cgc_buylist` (le righe lette per il sito), `cgc_salute` (controllo completo dello scanner; **molto lenta,
circa 30 secondi**), `cgc_stato_ricerche` (stato di ogni ricerca).

**Funzioni**: `cgc_delta_open`, `cgc_delta_ingest`, `cgc_delta_complete`, `cgc_live_register`, `cgc_live_claim`,
`cgc_live_save_page`, `cgc_live_finish`, `cgc_live_fail`, `cgc_live_clean`, `cgc_stato_pubblico` (pubblica, leggera).

### Tempi massimi dei ruoli (molto importante)

| Ruolo | `statement_timeout` | Note |
|---|---|---|
| `anon` | 3 s | visitatori del sito (solo `cgc_stato_pubblico`) |
| `authenticated` | 8 s | non usato |
| `authenticator` | 8 s (`lock_timeout` 8 s) | ruolo di connessione dell'API |
| **`service_role`** | **15 min** (`lock_timeout` 2 min) | **impostato a mano**; usato da tutti i workflow |

Senza questa impostazione la conferma finale dell'importazione falliva con `57014 canceling statement due to
statement timeout` (limite ereditato di 8 secondi). Per verificare o reimpostare:

```sql
select rolname, rolconfig from pg_roles where rolname = 'service_role';

alter role service_role set statement_timeout = '15min';
alter role service_role set lock_timeout = '2min';
notify pgrst, 'reload config';
```

### Spazio
```sql
select pg_size_pretty(pg_database_size(current_database())) as totale;
select relname, pg_size_pretty(pg_table_size(oid)) as tabella, pg_size_pretty(pg_indexes_size(oid)) as indici
from pg_class where relkind = 'r' and relname in ('cgc_prices', 'cgc_cards');
```
Il pannello di Supabase aggiorna la dimensione con ritardo (anche ore): fidati di questa query.

---

## 12. Il semaforo di stato

Sotto il titolo del sito c'è un pallino colorato con una frase. Ogni 30 secondi la pagina chiede a Supabase lo stato dello
scanner con la funzione pubblica `cgc_stato_pubblico()` (chiave pubblica, solo lettura, risposta in cache per 20
secondi per non pesare sul database). L'età dell'ultimo segnale è calcolata con l'orologio del server e scorre in pagina.

| Colore | Quando |
|---|---|
| **Verde** | stato `OK` e ultimo segnale entro 10 minuti ("Tutto ok · ultimo segnale 20 s fa") |
| **Giallo** | ultimo segnale da 10 a 45 minuti; oppure uno stato diverso da `OK` che non sia un errore ("in pausa o in attesa") |
| **Rosso** | stato con "ATTENZIONE" o "ERRORE", oppure ultimo segnale oltre 45 minuti ("Scanner fermo") |
| **Grigio** | stato non disponibile |

Se Supabase non risponde, il semaforo ripiega sul file statico `stato.json` e sull'età della pubblicazione: giallo oltre
**3 ore** senza aggiornamenti del sito, rosso oltre **6 ore**.

Gli stati calcolati dal database (vedi anche l'[Appendice](#23-appendice-definizioni-sql-non-presenti-altrove)):
`NESSUN SEGNALE` (nessun battito), `ATTENZIONE: SCANNER FERMO` (ultimo battito oltre 20 minuti fa),
`ATTENZIONE: DATI VECCHI` (carta controllata da più tempo oltre 48 ore fa), `OK`.

La funzione e la sua tabella di cache **non sono nel repository**: il codice SQL completo è nell'Appendice.

---

## 13. Backup

`backup_db.py` (workflow *Backup del database*) legge `cgc_cards` e `cgc_prices` dell'archivio attivo, a blocchi, e scrive
`cgc_backup.jsonl.gz` (una riga JSON per ogni carta e per ogni prezzo, con **tutte** le colonne) e `manifest.json`
(data, archivio, conteggi). Rifiuta di creare un backup vuoto. Il file è un artefatto del workflow e **scade dopo
3 giorni**: GitHub cancella da solo i più vecchi. Si scarica dalla pagina dell'esecuzione, sotto **Artifacts**.

**Non esiste uno script di ripristino.** Il formato permette di scriverne uno; l'alternativa è rifare una scansione
completa (vedi [§14](#operazioni-comuni)). Poiché il repository è pubblico, gli artefatti sono scaricabili da chiunque abbia un
account GitHub: i dati sono quelli della buylist pubblica, nessuna chiave vi compare.

---

## Operazioni comuni

| Cosa | Come |
|---|---|
| **Aggiornare subito il sito** | Actions → *Pubblica il sito e i dati* → Run workflow |
| **Spegnere lo scanner** | Settings → Variables → `SCANNER_ATTIVO` = `false`; poi in Actions apri l'esecuzione in corso → Cancel workflow |
| **Riaccendere lo scanner** | `SCANNER_ATTIVO` = `true`; poi Actions → *Scanner continuo* → Run workflow (altrimenti riparte alla prossima pianificazione) |
| **Controllare lo stato** | semaforo del sito; oppure in SQL Editor `select public.cgc_stato_pubblico();` (leggera) o `select * from public.cgc_salute;` (completa, circa 30 s) |
| **Rifare tutto da una scansione nuova** | Actions → *Buylist CardGameCorner in Supabase* → Run workflow, con `publish_only` **vuota**; poi *Pubblica il sito e i dati* |
| **Riprovare un'importazione fallita** | stesso workflow con `publish_only` **spuntata** e `source_run_id` = numero dell'esecuzione (alla fine dell'indirizzo `…/actions/runs/NUMERO`) |
| **Provare la lettura del sito** | Actions → *Prova lettura espansione* (nomi separati da `|`); salva screenshot tra gli artefatti |
| **Scaricare un backup** | Actions → *Backup del database* → esecuzione → Artifacts |
| **Cambiare lo stile del sito** | modifica `docs/style.css`; la pubblicazione parte da sola |
| **Lanciare le prove** | si eseguono da sole nei workflow; a mano: `python -m unittest discover -s tests -q` e `node tests/js/test_filtri.js` |

**Pulizia di importazioni rimaste a metà** (con nessuna importazione in corso):
```sql
begin;
truncate table public.cgc_sync_changes, public.cgc_sync_seen;
delete from public.cgc_sync_jobs where state = 'LOADING';
commit;
```
Verifica: `select id, state from public.cgc_sync_jobs order by started_at desc;` deve mostrare solo `COMPLETE`.

---

## Se qualcosa non va

| Sintomo | Cosa significa e cosa fare |
|---|---|
| **Semaforo rosso "Sito non aggiornato"** | la pubblicazione non parte o fallisce. Actions → *Pubblica il sito e i dati*: esecuzioni recenti? Verdi? Le pubblicazioni partono dal job `avvia-pubblicazioni` dello scanner: se lo scanner è fermo non partono, e la pianificazione di GitHub da sola è inaffidabile (a volte passano ore). Lancia la pubblicazione a mano e controlla lo scanner |
| **Pubblicazione rossa, passaggio finale "Found 0 artifact(s)"** | problema intermittente di GitHub (non vede subito l'artefatto). Il workflow aspetta 20 secondi e ritenta dopo 90; se persiste, rilancia a mano |
| **Semaforo rosso o giallo per lo scanner** | Actions → *Scanner continuo*: c'è un'esecuzione in corso? `SCANNER_ATTIVO` è `true`? Guarda l'ultimo errore con `select * from public.cgc_salute;` (colonne `ultimo_errore*`) |
| **Email "All jobs have failed" dello scanner** | apri l'esecuzione e il passaggio in rosso. Cause note: il sito sorgente non risponde ("il sito non restituisce carte…": non ha cancellato nulla, si riprova da solo), oppure l'avviso di molte carte tolte (>500) |
| **Importazione con codice `57014`** | limite di tempo del database troppo basso: reimposta il limite di `service_role` ([§11](#11-il-database-supabase)) |
| **`data/meta.json` 404 sul sito** | pubblicazione incompleta o in corso (aspetta un minuto e Ctrl+F5); controlla Settings → Pages → Source = *GitHub Actions* |
| **Il sito non mostra la rarità o "Hot card"** | l'esportatore non ha potuto leggerle dal database (compare un avviso nel log del passaggio "Genera il sito e i dati"); il resto funziona |
| **Semaforo grigio** | manca `config.json`: controlla la variabile `SUPABASE_PUBLISHABLE_KEY` (deve cominciare con `sb_publishable_`) e la funzione `cgc_stato_pubblico` |
| **Scanner che non trova carte dopo un cambio del sito sorgente** | il sito ha cambiato struttura: usa *Prova lettura espansione* per vedere cosa legge (screenshot) e controlla i selettori in `scraper.py` ([§16](#16-limiti-rischi-e-cose-da-tenere-docchio)) |
| **Database vicino ai 500 MB** | vedi [§16](#16-limiti-rischi-e-cose-da-tenere-docchio): alleggerire gli indici di `cgc_prices` o passare al piano Pro |
| **Email di GitHub "scheduled workflows disabled"** | dopo 60 giorni senza attività: Actions → riattiva i workflow. Il workflow *Mantieni attive* serve a evitarlo |

---

## 16. Limiti, rischi e cose da tenere d'occhio

**Spazio su Supabase (piano gratuito, 500 MB).** Il database occupa circa 350 MB; durante un'importazione completa i dati
di appoggio lo portano a circa 430 MB. Se supera il limite, il progetto può passare in **sola lettura** e lo scanner non
riuscirebbe più a scrivere. Gli **indici di `cgc_prices` (circa 150 MB) pesano più della tabella (circa 104 MB)**: se serve spazio, è il primo
posto dove recuperarne. In alternativa il piano Pro.

**Minuti di GitHub Actions.** Lo scanner usa circa 43.000 minuti al mese: sono gratuiti e illimitati solo perché il
repository è **pubblico**. Se diventasse privato, il piano limiterebbe i minuti (qualche migliaio) e Pages dipenderebbe dal piano.

**Pianificazioni di GitHub.** Le esecuzioni programmate (`schedule`) **non sono affidabili**: il 2 dicembre 2026, con tre pianificazioni all'ora, la
pubblicazione girava solo ogni 5-15 ore. Per questo la pubblicazione viene avviata **direttamente dallo scanner** (che resta in vita da solo) ogni 20 minuti; la
pianificazione resta come rete di sicurezza e le soglie del semaforo statico sono 3 e 6 ore. In un repository pubblico
vengono **disattivate dopo 60 giorni senza attività**; il workflow *Mantieni attive* aggiunge ogni tanto un commit vuoto e
riattiva le pianificazioni. Non è garantito al cento per cento: GitHub non dice con precisione cosa conti come attività.

**Progetto Supabase gratuito.** Viene messo in pausa dopo circa una settimana di inattività. Qui c'è attività continua (scanner,
pubblicazione, backup): il rischio c'è solo se si spegne tutto per più di una settimana.

**Il sito sorgente.** Lo scanner dipende dalla struttura della pagina di CardGameCorner (un'applicazione AngularJS). Se la cambiano,
la lettura si rompe. Selettori usati: `#simplesearch` (ricerca), `#button-search`, `#btn-filters`,
`select[ng-model="OnlyBuyList"]`, `select[ng-options*="Filters.Expansions"]`, `[ng-repeat="product in expansion.Products"]`,
`button[ng-click="showMore()"]`. Il sito sorgente **non ha link diretti alle carte**: l'indirizzo non cambia con ricerca e filtri
e le carte non hanno una pagina propria.

**Righe con id ripetuto.** Il sito sorgente a volte elenca due volte la stessa variante: il database le conserva
(colonna `id_occurrences`), l'esportazione le mostra una volta.

**Anomalie note nei dati.** Poche righe con lingua o condizione non specificata (compaiono come "Non specificata").

---

## 17. Sicurezza

- Il repository è **pubblico**: il codice, i log dei workflow e gli artefatti (compreso il backup) sono visibili a chiunque.
  Nessuna chiave compare nel codice o nei log (GitHub maschera i Secrets). I dati sono quelli della buylist pubblica.
- La chiave segreta `sb_secret_…` sta **solo** nei Secrets di GitHub. Il programma la usa per leggere e scrivere sul database.
- Al sito va solo la chiave **pubblica** `sb_publishable_…`, con cui si può eseguire **una sola funzione**, `cgc_stato_pubblico`,
  che restituisce stato, ultimo segnale, errori e numero di carte. `esporta_json.py` rifiuta di scrivere nel sito qualsiasi
  chiave che non cominci con `sb_publishable_`.
- La tabella `cgc_stato_cache` ha la sicurezza a livello di riga attiva e nessun permesso per gli utenti pubblici.
- L'indirizzo del progetto Supabase compare nella documentazione e nel sito: non è un segreto.

---

## 18. Prove automatiche

Circa 130 prove, tutte eseguite nei workflow (`python -m unittest discover -s tests -q`):

| File | Cosa verifica |
|---|---|
| `tests/test_sito.py` | la pagina in un browser vero (Playwright): filtri, tendina espansioni, filtri avanzati, azzeramento, link, ordinamenti, colonne, griglia ed elenco, lista da vendere, semaforo con risposte simulate, ingrandimento immagini |
| `tests/js/test_filtri.js` | logica di filtri e ordinamenti (Node, senza browser) |
| `tests/test_esporta_json.py` | esportatore: gruppi, doppioni, rarità, Hot card, espansioni, chiavi pubbliche |
| `tests/test_continuo.py` | scanner: ritenti, ricontrollo delle ricerche vuote, ricerca di controllo, rinnovo sessione, avviso per molte rimozioni |
| `tests/test_supabase.py` | importazione: tentativi, attesa della conferma finale, errori senza chiavi nei messaggi |
| `tests/test_backup_db.py` | backup: tutte le righe su più pagine, rifiuto del backup vuoto |
| `tests/test_scraper*.py`, `test_resume_and_missing.py`, `test_duplicate_variants.py`, `test_esporta_ricerca.py`, … | lettura del sito, ripresa da checkpoint, righe ripetute, esportazione Excel |

I test usano finti Supabase e finte pagine: **non toccano né il database né il sito vero**.

---

## 19. Ricostruire tutto da zero

1. **GitHub**: crea il repository (pubblico), carica i file, attiva Pages con Source = *GitHub Actions*.
2. **Supabase**: crea un progetto; applica lo schema. **Attenzione:** nel repository ci sono solo `supabase_schema.sql` e
   `supabase_incremental.sql` (importazione completa). Le tabelle e funzioni dello **scanner continuo** (`cgc_scanner`,
   `cgc_scan_queries`, `cgc_live_*`), le viste `cgc_buylist`, `cgc_salute`, `cgc_stato_ricerche` e il resto sono state create a mano nel
   SQL Editor e **non sono tutte in un file**. Prima di perdere il progetto attuale **esporta lo schema completo** (vedi sotto).
3. Imposta i **tempi massimi** del ruolo `service_role` ([§11](#11-il-database-supabase)).
4. Crea la tabella di cache e la funzione pubblica dall'[Appendice](#23-appendice-definizioni-sql-non-presenti-altrove).
5. Imposta Secrets e Variables su GitHub ([§6](#6-impostazioni-su-github)).
6. Lancia *Buylist CardGameCorner in Supabase* (scansione completa), poi *Pubblica il sito e i dati*.
7. Controlla che `data/meta.json` abbia circa 224.000 righe, poi imposta `SCANNER_ATTIVO=true` e avvia lo scanner.

**Per esportare lo schema dal browser (SQL Editor):**
```sql
-- definizione di tutte le funzioni cgc_*
select pg_get_functiondef(p.oid) from pg_proc p
join pg_namespace n on n.oid = p.pronamespace
where n.nspname = 'public' and p.proname like 'cgc\_%' escape '\' order by p.proname;

-- definizione delle viste
select pg_get_viewdef('public.cgc_buylist'::regclass, true);
select pg_get_viewdef('public.cgc_stato_ricerche'::regclass, true);
select pg_get_viewdef('public.cgc_salute'::regclass, true);
```
Per le tabelle, usa l'esportazione dello schema del pannello di Supabase o il comando `pg_dump --schema-only`. Conserva i risultati
in un file del repository (per esempio `supabase_schema_completo.sql`): è il pezzo che oggi manca.

---

## 20. Storia del progetto, decisioni e lezioni imparate

**Origine.** Il progetto è nato per leggere la buylist e usarla in un foglio Google; poi è passato a Supabase (database) e a un sito
statico. Il vecchio sistema Google Sheets è stato **rimosso** (codice, workflow, test e documentazione).

**25 novembre 2026 – incidente delle ricerche "vuote".** Durante un run lungo lo scanner ha ricevuto dal sito sorgente risposte vuote per
centinaia di espansioni; le ha considerate valide e la pulizia ha cancellato le carte di quelle espansioni, riducendo il catalogo
da circa 34.400 a circa 9.100 carte. *Lezione:* una risposta vuota non è una prova. Da qui le protezioni di [§9](#9-lo-scanner-continuo): ricontrollo con sessione
nuova, ricerca di controllo, rinnovo della sessione, avviso per molte rimozioni.

**26–28 novembre – importazione che non si completava.** La conferma finale falliva con `57014 statement timeout`: il ruolo
`service_role` ereditava il limite di **8 secondi** dell'API. Il vecchio programma nascondeva il codice d'errore e rinunciava dopo pochi tentativi.
*Soluzione:* limite portato a 15 minuti, attesa più lunga, messaggio d'errore chiaro, 3 tentativi automatici dell'intero workflow. *Lezione:* scrivere
sempre il codice d'errore del server nei log. Il catalogo è stato ricostruito dallo scanner continuo.

**Pubblicazione che falliva a intermittenza.** Il passaggio finale dava "Found 0 artifact(s)": GitHub non vedeva subito l'artefatto appena caricato. *Soluzione:* il workflow è stato diviso in due job (la costruzione termina, e l'artefatto viene chiuso, prima della pubblicazione) con un secondo tentativo dopo una pausa.

**Pubblicazioni saltate da GitHub.** Con una sola esecuzione l'ora, poi con tre, il sito restava fermo per ore (2 dicembre: una pubblicazione ogni 5-15 ore).
*Soluzione:* è lo scanner, che gira di continuo, a far partire la pubblicazione ogni 20 minuti con `gh workflow run`; la pianificazione è solo una rete di sicurezza.
*Lezione:* non affidare compiti ricorrenti alle pianificazioni di GitHub.

**Semaforo in tempo reale.** La vista `cgc_salute` impiegava 33,6 secondi (ordina 225.000 righe su disco): impossibile con il limite di 3 secondi dei visitatori.
*Soluzione:* funzione `cgc_stato_pubblico` leggera con cache di 20 secondi.

**Pulizia dello spazio.** Il pannello indicava 448 MB (valore in ritardo); i dati di appoggio inutili pesavano 83 MB. Dopo il `truncate` il totale reale era 351 MB.

**Carte doppie.** Il sito sorgente elenca a volte due volte la stessa variante: 10 righe in tutto. Ora si vedono una volta sola.

**Decisioni del proprietario.**
- Niente statistiche né storico dei prezzi.
- Il database può essere riscritto: se il sito sorgente toglie molte carte, il database deve seguirlo; nel dubbio si ricontrolla e si tiene la seconda lettura, con
  un'email di avviso.
- Backup ogni notte, massimo 3 giorni.
- Filtri avanzati in una riga a scomparsa; espansione come tendina a scelta multipla con le espansioni vuote visibili.
- Stile "C" (minimale, bianchi e grigi con un accento blu scuro, tabella compatta); griglia come visualizzazione predefinita con selettore sempre visibile.
- Preferenza di lavoro: tutto da browser (GitHub, Supabase), file completi e sostitutivi, niente terminale locale.

---

## 21. Idee scartate e cose non fatte

- **Aprire la carta su CardGameCorner dal carrello / inserirla nel loro carrello.** Verificato impossibile con un semplice link: l'indirizzo della buylist
  **non cambia** con la ricerca o i filtri e le carte non hanno una pagina propria; inoltre il loro carrello richiede l'accesso. Sono state valutate due strade, **non adottate**:
  aprire la buylist copiando il nome negli appunti, e uno script per Tampermonkey (solo da PC) che compila i campi del loro sito. Il carrello del nostro sito
  resta quindi la **lista da vendere** locale.
- **Storico e variazioni dei prezzi**: esplicitamente non voluti.
- **Scansione completa pianificata il lunedì e giovedì**: tolta; lo scanner continuo la rende inutile.
- **Google Sheets**: rimosso.
- **Non ancora fatti** (facoltativi): script di ripristino dal backup; alleggerimento degli indici di `cgc_prices`; rarità nell'esportazione Excel/CSV;
  pulizia automatica dei job di importazione rimasti a metà; schema SQL completo versionato nel repository.

---

## 22. Glossario

| Termine | Significato |
|---|---|
| **Buylist** | elenco dei prezzi a cui il negozio *compra* le carte |
| **Cash** | quanto paga in contanti (campo `buylist`) |
| **Buono** | quanto paga in credito/buono del negozio (campo `credit`) |
| **Variante** | una combinazione di lingua, condizione, foil e 1ª edizione della stessa carta; ognuna ha i suoi prezzi |
| **Stato offerta** | *Prezzo disponibile*, *Valutazione su richiesta*, *Senza prezzo*, *Esclusa dalla buylist* |
| **Hot card / HotBuyList** | carta segnata dal negozio come particolarmente richiesta |
| **Scanner** | il programma che legge continuamente il sito sorgente |
| **Archivio attivo** | l'insieme di carte e prezzi che il sito sta mostrando (`cgc_active`) |
| **Checkpoint** | file di controllo prodotto da una scansione completa, importabile in Supabase |
| **Artefatto** | file conservato da GitHub al termine di un workflow (per esempio il backup) |
| **Segnale / battito (heartbeat)** | marca di tempo che lo scanner scrive a ogni passo per dire che è vivo |
| **Ricerca di controllo (canary)** | piccola ricerca che di solito ha carte, per capire se il sito risponde davvero |
| **`57014`** | codice di Postgres: operazione interrotta per tempo massimo superato |

---

## 23. Appendice: definizioni SQL non presenti altrove

### 23.1 Tabella di cache e funzione pubblica di stato (semaforo)

Da eseguire una volta nel SQL Editor di Supabase.

```sql
create table if not exists public.cgc_stato_cache (
  id int primary key default 1,
  aggiornato timestamptz not null default now(),
  dati jsonb not null);
alter table public.cgc_stato_cache enable row level security;
revoke all on public.cgc_stato_cache from anon, authenticated;

create or replace function public.cgc_stato_pubblico()
returns jsonb language plpgsql security definer set search_path = public as $$
declare c record; d jsonb; beat timestamptz; vecchia timestamptz; carte bigint; err bigint; st text;
begin
  select * into c from cgc_stato_cache where id = 1;
  if found and c.aggiornato > now() - interval '20 seconds' then
    return c.dati || jsonb_build_object('adesso', now());
  end if;
  select s.last_beat_at into beat from cgc_scanner s where s.singleton;
  select count(*), min(k.checked_at) into carte, vecchia
    from cgc_cards k where k.import_id = (select a.import_id from cgc_active a where a.singleton);
  select count(*) into err from cgc_scan_queries q where q.active and q.failures > 0;
  st := case
    when beat is null then 'NESSUN SEGNALE'
    when now() - beat > interval '20 minutes' then 'ATTENZIONE: SCANNER FERMO'
    when vecchia is null or now() - vecchia > interval '48 hours' then 'ATTENZIONE: DATI VECCHI'
    else 'OK' end;
  d := jsonb_build_object('stato', st, 'ultimo_segnale', beat, 'ricerche_con_errori', err, 'carte_presenti', carte);
  insert into cgc_stato_cache (id, aggiornato, dati) values (1, now(), d)
    on conflict (id) do update set aggiornato = now(), dati = excluded.dati;
  return d || jsonb_build_object('adesso', now());
end $$;

revoke all on function public.cgc_stato_pubblico() from public;
grant execute on function public.cgc_stato_pubblico() to anon, authenticated;
```

Prova (deve rispondere in meno di uno-due secondi anche con la cache vuota e con il limite dei visitatori):
```sql
delete from public.cgc_stato_cache;
begin;
set local role anon;
select public.cgc_stato_pubblico();
commit;
```

### 23.2 Vista `cgc_salute` (copiata dal database il 28 novembre 2026)

Utile da leggere e per ricrearla; con `select pg_get_viewdef('public.cgc_salute'::regclass, true);` si ottiene la versione corrente.
Tempo di esecuzione misurato: circa **33,6 secondi** (conteggi su 225.000 righe): non usarla da pagine pubbliche.

```sql
 WITH act AS (
         SELECT a.import_id
           FROM ( SELECT 1 AS "?column?") o
             LEFT JOIN cgc_active a ON a.singleton
        ), sc AS (
         SELECT s.singleton, s.run_id, s.started_at, s.last_beat_at, s.current_query, s.current_page,
            s.last_card, s.cards_saved_run, s.blocks_saved_run, s.changed_prices_run,
            s.last_clean_at, s.last_clean_removed, s.clean_suspended
           FROM ( SELECT 1 AS "?column?") o
             LEFT JOIN cgc_scanner s ON s.singleton
        ), cd AS (
         SELECT count(*) AS carte,
            min(c.checked_at) AS piu_vecchia,
            max(c.checked_at) AS piu_recente,
            count(*) FILTER (WHERE c.checked_at IS NULL) AS mai_controllate,
            count(*) FILTER (WHERE v.presente IS NULL) AS senza_varianti
           FROM cgc_cards c
             JOIN act ON c.import_id = act.import_id
             LEFT JOIN LATERAL ( SELECT 1 AS presente
                   FROM cgc_prices p
                  WHERE p.import_id = c.import_id AND p.card_key = c.card_key
                 LIMIT 1) v ON true
        ), pr AS (
         SELECT count(*) AS voci,
            count(*) FILTER (WHERE p.excluded) AS escluse,
            count(*) FILTER (WHERE NOT p.excluded AND p.evaluation) AS su_richiesta,
            count(*) FILTER (WHERE NOT p.excluded AND NOT p.evaluation AND (p.buylist > 0::numeric OR p.credit > 0::numeric)) AS con_prezzo,
            count(*) FILTER (WHERE NOT p.excluded AND NOT p.evaluation AND p.buylist = 0::numeric AND p.credit = 0::numeric) AS senza_prezzo,
            count(DISTINCT p.card_key) FILTER (WHERE NOT p.excluded AND NOT p.evaluation AND (p.buylist > 0::numeric OR p.credit > 0::numeric)) AS carte_con_prezzo,
            count(*) FILTER (WHERE p.id_occurrences > 1) AS id_ripetuti,
            count(*) FILTER (WHERE btrim(p.language) = ''::text) AS lingua_vuota,
            count(*) FILTER (WHERE btrim(p.condition) = ''::text) AS condizione_vuota
           FROM cgc_prices p
             JOIN act ON p.import_id = act.import_id
        ), qr AS (
         SELECT count(*) FILTER (WHERE cgc_scan_queries.active) AS ricerche,
            count(*) FILTER (WHERE cgc_scan_queries.active AND cgc_scan_queries.last_completed_at IS NULL) AS mai_completate,
            count(*) FILTER (WHERE cgc_scan_queries.active AND cgc_scan_queries.failures > 0) AS con_errori,
            min(cgc_scan_queries.last_completed_at) FILTER (WHERE cgc_scan_queries.active) AS scansione_piu_vecchia
           FROM cgc_scan_queries
        ), er AS (
         SELECT q.name, q.last_error, q.last_error_at
           FROM cgc_scan_queries q
          WHERE q.last_error IS NOT NULL
          ORDER BY q.last_error_at DESC
         LIMIT 1
        )
 SELECT
        CASE
            WHEN sc.last_beat_at IS NULL THEN 'NESSUN SEGNALE'::text
            WHEN (now() - sc.last_beat_at) > '00:20:00'::interval THEN 'ATTENZIONE: SCANNER FERMO'::text
            WHEN cd.piu_vecchia IS NULL OR (now() - cd.piu_vecchia) > '48:00:00'::interval THEN 'ATTENZIONE: DATI VECCHI'::text
            ELSE 'OK'::text
        END AS stato,
    sc.last_beat_at AS ultimo_segnale,
    round(EXTRACT(epoch FROM now() - sc.last_beat_at) / 60::numeric, 1) AS minuti_dall_ultimo_segnale,
    sc.run_id AS run_github_corrente,
    sc.started_at AS run_avviato_il,
    sc.current_query AS ricerca_in_corso,
    sc.current_page AS pagina_in_corso,
    sc.last_card AS ultima_carta_salvata,
    sc.cards_saved_run AS carte_salvate_in_questo_run,
    sc.blocks_saved_run AS blocchi_salvati_in_questo_run,
    sc.changed_prices_run AS carte_con_prezzi_cambiati_in_questo_run,
    cd.piu_recente AS carta_controllata_piu_di_recente,
    cd.piu_vecchia AS carta_controllata_meno_di_recente,
    round(EXTRACT(epoch FROM now() - cd.piu_vecchia) / 3600::numeric, 1) AS eta_dato_piu_vecchio_ore,
    cd.mai_controllate AS carte_mai_controllate,
    qr.ricerche AS ricerche_attive,
    qr.mai_completate AS ricerche_mai_completate,
    qr.con_errori AS ricerche_con_errori,
    qr.scansione_piu_vecchia AS scansione_completa_piu_vecchia,
    er.name AS ultimo_errore_ricerca,
    er.last_error AS ultimo_errore,
    er.last_error_at AS ultimo_errore_il,
    sc.last_clean_at AS ultima_pulizia_il,
    sc.last_clean_removed AS carte_rimosse_ultima_pulizia,
    sc.clean_suspended AS pulizia_sospesa_carte_da_rimuovere,
    cd.carte AS carte_presenti,
    pr.voci AS voci_prezzo_presenti,
    pr.con_prezzo AS righe_con_prezzo,
    pr.su_richiesta AS righe_valutazione_su_richiesta,
    pr.senza_prezzo AS righe_senza_prezzo,
    pr.escluse AS righe_escluse_dalla_buylist,
    pr.carte_con_prezzo AS carte_con_almeno_un_prezzo,
    cd.senza_varianti AS carte_senza_varianti,
    pr.id_ripetuti AS righe_con_id_ripetuto,
    pr.lingua_vuota AS righe_lingua_non_specificata,
    pr.condizione_vuota AS righe_condizione_non_specificata,
    now() AS controllo_eseguito_il
   FROM sc
     CROSS JOIN cd
     CROSS JOIN pr
     CROSS JOIN qr
     LEFT JOIN er ON true;
```

### 23.3 Campi del dato grezzo di ogni carta (`cgc_cards.source->'product'`)

Elenco rilevato dal database: `BuyListLock`, `Category`, `CategorySeo`, `CategorySortOrder`, `Color`, `ColorLong`, `Condition`, `Conditions`,
`Evaluation`, `firstEdition`, `Flag`, `Game`, `HotBuyList`, `Icon`, `Id`, `IdCategory`, `idMetaproduct`, `Image`, `isFirstEdPresent`, `isFoil`,
`isReversePresent`, `Items`, `Language`, `Languages`, `MaxAcquisto`, `MaxPrice`, `MinAcquisto`, `MinPrice`, `Model`, `ModelEn`, `ModelSeo`,
`ModelSeoEn`, `Modern`, `NoBuyList`, `Qty`, `Quantity`, `Rarity`, `Reverse`, `SerialNumber`, `SerialNumber_keyword`.
Esempio: `Id` = `BS0004`, `IdCategory` = 2364 (espansione *Base*), `Rarity` = `Rare Holo.`, `HotBuyList` = `true`/`false` (224 carte Hot su circa 34.400).

Campi di ogni variante (`cgc_prices.source`): `BuyList`, `BuyListLock`, `Condition`, `Credit`, `Evaluation`, `FirstEdition`, `Foil`, `IdProduct`,
`Language`, `NoBuyList`, `Price`, `Quantity`.

### 23.4 Verifiche di controllo (solo lettura)

```sql
-- job di importazione: devono restare solo quelli COMPLETE
select id, state, started_at, completed_at from public.cgc_sync_jobs order by started_at desc;

-- carte dell'archivio attivo (deve coincidere con il semaforo / cgc_salute)
select count(*) from public.cgc_cards
where import_id = (select import_id from public.cgc_active where singleton);

-- distribuzione del campo Hot
select source->'product'->>'HotBuyList' as valore, count(*) from public.cgc_cards group by 1 order by 2 desc;
```
