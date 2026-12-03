<p align="center">
  <a href="README.ja.md">日本語</a> | <a href="README.zh.md">中文</a> | <a href="README.es.md">Español</a> | <a href="README.fr.md">Français</a> | <a href="README.hi.md">हिन्दी</a> | <a href="README.md">English</a> | <a href="README.pt-BR.md">Português (BR)</a>
</p>

<p align="center">
  <img src="https://raw.githubusercontent.com/mcp-tool-shop-org/brand/main/logos/escape-the-valley/readme.png" width="400" alt="Ledger Trail: Escape the Valley">
</p>

<p align="center">
  <a href="https://github.com/mcp-tool-shop-org/escape-the-valley/actions"><img src="https://github.com/mcp-tool-shop-org/escape-the-valley/workflows/CI/badge.svg" alt="CI"></a>
  <a href="https://pypi.org/project/escape-the-valley/"><img src="https://img.shields.io/pypi/v/escape-the-valley" alt="PyPI"></a>
  <img src="https://img.shields.io/badge/license-MIT-blue" alt="MIT License">
  <a href="https://mcp-tool-shop-org.github.io/escape-the-valley/"><img src="https://img.shields.io/badge/Landing_Page-live-blue" alt="Landing Page"></a>
</p>

<p align="center">
  <em>A survival game where the trail is the teacher and the ledger keeps you honest.</em>
</p>

---

## Cos'è questo?

Escape the Valley è un gioco di sopravvivenza in stile Oregon Trail che funziona nel tuo terminale. Guida un gruppo di coloni attraverso una natura selvaggia generata proceduralmente. Gestisci cibo, acqua, le condizioni del carro e il morale, affrontando eventi, pericoli e scelte difficili.

Un Game Master AI opzionale (basato su Ollama) narra il tuo viaggio con tre voci distinte. Un registro opzionale XRPL Testnet tiene traccia delle variazioni delle tue scorte come ricevute on-chain, una prova che sei sopravvissuto o che ci hai provato.

## Novità

**1.3.5** — Se si salva durante un evento trail o durante la configurazione di un XRPL, il processo riprende in modo fluido dal punto in cui è stato interrotto. La modalità TUI a schermo intero corregge il rendering degli elementi sovrapposti, i bordi per la visualizzazione su terminali di dimensioni ridotte, le mappe dei percorsi e il layout della barra inferiore, mentre `trail status` migliora la gestione del testo su schermi stretti e la leggibilità su terminali con sfondo chiaro. Le pagine del manuale ora condividono un tema unificato, chiaro e scuro, e `npx @mcptoolshop/escape-the-valley` avvia il file binario v1.3.5.

