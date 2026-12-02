# BUS 230 - verifica automatica dei prospetti ATM

## Risultato verificato con i documenti disponibili (2 dicembre 2026)

- Fermate catalogate dal JSON storico: **31** (identificativi GTFS distinti).
- PDF aggiornati acquisiti e controllati localmente: **1** (fermata 18558, Via Manzoni Ospedale, verso Milano, valido dal 30/11/2026).
- Orari verificati per la fermata 18558: **50 lun-ven, 28 sabato, 10 festivi**.
- Fermate non ancora verificate: **30**. Non si presume che i rispettivi indirizzi PDF siano tutti pubblicati.
- Il vecchio `bus230.json` non e' stato alterato. **Non sostituirlo con `atm_verified_partial.json`**: i formati sono diversi e manca la ricostruzione delle corse complete.

## File del pacchetto

- `scripts/collect_atm.py`: ricerca PDF ATM per i codici di fermata, con download parallelo limitato, data minima, validazione codice/linea/direzione e lettura delle tre colonne.
- `data/stop_catalog.json`: 31 codici e nomi fermata dal vecchio file GTFS (solo catalogo di partenza).
- `.github/workflows/check-atm-stops.yml`: nuova verifica su GitHub Actions due volte al giorno e a richiesta; pubblica **solo artifact scaricabili**, senza commit automatici o sovrascritture del JSON Scriptable.
- `docs/atm_verified_partial.json`, `docs/atm_coverage_report.json`: **esempio verificato in locale** con l'unico PDF disponibile.
- `data/230_18558.pdf`: prospetto ufficiale ATM fornito dall'utente, usato nel test.

## Installazione su GitHub

1. Aprire repository `maurominnone/230`.
2. Caricare i tre file nei **rispettivi percorsi**: `scripts/collect_atm.py`, `data/stop_catalog.json`, `.github/workflows/check-atm-stops.yml`.
3. Andare in **Actions -> Verifica prospetti ATM 230 -> Run workflow -> main**.
4. Aprire l'esecuzione completata. Sotto **Artifacts**, scaricare `atm-230-verifica`.
5. Leggere `atm_coverage_report.json`: se `verified_codes` e' minore di 31, la copertura resta incompleta. Le ragioni per ciascun codice sono elencate in `unverified`.

La prima esecuzione remota puo' confermare altri PDF: **non e' stato possibile provarla dalla sessione locale**, che non dispone di accesso internet dai processi Python. Il workflow non garantisce che l'indirizzo `https://orari.atm.it/230_<codice>.pdf` esista per ogni codice. E' una convenzione candidata da verificare: gli errori sono registrati, non occultati.

## Verifica offline

```sh
python -m pip install pdfplumber
# richiede anche il comando pdftotext (pacchetto poppler-utils)
python scripts/collect_atm.py --catalog data/stop_catalog.json --pdf-dir data --no-network --out docs/atm_verified_partial.json --report docs/atm_coverage_report.json
```

## Limiti da mantenere espliciti

- I PDF riportano **passaggi per fermata**: non identificano con sicurezza quali passaggi facciano parte della stessa corsa, come invece `trips/calls` nel GTFS. Non creare trip_id fittizi.
- Le partenze con `*` e `^` dipendono dalle scuole o da deviazioni. Le note originali sono conservate, non rimosse automaticamente.
- 7 dicembre 2026: il Comune di Basiglio segnala orario del sabato e possibile soppressione corse scolastiche; 8 dicembre: orario festivo. Queste comunicazioni sono **avvisi**, non regole automatiche integrate nel JSON finche' le eccezioni non saranno confermate nelle fonti.
- Passaggi dopo mezzanotte, es. 00:13 nella colonna del sabato, richiedono un criterio di attribuzione al giorno di servizio prima di diventare un calendario automatico.
- Un PDF senza data di fine dichiarata non equivale a prova di validita' perpetua; prima dell'utilizzo occorre controllare le nuove comunicazioni e l'entrata in vigore delle versioni successive.
- Nessuna modifica dell'app Scriptable o del file operativo `docs/bus230.json` e' inclusa in questo pacchetto.
