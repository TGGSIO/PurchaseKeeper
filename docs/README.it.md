<p align="center"><img src="logo.png" width="120" alt=""></p>

<h1 align="center">PurchaseKeeper</h1>

<p align="center">Trascina una fattura: l'app archivia l'acquisto, il prezzo e la garanzia.<br>Un'app gratuita per Windows e Mac. Senza account, i tuoi dati restano sul tuo computer.</p>

<p align="center">
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="images/it/button-windows.svg" height="46" alt="Scarica per Windows"></a>
  &nbsp;
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="images/it/button-mac.svg" height="46" alt="Scarica per Mac"></a>
</p>

<p align="center">
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="https://img.shields.io/github/v/release/TGGSIO/PurchaseKeeper?color=0071e3&amp;style=flat-square&amp;labelColor=3a3a3c&amp;label=version" alt="versione"></a>
  <a href="../LICENSE"><img src="https://img.shields.io/badge/_-MIT-0071e3?color=0071e3&amp;style=flat-square&amp;labelColor=3a3a3c&amp;label=license" alt="MIT"></a>
</p>

<p align="center"><a href="../README.md">English</a> · <a href="README.fr.md">Français</a> · <a href="README.es.md">Español</a> · <a href="README.de.md">Deutsch</a> · <b>Italiano</b></p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/it/demo-sombre.webp">
    <img src="images/it/demo.webp" width="820" alt="Una fattura trascinata nella finestra: l'acquisto viene creato con il prezzo e la garanzia">
  </picture>
</p>

## Indice

