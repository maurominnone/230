# BUS 230 — GitHub + Scriptable

App personale per consultare **orari programmati** della linea ATM 230, non orari in tempo reale.

## Installazione GitHub (una sola volta)

1. Crea un repository GitHub **pubblico** (es. `bus230`).
2. Carica **tutti** i file e le cartelle di questo ZIP nella radice del repository, inclusa `.github/workflows/update.yml` (la cartella `.github` è nascosta su alcuni sistemi).
3. Vai in **Settings → Actions → General → Workflow permissions** e seleziona **Read and write permissions**; salva.
4. Apri **Actions → Aggiorna orari BUS 230 → Run workflow**. Aspetta il completamento: deve comparire `docs/bus230.json`. Se il download fallisce, apri il log: non verranno inventati orari.
5. Vai in **Settings → Pages → Build and deployment**, seleziona **Deploy from a branch**, branch `main`, cartella `/docs`, poi salva.
6. Verifica nel browser `https://TUO-USERNAME.github.io/bus230/bus230.json` (sostituisci username e nome repository).
7. Apri `BUS230.js` e modifica **solo** `DATA_URL` con quell'indirizzo. Incolla il codice in un nuovo script Scriptable.
8. Avvia BUS230: usa il menu iniziale per cambiare direzione e fermata, poi apri gli orari. Puoi aggiungere un widget Scriptable che usa lo stesso script.

## Aggiornamenti

GitHub Actions tenta di aggiornare l'archivio due volte al giorno (UTC). L'app scarica il JSON all'avvio, con cache di 6 ore, e lo conserva offline. Il pulsante di aggiornamento è nel menu iniziale. GitHub non può rendere validi dati GTFS che non sono stati pubblicati.

## Limiti e qualità dei dati

- Fonte: GTFS Comune di Milano / AMAT: https://dati.comune.milano.it/gtfs.zip (attribuzione CC BY 4.0).
- La copertura pubblicata al 30/11/2026 è fino al 30/11/2026: se non viene pubblicato un nuovo feed, l'app mostra **orari non disponibili**, anziché orari inventati.
- Gli orari sono **programmati**: non sono GPS o previsioni real-time.
- Festività: vengono applicati `calendar.txt` e `calendar_dates.txt`, inclusi servizi eccezionali presenti nel feed. Avvisi operativi non presenti nel GTFS richiedono consultazione ATM.
- L'interfaccia usa i menu nativi di Scriptable per scegliere direzione e fermata; riapri lo script per modificarle. Le etichette delle direzioni sono quelle fornite dal GTFS.
- Se il repository è privato, GitHub Pages potrebbe non essere accessibile senza autenticazione: usa un repository pubblico per questa prova.

## Test locale convertitore

`python3 scripts/build.py --zip /percorso/gtfs.zip --out docs/bus230.json`

Il workflow non pubblica dati incompleti: in caso di errore mantiene l'ultimo JSON valido, che può però diventare scaduto.

## Monitoraggio aggiuntivo: Comune di Basiglio

Il workflow controlla anche la pagina ufficiale [orari bus del Comune di Basiglio](https://www.comune.basiglio.mi.it/area_letturaNotizia/637588/pagsistema.html) mediante `scripts/check_basiglio.py`. Pubblica il risultato in `docs/basiglio_updates.json`, letto automaticamente da Scriptable. Il controllo segnala le modifiche alla comunicazione e ai collegamenti degli orari, senza sostituire automaticamente i dati GTFS: **una variazione del sito non è necessariamente una variazione delle corse**. Se il sito non risponde, il controllo mostra un errore invece di dichiarare gli orari aggiornati. È un monitoraggio della pagina indicata, non di tutto il sito comunale. Se il Comune sposta le notizie su una nuova pagina, aggiornare `URL` nello script.

La prima esecuzione registra una base di confronto; gli avvisi di modifica compaiono solo dai controlli successivi. La pianificazione GitHub Actions non è garantita al minuto.