**1.3.4** — Le cancellazioni XRPL Testnet non trasformano più un vecchio salvataggio onesto in un `FAIL`: `trail ledger proof` segnala `INCONCLUSIVE` e indica l'account mancante quando il Testnet è stato reimpostato (mentre i salvataggi i cui calcoli o note non corrispondono segnalano comunque `FAIL`), e `trail ledger reconcile` / `trail ledger wallet` spiegano la reimpostazione invece di riprovare alla cieca. I prompt del campo CLI classici ora accettano nomi di azioni e prefissi non ambigui insieme ai numeri (#22), `trail status` visualizza l'equipaggiamento esteso (#23, #106), l'importazione di `escape_the_valley.cli` non riconfigura più `stdio` al momento dell'importazione (#27, #105) e i binari Linux vengono compilati in `ubuntu:22.04` con un limite `GLIBC <= 2.35` verificato.

**1.3.3** — Il ricaricamento di un salvataggio in un punto di biforcazione ti riporta al campo, dove ti sei interrotto, quindi una partita ricaricata è la stessa di una che non hai mai chiuso (#41). Ogni morte viene ora segnalata con la sua causa, comprese le morti durante il riposo, la caccia, la riparazione, il razionamento forzato o a causa di una ferita causata da un evento; queste informazioni vengono registrate nel Trail Ledger, nelle statistiche e nella memoria del Game Master (#42).

**1.3.2** — Il cooldown per `event_id` (`N=4`) impedisce che lo stesso evento si ripeta in turni consecutivi o quasi consecutivi (#21; 1.3.1 → 1.3.2 sposta le estrazioni degli eventi dopo che si sarebbe verificata una ripetizione, quindi una partita salvata in 1.3.1 continua in modo diverso dopo l'aggiornamento a 1.3.2 perché le estrazioni degli eventi cambiano. All'interno di una versione, lo stesso seme e le stesse scelte danno luogo alla stessa partita). Il pannello dei risultati CLI con GM disattivato visualizza il riepilogo di fallback una sola volta (#20), i suggerimenti sulle scelte eliminano la doppia punteggiatura finale e `1 mile remaining.` utilizza la grammatica singolare. I file `.trail/secrets.json` corrotti vengono messi in quarantena prima della riscrittura (#31.7). L'output `THIRD_PARTY_NOTICES*.txt` e `trail licenses` viene normalizzato a LF su tutte le piattaforme e il CI verifica l'integrità della licenza fornita rispetto all'archivio python-build-standalone scaricato (#31.1, #31.2, #31.3, #31.5).

**1.3.1** — Le partite CLI (`trail new` / `trail continue`) ora emettono schede di memoria e la causa di morte canonica come la TUI (`trail stats`, i giorni di morte del Trail Ledger e i brevi riepiloghi della memoria del GM funzionano in entrambe le modalità). TUI Abandon Cargo segnala il carico effettivo abbandonato. I prompt del percorso di biforcazione non consumano più un turno di manutenzione del carro o di cooldown della valvola di sicurezza. Le partite ripetute sullo stesso seme ottengono `run_id` distinti per le note XRPL. I binari GitHub Release / `npx` ora includono `xrpl-py`. L'output piped di Windows (`cp1252`) non causa più arresti anomali con i caratteri di disegno della scatola Rich (#19).

**1.3.0** — Quattro finali che puoi effettivamente raggiungere, incluso quello "indurito". Il carro è una minaccia, non l'intero gioco. L'inizio dell'inverno rallenta un anno contrassegnato. I guadi del deserto rimangono fuori dalla sabbia. La caccia indica chi è rimasto ferito. `npx @mcptoolshop/escape-the-valley` avvia il binario v1.3.0 (era rimasto bloccato sull'artefatto morto v1.1.1 GitHub).

**1.2.1** — PyPI wheel viene effettivamente caricato (Metadata-Version 2.3). Stesso prodotto di 1.2.0.

**1.2.0** — I binari GitHub Release vengono avviati (libreria di eventi + foglio di stile inclusi; gli assert di fumo verificano `--help` e ≥200 eventi). `trail ledger proof` controlla il salvataggio caricato. La TUI mostra seme/dottrina/imprevisti/morale; `c` regola il ritmo; il menu del registro `R` dimostra questo salvataggio. L'HUD è leggibile a 80×24 e 120×30.

**1.1.1** — `pip install "escape-the-valley[voice]"` viene effettivamente installato (quello extra aveva fissato un pacchetto non pubblicato). Il binario PyInstaller non include più l'extra vocale.

**1.1.0** — narrazione in streaming, finali graduati, eventi che possono ferire, prova di riconciliazione on-ledger, artefatti di partita.

I binari allegati alle v1.1.0 e v1.1.1 GitHub Release non vengono avviati (un import relativo nel punto di ingresso congelato). Utilizza `pip install escape-the-valley` o il binario v1.2.0+ GitHub / il launcher `npx`.

## Avvio rapido

```bash
pip install escape-the-valley

# Zero-prerequisite npm launcher (GitHub v1.3.5 binary; v1.1.0 and v1.1.1
# artifacts do not start):
#   npx @mcptoolshop/escape-the-valley tui --seed 42

# Launch the full-screen TUI (recommended)
trail tui --seed 42

# Resume a saved game
trail tui --continue

# Spoken voice (opt-in; needs pip install "escape-the-valley[voice]").
# AI narration is already on by default when Ollama is running;
# pass --gm-off to disable the GM. --voice does not turn the GM on.
trail tui --seed 42 --voice

# With voice pacing control
trail tui --seed 42 --voice --voice-pace slow

# Without AI narration (deterministic mode; same seed and choices give the same run in this version)
trail tui --seed 42 --gm-off

# Use a specific Ollama model
trail tui --seed 42 --model mistral
```

## Come giocare

A ogni turno scegli un'azione dal campo:

| Azione | Cosa fa |
|--------|-------------|
| **Travel** | Muoviti verso l'uscita della valle. Costa cibo e acqua. Rischio di guasto ed eventi. |
| **Rest** | Cura il gruppo, ripristina il morale. Costa risorse ma non fa progressi. |
| **Hunt** | Spendi munizioni per avere una possibilità di ottenere cibo. Meglio nelle foreste e nelle pianure. |
| **Repair** | Spendi un pezzo di ricambio per riparare il carro. Fondamentale per la sopravvivenza. |

Gli **eventi** interrompono il viaggio con delle scelte (A/B/C). Le scelte prudenti sono più sicure ma costano tempo. Le scelte audaci sono più veloci ma rischiose. Non c'è una risposta sempre corretta.

**Il carro è tutto.** Se si rompe senza pezzi di ricambio, la partita è finita. Mantienilo a più della metà della sua capacità e fai delle pause per la manutenzione (riposa e poi ripara) per una temporanea resistenza ai guasti.

Il **ritmo** controlla la velocità rispetto alla sicurezza. Normale è l'impostazione predefinita. Un ritmo sostenuto copre più terreno ma consuma più risorse e rompe i carri più velocemente.

Le **valvole di sicurezza** (razionamento forzato, riparazione disperata, abbandono del carico) esistono per le emergenze. Hanno effetti collaterali e tempi di ricarica: sono l'ultima risorsa, non delle strategie.

Per suggerimenti più approfonditi, consulta la [Guida alla sopravvivenza](https://mcp-tool-shop-org.github.io/escape-the-valley/handbook/survival-guide/).

## Profili GM

Il narratore AI definisce il tono, non la meccanica. Tutti e tre i profili giocano allo stesso gioco.

- **Chronicler** — Realistico, pratico, essenziale. Minimo folklore. Riporta ciò che è successo.
- **Fireside** — Narratore serio attorno al fuoco. Sottili momenti inquietanti. L'impostazione predefinita.
- **Lantern-Bearer** — Inquietante e liminale, ma comunque ancorato alle conseguenze. Quello strano.

Impostato con `--gm-profile`: `trail tui --gm-profile lantern`

## Rifornimenti

Il gioco tiene traccia di 12 tipi di risorse suddivisi in due categorie:

**Consumabili:** cibo, acqua, legna da ardere, medicinali, sale, munizioni, olio per lanterne, stoffa

**Equipaggiamento:** pezzi di ricambio, corda, strumenti, stivali

I 5 rifornimenti principali (cibo, acqua, medicinali, munizioni, pezzi di ricambio) sono i più importanti. I rifornimenti aggiuntivi come legna da ardere, sale, olio per lanterne e stoffa aggiungono profondità: la legna da ardere alimenta i campi notturni, il sale previene il deterioramento del cibo, l'olio per lanterne consente viaggi notturni più sicuri e la stoffa ripara l'equipaggiamento e la copertura del carro.

## Ledger Backpack (Opzionale)

Il Ledger Backpack tiene traccia dei tuoi 5 rifornimenti principali (cibo, acqua, medicinali, munizioni, pezzi di ricambio) come token sul XRPL Testnet. Ogni punto di controllo della città registra una ricevuta di rifornimento sulla blockchain. Alla fine della tua partita, il tuo trail registro include gli ID delle transazioni che chiunque può consultare sul Testnet, fino a quando non verrà cancellato: il Testnet viene ripristinato di tanto in tanto, il che elimina tutti gli account. Dopo un ripristino, `trail ledger proof` su un salvataggio precedente segnala INCONCLUSIVE e indica l'account mancante; il ripristino da solo non lo fa mai segnalare FAIL ([manuale](https://mcp-tool-shop-org.github.io/escape-the-valley/handbook/xrpl-ledger/#when-the-testnet-is-reset)).

Completamente opzionale. Il gioco funziona allo stesso modo anche se è disattivato (l'impostazione predefinita). Attivalo dal menu L nella TUI o tramite CLI:

```bash
trail ledger enable
trail ledger status
trail ledger reconcile  # retry failed settlements
trail ledger proof      # PASS / FAIL / INCONCLUSIVE on this save
```

Nella TUI, **L** apre il menu del registro; con lo zaino attivo, **R** verifica questo salvataggio (stessi risultati). Non riposa.

Incluso nel binario `npx` / GitHub Release; per le installazioni `pip`, esegui `pip install "escape-the-valley[xrpl]"` (o `pip install -e ".[xrpl]"`) per la dipendenza `xrpl-py`.

## Comandi

| Comando | Descrizione |
|---------|-------------|
| `trail tui` | Avvia l'interfaccia utente Textual a schermo intero |
| `trail new` | Inizia una nuova partita (modalità CLI classica) |
| `trail play` | Continua una partita salvata (modalità CLI classica) |
| `trail status` | Mostra il gruppo, il carro e i rifornimenti |
| `trail journal` | Mostra le voci del diario recenti |
| `trail self-check` | Verifica lo stato dell'ambiente di gioco |
| `trail version` | Mostra la versione |
| `trail licenses` | Mostra la licenza e le note sulle dipendenze di terze parti (o `trail --licenses`) |
| `trail ledger status` | Mostra lo stato dello zaino |
| `trail ledger enable` | Abilita lo zaino XRPL |
| `trail ledger disable` | Disabilita lo zaino XRPL |
| `trail ledger settle` | Effettua manualmente il controllo di un punto di controllo |
| `trail ledger reconcile` | Riprova i controlli non riusciti |
| `trail ledger proof` | Verifica il salvataggio caricato (PASS/FAIL/INCONCLUSIVE) |
| `trail ledger wallet` | Mostra i dettagli del portafoglio |
| `trail stats` | Mostra le statistiche della partita e le schede di memoria (supporta `--json`, `--gm`) |
| `trail postcard` | Stampa la cartolina di fine partita (supporta `--save`) |
| `trail parcel send <addr> <supply> <amount>` | Invia rifornimenti a un altro viaggiatore |
| `trail parcel list` | Elenca i pacchi ricevuti |
| `trail parcel accept <id>` | Accetta un pacco in sospeso |
| `trail parcel sent` | Elenca i pacchi che hai inviato |
| `trail wallet share` | Stampa l'indirizzo del tuo portafoglio per lo scambio |

## Avvisi

Per impostazione predefinita, il gioco mostra avvisi dettagliati per aiutare i nuovi giocatori a individuare i pericoli in anticipo. I giocatori esperti possono passare alla modalità minima, che mostra solo gli avvisi di pericolo imminente (minacce critiche dell'ultimo momento):

```bash
trail tui --callouts minimal
trail new --callouts minimal
```

## Risoluzione dei problemi

**Se qualcosa sembra non andare, esegui prima `trail self-check`.** Segnala se Ollama è raggiungibile, se il tuo salvataggio viene caricato e quale modello è installato. Problemi comuni e come risolverli:

| Sintomo | Causa | Soluzione |
|---------|-------|-----|
| **Generic / no narration** | Ollama non è in esecuzione (il GM è opzionale e, in caso di errore, non causa problemi) | Avvia Ollama (`ollama serve`) o gioca in modo deterministico con `--gm-off`. Esegui `trail self-check` per confermare. |
| **Registro in sospeso / controllo non riuscito** | XRPL Testnet è una rete di test pubblica ed è a volte instabile | `trail ledger reconcile` riprova i controlli non riusciti; eseguilo di nuovo quando la rete si riprende. I rifornimenti sono comunque corretti a livello locale. |
| **"Non presente sulla XRPL Testnet"** | Il Testnet è stato ripristinato, il che elimina tutti gli account. | Non c'è nulla di sbagliato nel tuo salvataggio e i rifornimenti sono corretti a livello locale. La verifica legge INCONCLUSIVE e la riconciliazione non può elaborare i vecchi account. |
| **Save won't resume** | Avviato da una directory di lavoro diversa, o `.trail/run.json` è stato troncato durante la scrittura | Verifica di trovarti nella cartella in cui hai iniziato la partita (i salvataggi si trovano in `.trail/run.json`). In caso di danneggiamento, il motore mette in quarantena `.trail/run.json.corrupt-<timestamp>` prima di rifiutarlo; ripristina da quel backup o inizia una nuova partita da un seme. |

Il primo turno narrato carica il modello e può richiedere 10-30 secondi: è normale, non si tratta di un blocco. Dettagli completi: [Manuale per la risoluzione dei problemi](https://mcp-tool-shop-org.github.io/escape-the-valley/handbook/troubleshooting/).

## Requisiti

- **PyPI (`pip install escape-the-valley`):** Python 3.11+ (più extra opzionali `[xrpl]` o `[voice]`)
- **Launcher autonomo / npm (`npx @mcptoolshop/escape-the-valley`):** Node.js 18+ (scarica il binario GitHub Release precompilato con `xrpl-py` incluso; non è necessaria l'installazione di Python, mentre `--voice` richiede un'installazione di `pip`)
- **Ollama** (opzionale, narrazione AI locale)

## Sicurezza

Nessuna telemetria. Nessun account. La narrazione del GM è attiva per impostazione predefinita (HTTP verso Ollama locale); passa `--gm-off` per disabilitarla. XRPL è disattivato fino a `trail ledger enable` (solo Testnet). La voce è facoltativa (`--voice`). Consulta [SECURITY.md](SECURITY.md) per il modello di minaccia completo.

## Licenza

MIT: esegui `trail licenses` (o `trail --licenses`) per visualizzare la licenza del gioco e le note sulle dipendenze di terze parti (allegate anche a ciascuna GitHub Release, un file per piattaforma: `THIRD_PARTY_NOTICES-<os>-<arch>.txt`).

Creato da <a href="https://mcp-tool-shop.github.io/">MCP Tool Shop</a>