- [Panoramica](#panoramica)
- [Funzioni](#funzioni)
- [Installare](#installare)
- [Guida](#guida)
- [Impostazioni](#impostazioni)
- [Risolvere i problemi](#risolvere-i-problemi)
- [Privacy e sicurezza](#privacy-e-sicurezza)
- [Domande](#domande)
- [Per gli sviluppatori](#per-gli-sviluppatori)
- [Segnalare un problema](#segnalare-un-problema)
- [Ringraziamenti](#ringraziamenti)
- [Licenza e note legali](#licenza-e-note-legali)

## Panoramica

PurchaseKeeper tiene traccia di ciò che compri: l'oggetto, la fattura, le foto, la garanzia e il prezzo. Trascini una fattura nella finestra, l'app la legge e crea l'acquisto.

- **Automatica**: negozio, data, articoli, prezzi e numero d'ordine vengono letti dalla fattura e controllati al centesimo.
- **Prudente**: se qualcosa non torna, non viene salvato nulla. L'app mostra che cosa controllare.
- **Privata**: tutto resta sul tuo computer, cifrato con la tua password.
- **Gratuita e aperta**: niente pubblicità, niente account, nessuna versione a pagamento. Tutto il codice è qui.

### Novità della versione 3.5

- Un **dossier per l'assicurazione**: un unico PDF con tutto ciò che hai, i prezzi, le foto, i numeri di serie e le fatture originali. Tutti gli oggetti o solo alcuni, con una password se vuoi.
- Un **dossier del guasto**: il messaggio al negozio, la foto e la fattura in un unico PDF, pronto da inviare.

Le modifiche di ogni versione sono nella [pagina delle versioni](https://github.com/TGGSIO/PurchaseKeeper/releases/latest).

## Funzioni

| Fatture | |
|---|---|
| File | PDF, JPG e PNG, comprese foto e schermate (il testo delle immagini viene letto offline) |
| Più articoli | Un acquisto per articolo, con spedizione e sconto ripartiti |
| Più fatture | Un file che ne contiene diverse viene diviso |
| Controlli | Totale, date, doppioni. Un valore dubbio è cerchiato in arancione |
| Ordini online | Una schermata di un ordine AliExpress basta quando non c'è una vera fattura |

| Acquisti e garanzie | |
|---|---|
| Acquisti | Ricerca, filtri, elenco o etichette, foto, numeri di serie |
| Garanzie | Data di fine di ogni oggetto. Quelle che scadono presto sono nella home |
| Promemoria | Una notifica prima della fine di una garanzia, anche con l'app chiusa |
| Riparazioni | Una scheda per ogni guasto, con la cronologia e i documenti |
| Dossier del guasto | Il messaggio al negozio, la foto e la fattura in un unico PDF |
| Dossier assicurazione | Un unico PDF con oggetti, prezzi, foto, numeri di serie e fatture originali. Password facoltativa |
| Spese | Per mese e per categoria, confrontate con l'anno prima, esportabili in CSV o Excel |

| L'app | |
|---|---|
| Sicurezza | Password, cifratura, chiave di emergenza |
| Copia di sicurezza | Automatica a ogni avvio, ogni settimana su un altro disco, o completa in un solo file |
| Aspetto | Chiaro, scuro o come il tuo computer |
| Lingue | Italiano, inglese, francese, spagnolo e tedesco |
| Aggiornamenti | Annunciati all'avvio |

## Installare

| Computer | File | Serve |
|---|---|---|
| Windows | `PurchaseKeeper.exe` | Windows 10 o 11 (64 bit) |
| Mac con chip Apple (M1 o successivo) | `PurchaseKeeper_v3.5.0_Mac_Apple.dmg` | macOS 15 o successivo |
| Mac con processore Intel | `PurchaseKeeper_v3.5.0_Mac_Intel.dmg` | macOS 15 o successivo |

Tutti i file sono nella [pagina delle versioni](https://github.com/TGGSIO/PurchaseKeeper/releases/latest).

### Windows

1. Scarica il file, mettilo nella cartella che vuoi e aprilo. Non c'è niente da installare.
2. Scegli una password, poi annota la chiave di emergenza.

> **"PC protetto da Windows"?** È normale: l'app non è firmata, perché un certificato si paga ogni anno. Fai clic su "Ulteriori informazioni", poi su "Esegui comunque".

### Mac

1. Guarda quale Mac hai: menu Apple, "Informazioni su questo Mac".
2. Scarica il file corrispondente e aprilo.
3. Trascina PurchaseKeeper in Applicazioni, poi aprilo da lì.
4. macOS lo blocca la prima volta, perché l'app non è firmata da Apple. Apri Impostazioni di Sistema, "Privacy e sicurezza", scorri in basso e fai clic su "Apri comunque".
5. Scegli una password, poi annota la chiave di emergenza.

> **Conserva la chiave di emergenza.** Senza la password e senza questa chiave nessuno può aprire i tuoi dati, nemmeno l'autore dell'app.

### Verificare il file scaricato

L'impronta SHA-256 di ogni file è nella pagina della sua versione. Per confrontarla con la tua:

```powershell
Get-FileHash .\PurchaseKeeper.exe
```

```bash
shasum -a 256 PurchaseKeeper_v3.5.0_Mac_Apple.dmg
```

### Aggiornare

L'app cerca una nuova versione a ogni avvio. Se fai clic su **Più tardi**, non ne parla più per una settimana. Su Windows, fai clic su **Installa**: si chiude, si aggiorna e si riapre. Su un Mac, apre la pagina di download: trascina la nuova app in Applicazioni. I tuoi dati non cambiano.

Le versioni 3.1 e precedenti, e la primissima 3.2.0, non sanno farlo: sostituisci tu il file con quello nuovo, una sola volta.

### Disinstallare

- **Windows**: elimina `PurchaseKeeper.exe`.
- **Mac**: trascina PurchaseKeeper da Applicazioni al Cestino.

I tuoi dati restano nella loro cartella: vedi [Dove sono i miei dati](#dove-sono-i-miei-dati).

## Guida

### Aggiungere una fattura

Trascina uno o più file nella finestra, incollali (Ctrl+V, o Cmd+V su un Mac), oppure fai clic su **Aggiungi una fattura**.

- **Tutto torna**: l'acquisto viene creato. Puoi vederlo, correggerlo o annullarlo.
- **Qualcosa non torna**: la fattura va in **Da controllare**, e la sua pagina mostra i campi da controllare accanto al documento.

<p align="center"><img src="images/it/verification.webp" width="760" alt="Una fattura dubbia: il totale sbagliato è cerchiato in arancione, poi corretto e salvato"></p>

### Trovare un acquisto

**Acquisti** mostra tutto. Cerca per nome, negozio o numero di serie, filtra per categoria, negozio o anno, e scegli l'elenco o le etichette. Fai clic su un acquisto per aprire la sua scheda: dettagli, garanzia e note, foto e fatture.

<p align="center"><img src="images/it/recherche.webp" width="760" alt="Ricerca di un acquisto, poi passaggio alle etichette"></p>

### Seguire le garanzie e i guasti

**Garanzie** mostra per quanto tempo ogni oggetto è ancora coperto: 2 anni per il nuovo, 1 anno per l'usato, dalla consegna, o di più se il negozio offre di più. Se qualcosa si guasta, apri una scheda in **Riparazioni**.

In **Impostazioni**, **Avvisa prima della scadenza** mostra una notifica 1 settimana, 1 mese o 3 mesi prima, quando accedi al computer, anche con l'app chiusa. È spento finché non scegli un anticipo.

<p align="center"><img src="images/it/garanties.webp" width="760" alt="Le garanzie ordinate per data di fine, poi le riparazioni"></p>

### Vedere le spese

**Spese** mostra ogni mese e ogni categoria. **Esporta** crea un file CSV o Excel.

<p align="center"><img src="images/it/depenses.webp" width="760" alt="Le spese per mese e per categoria, poi il menu di esportazione"></p>

### Cambiare lingua o tema

I due pulsanti sono in basso a sinistra nella finestra. L'app si riapre nella lingua scelta. I tuoi acquisti non vengono tradotti.

<p align="center"><img src="images/it/reglages.webp" width="760" alt="Il pulsante del tema, poi quello della lingua, in basso a sinistra"></p>

### Fare una copia di sicurezza

In **Impostazioni**, **Copia su un altro disco** fa una copia completa ogni settimana nella cartella scelta, quando l'app è aperta e il disco collegato. Vengono conservate le ultime 8. **Copia di sicurezza completa** crea un solo file con tutto. **Ripristina una copia di sicurezza** lo rimette a posto: serve la password che avevi quando hai fatto la copia, o la sua chiave di emergenza.

Una copia fatta su Windows può essere ripristinata su un Mac, e viceversa.

### IA locale (facoltativa)

Con [Ollama](https://ollama.com) sul tuo computer, l'app può anche proporre la marca, il modello e la categoria di un oggetto. Installalo, poi esegui `ollama pull gemma3:4b`. Le proposte restano indicate come supposte finché non le confermi. Senza Ollama, tutto il resto funziona allo stesso modo.

## Impostazioni

| Impostazione | A che cosa serve |
|---|---|
| **Tema** | Chiaro, scuro o come il tuo computer |
| **Lingua** | L'app si riapre nella lingua scelta |
| **Avvisa prima della scadenza** | Notifica 1 settimana, 1 mese o 3 mesi prima della fine di una garanzia |
| **Crea gli acquisti automaticamente** | Se lo spegni, controlli tu ogni fattura |
| **Blocca automaticamente dopo** | Richiede di nuovo la password quando non ci sei |
| **Chiave di emergenza** | Crea una nuova chiave. Quella vecchia non funziona più |
| **Cartella dei dati** | Sposta i tuoi dati in un'altra cartella |
| **Copia su un altro disco** | Una copia completa ogni settimana |
| **Aggiornamenti** | Cerca una nuova versione, o spegne questa ricerca |

## Risolvere i problemi

| Problema | Che cosa fare |
|---|---|
| Una fattura viene letta male | Correggila nella sua pagina prima di confermare. Un PDF nitido del negozio funziona meglio di una foto |
| La fattura è già stata importata | È già nell'app: non è stato creato nulla due volte |
| Ho dimenticato la password | Nella schermata di blocco, usa la chiave di emergenza |
| La copia settimanale è in ritardo | Collega il disco scelto e lascia l'app aperta un momento |
| Nessun promemoria su Windows | Controlla che PurchaseKeeper sia consentito in Impostazioni, "App", "Avvio" |
| Nessun promemoria su un Mac | Controlla che PurchaseKeeper sia consentito in Impostazioni di Sistema, "Generali", "Elementi login" |
| L'app non trova aggiornamenti | Controlla la connessione, o guarda la [pagina delle versioni](https://github.com/TGGSIO/PurchaseKeeper/releases/latest) |

## Privacy e sicurezza

- Acquisti, fatture e foto non vengono mai inviati, e l'app non raccoglie nulla.
- Si collega a Internet per una sola cosa: chiedere a GitHub qual è l'ultima versione, e scaricarla se sei d'accordo. Come ogni sito, GitHub vede allora il tuo indirizzo IP. Puoi spegnerlo in **Impostazioni**.
- Può anche comunicare con Ollama, sul tuo computer, se l'hai installato.
- Database, fatture, foto e copie sono cifrati (AES-256-GCM). La chiave è protetta dalla tua password (Argon2id).
- La password non è scritta da nessuna parte.
- Se attivi il promemoria, le date di fine delle garanzie restano in chiaro in `config.json`, senza nomi né prezzi: la notifica appare prima che tu scriva la password. PurchaseKeeper viene anche aggiunto ai programmi che partono con il computer.
- Il registro degli errori contiene solo il tipo di errore e il punto del programma, mai i tuoi dati.
- Le esportazioni CSV ed Excel possono essere lette da chiunque abbia il file, a meno che tu non dia loro una password.

La cifratura non è stata controllata da un esperto indipendente.

### Dove sono i miei dati

- **Windows**: `%LOCALAPPDATA%\PurchaseKeeper`. Se usavi la versione 3.1 o precedente, i tuoi dati restano in `%LOCALAPPDATA%\InventaireDepenses`.
- **Mac**: `~/Library/Application Support/PurchaseKeeper`.

Puoi scegliere un'altra cartella in **Impostazioni**.

| Elemento | Contenuto |
|---|---|
| `inventaire.db` | Acquisti, garanzie, spese |
| `securite.json` | Ciò che serve per aprire i dati con la tua password. Non eliminarlo |
| `factures`, `photos`, `pieces` | I tuoi file, cifrati |
| `sauvegardes` | Il database a ciascuno degli ultimi 14 avvii |

## Domande

**Quali lingue parla?** Italiano, inglese, francese, spagnolo e tedesco. Parte nella lingua del tuo computer, o in inglese se non la conosce.

**Legge le fatture che non sono in francese?** È fatta per le fatture francesi, in euro. Le altre possono essere lette male: controllale prima di confermare.

**Funziona su Linux o sul telefono?** No, solo su Windows e Mac.

**È davvero gratuita?** Sì. Non c'è pubblicità e non c'è niente da comprare.

**Posso usarla su due computer?** Sì, ma non condividono i dati. Per spostare tutto, fai una copia completa su uno e ripristinala sull'altro.

## Per gli sviluppatori

### Avviare dal codice

Serve Python 3.14, la versione usata per creare l'app.

```powershell
# Windows
git clone https://github.com/TGGSIO/PurchaseKeeper.git
cd PurchaseKeeper
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python main.py
```

```bash
# Mac
git clone https://github.com/TGGSIO/PurchaseKeeper.git
cd PurchaseKeeper
python3 -m venv .venv
.venv/bin/pip install --only-binary :all: -r requirements.txt
.venv/bin/python main.py
```

Per provarla con dati di esempio:

```powershell
# Windows
$env:INVENTAIRE_DOSSIER = "$env:TEMP\inventaire_essai"
.venv\Scripts\python main.py --demo
```

```bash
# Mac
INVENTAIRE_DOSSIER=/tmp/inventaire_essai .venv/bin/python main.py --demo
```

### Creare e provare

| Comando | Risultato |
|---|---|
| `lancer_tests.bat` | Esegue 525 test, in cartelle temporanee |
| `.venv\Scripts\python construire.py` | Esegue i test, crea il `.exe`, lo prova, poi lo mette in `dist\` |
| `bash construire_mac.sh` | Su un Mac: crea l'app e il suo `.dmg` in `dist/` |
| `bash outils/essai_mac.sh captures` | Su un Mac: installa il `.dmg` in una cartella a parte e prova l'app |
| `.venv\Scripts\python outils\creer_factures_exemple.py` | Crea fatture inventate per provare |

### Struttura del progetto

```
main.py                    punto di ingresso
construire.py              crea il .exe
construire_mac.sh          crea l'app per Mac
inventaire/                database, regole, sicurezza, copie
inventaire/factures/       lettura e controllo delle fatture
inventaire/langues/        i testi in 4 lingue, legati a quelli francesi del codice
inventaire/ia/             IA locale facoltativa
inventaire/ui/             l'interfaccia
inventaire/simulateurs/    servizi e fatture finti per i test
ressources/                icona, carattere, immagini, dati per leggere le immagini
tests/                     test automatici
```

Il codice e i suoi commenti sono in francese. Alcune parti, come il tracciamento dei pacchi, non sono più mostrate nell'app.

## Segnalare un problema

Apri un [ticket](https://github.com/TGGSIO/PurchaseKeeper/issues) con la tua versione dell'app e di Windows o macOS, e ciò che hai fatto. Non pubblicare mai una fattura vera, la tua password o la chiave di emergenza.

## Ringraziamenti

| Progetto | Ruolo | Licenza |
|---|---|---|
| [Qt for Python](https://www.qt.io/qt-for-python) | La finestra | LGPL |
| [PyMuPDF](https://github.com/pymupdf/PyMuPDF) | Lettura dei PDF | AGPL |
| [Tesseract](https://github.com/tesseract-ocr/tesseract), [tesserocr](https://github.com/sirfz/tesserocr) | Lettura delle immagini | Apache 2.0, MIT |
| [cryptography](https://cryptography.io) | Cifratura | Apache 2.0 o BSD |
| [openpyxl](https://openpyxl.readthedocs.io) | File Excel | MIT |
| [Inter](https://rsms.me/inter/) | Carattere | OFL |

## Licenza e note legali

Il codice è pubblicato con la [licenza MIT](../LICENSE). L'app da scaricare contiene anche PyMuPDF, con licenza AGPL: se distribuisci l'app, o una versione modificata, devi anche rendere disponibile tutto il suo codice sorgente.

Le date di garanzia sono promemoria, non consulenza legale. L'app non è legata ai negozi e ai marchi citati qui. Gli acquisti e le fatture nelle immagini sono esempi inventati.
