<p align="center"><img src="logo.png" width="120" alt=""></p>

<h1 align="center">PurchaseKeeper</h1>

<p align="center">Trascina una fattura: l'app archivia l'acquisto, il prezzo e la garanzia.<br>Un'app gratuita per Windows e Mac. Senza pubblicità e senza account.</p>

<p align="center">
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="images/it/button-windows.svg" height="46" alt="Scarica per Windows"></a>
  &nbsp;
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="images/it/button-mac.svg" height="46" alt="Scarica per Mac"></a>
</p>

<p align="center"><a href="https://github.com/TGGSIO/PurchaseKeeper/releases/tag/v3.6.0-rust-beta">Versione in Rust per Windows (beta)</a></p>

<p align="center">
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="https://img.shields.io/github/v/release/TGGSIO/PurchaseKeeper?color=0071e3&amp;style=flat-square&amp;labelColor=3a3a3c&amp;label=version" alt="versione"></a>
  <a href="../LICENSE"><img src="https://img.shields.io/badge/_-MIT-0071e3?color=0071e3&amp;style=flat-square&amp;labelColor=3a3a3c&amp;label=license" alt="licenza MIT"></a>
</p>

<p align="center"><a href="../README.md">English</a> · <a href="README.fr.md">Français</a> · <a href="README.es.md">Español</a> · <a href="README.de.md">Deutsch</a> · <b>Italiano</b> · <a href="README.pt.md">Português</a> · <a href="README.nl.md">Nederlands</a> · <a href="README.pl.md">Polski</a> · <a href="README.tr.md">Türkçe</a> · <a href="README.ru.md">Русский</a> · <a href="README.uk.md">Українська</a> · <a href="README.ar.md">العربية</a>‎ · <a href="README.fa.md">فارسی</a>‎ · <a href="README.ur.md">اردو</a>‎ · <a href="README.hi.md">हिन्दी</a> · <a href="README.bn.md">বাংলা</a> · <a href="README.ta.md">தமிழ்</a> · <a href="README.zh.md">简体中文</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.vi.md">Tiếng Việt</a> · <a href="README.th.md">ไทย</a> · <a href="README.id.md">Bahasa Indonesia</a> · <a href="README.tl.md">Filipino</a> · <a href="README.sw.md">Kiswahili</a></p>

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
- [Formati](#formati)
- [Risolvere i problemi](#risolvere-i-problemi)
- [Privacy e sicurezza](#privacy-e-sicurezza)
- [Domande](#domande)
- [Per gli sviluppatori](#per-gli-sviluppatori)
- [Segnalare un problema](#segnalare-un-problema)
- [Sostenere il progetto](#sostenere-il-progetto)
- [Ringraziamenti](#ringraziamenti)
- [Licenza e note legali](#licenza-e-note-legali)

## Panoramica

PurchaseKeeper tiene traccia di ciò che compri: l'oggetto, la sua fattura, le sue foto, la sua garanzia e il suo prezzo. Trascini una fattura sulla finestra, l'app la legge e crea l'acquisto. Succede tutto in una sola finestra, e non c'è altro da installare.

- **Automatica**: negozio, data, articoli, prezzi e numero d'ordine vengono letti dalla fattura e controllati al centesimo.
- **Prudente**: se qualcosa non torna, non viene salvato nulla. L'app mostra che cosa controllare.
- **Privata**: tutto resta sul tuo computer, cifrato con la tua password.
- **Gratuita e aperta**: niente pubblicità, niente account, nessuna versione a pagamento. Tutto il codice è qui.
- **25 lingue**: dall'italiano e dall'inglese all'arabo, all'hindi, al cinese e al giapponese. L'elenco completo è in cima a questa pagina.

### Novità della versione 3.6

- L'app è disponibile in **25 lingue**.
- In arabo, persiano e urdu tutta la finestra si legge da destra a sinistra.
- Nei file PDF, i titoli e gli importi risaltano meglio.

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
| Lingue | 25, e puoi cambiare quando vuoi |
| Aggiornamenti | Annunciati all'avvio |

## Installare

| Computer | File | Serve |
|---|---|---|
| Windows | `PurchaseKeeper.exe` | Windows 10 o 11 (64 bit) |
| Mac con chip Apple (M1 o successivo) | `PurchaseKeeper_v3.6.0_Mac_Apple.dmg` | macOS 15 o successivo |
| Mac con processore Intel | `PurchaseKeeper_v3.6.0_Mac_Intel.dmg` | macOS 15 o successivo |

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

L'app si avvia nella lingua del tuo computer. Per cambiarla, fai clic sulle due lettere in basso a sinistra e scegli la tua lingua.

### Verificare il file scaricato

L'impronta SHA-256 di ogni file è nella pagina della sua versione. Per confrontarla con la tua:

```powershell
Get-FileHash .\PurchaseKeeper.exe
```

```bash
shasum -a 256 PurchaseKeeper_v3.6.0_Mac_Apple.dmg
```

### Aggiornare

L'app cerca una nuova versione a ogni avvio. Se fai clic su **Più tardi**, non ne parla più per una settimana. Su Windows, fai clic su **Installa**: si chiude, si aggiorna e si riapre. Su un Mac, apre la pagina di download: trascina la nuova app in Applicazioni. I tuoi dati non cambiano.

Le versioni 3.1 e precedenti, e la primissima 3.2.0, non sanno farlo: sostituisci tu il file con quello nuovo, una sola volta.

### Disinstallare

- **Windows**: elimina `PurchaseKeeper.exe`.
- **Mac**: trascina PurchaseKeeper da Applicazioni al Cestino.

I tuoi dati restano sul tuo computer: per cancellarli, elimina la cartella indicata in [Dove sono i miei dati](#dove-sono-i-miei-dati).

## Guida

### Aggiungere una fattura

1. Trascina uno o più file nella finestra, incollali (Ctrl+V, o Cmd+V su un Mac), oppure fai clic su **Aggiungi una fattura**.
2. **Tutto torna**: l'acquisto viene creato. Puoi vederlo, correggerlo o annullarlo.
3. **Qualcosa non torna**: la fattura va in **Da controllare**, e la sua pagina mostra i campi da controllare accanto al documento.

<p align="center"><img src="images/it/verification.webp" width="760" alt="Una fattura dubbia: il totale sbagliato è cerchiato in arancione, poi corretto e salvato"></p>

### Trovare un acquisto

**Acquisti** mostra tutto. Cerca per nome, negozio o numero di serie, filtra per categoria, negozio o anno, e scegli l'elenco o le etichette. Fai clic su un acquisto per aprire la sua scheda: dettagli, garanzia e note, foto e fatture.

<p align="center"><img src="images/it/recherche.webp" width="760" alt="Ricerca di un acquisto, poi passaggio alle etichette"></p>

### Seguire le garanzie e i guasti

**Garanzie** mostra per quanto tempo ogni oggetto è ancora coperto: 2 anni per il nuovo, 1 anno per l'usato, dalla consegna, o di più se il negozio offre di più. Se qualcosa si guasta, apri una scheda in **Riparazioni**.

In **Impostazioni**, **Avvisa prima della scadenza** mostra una notifica 1 settimana, 1 mese o 3 mesi prima, quando accedi al computer, anche con l'app chiusa. È spento finché non scegli un anticipo.

<p align="center"><img src="images/it/garanties.webp" width="760" alt="Le garanzie ordinate per data di fine, poi le riparazioni"></p>

### Se si guasta

1. Apri l'acquisto e fai clic su **Se si guasta**.
2. Scrivi che cosa non va. Il messaggio per il negozio è pronto, con le date e i numeri.
3. Fai clic su **Copia il messaggio**, o su **Crea il dossier PDF…** per riunire il messaggio, la foto e la fattura in un solo PDF.

<p align="center"><img src="images/it/panne.webp" width="760" alt="Scrivere che cosa non va, poi creare il PDF per il negozio"></p>

### Preparare un dossier per l'assicurazione

In **Acquisti**, fai clic su **Dossier assicurazione**. Un solo PDF riunisce tutto ciò che possiedi, con i prezzi, le foto, i numeri di serie e le fatture originali. Fai clic su **Scegli** per tenere solo alcuni oggetti, per esempio dopo un furto. L'app mostra anche ciò che manca, e puoi aggiungere una password.

Conserva una copia fuori casa.

<p align="center"><img src="images/it/assurance.webp" width="760" alt="Creare il dossier per l'assicurazione, poi si apre il PDF"></p>

### Vedere le spese

**Spese** mostra ogni mese e ogni categoria. **Esporta** crea un file CSV o Excel.

<p align="center"><img src="images/it/depenses.webp" width="760" alt="Le spese per mese e per categoria, poi il menu di esportazione"></p>

### Fare una copia di sicurezza

In **Impostazioni**, **Copia su un altro disco** fa una copia completa ogni settimana nella cartella scelta, quando l'app è aperta e il disco collegato. Vengono conservate le ultime 8. **Copia di sicurezza completa** crea un solo file con tutto. **Ripristina una copia di sicurezza** lo rimette a posto: serve la password che avevi quando hai fatto la copia, o la sua chiave di emergenza.

Una copia fatta su Windows può essere ripristinata su un Mac, e viceversa.

### IA locale (facoltativa)

Con [Ollama](https://ollama.com) sul tuo computer, l'app può anche proporre la marca, il modello e la categoria di un oggetto. Installalo, poi esegui `ollama pull gemma3:4b`. Le proposte sono segnate "supposto" finché non le confermi. Senza Ollama, tutto il resto funziona allo stesso modo.

### Scorciatoie

| Azione | Come |
|---|---|
| Aggiungere fatture | Trascinare i file sulla finestra, o Ctrl+V (Cmd+V su un Mac) |
| Spostarsi in un elenco o in un menu | Frecce su e giù |
| Aprire l'acquisto selezionato, o confermare | Enter |
| Chiudere un pannello o un menu | Esc |
| Ingrandire un documento | Ctrl (Cmd su un Mac) con la rotellina del mouse |

## Impostazioni

I pulsanti del tema e della lingua sono anche in basso a sinistra nella finestra. I tuoi acquisti non vengono tradotti.

<p align="center"><img src="images/it/reglages.webp" width="760" alt="Il pulsante del tema, poi quello della lingua, in basso a sinistra"></p>

| Impostazione | A che cosa serve | All'inizio |
|---|---|---|
| **Tema** | Chiaro, scuro o come il tuo computer | Scuro |
| **Lingua** | L'app si riapre nella lingua scelta | Quella del computer |
| **Avvisa prima della scadenza** | Notifica 1 settimana, 1 mese o 3 mesi prima della fine di una garanzia | Mai |
| **Crea gli acquisti automaticamente** | Se lo spegni, controlli tu ogni fattura | Attivo |
| **Metodo di pagamento predefinito** | Usato quando la fattura non dice come hai pagato | Nessuno |
| **«Confezione da 4» sulla fattura** | Una scheda con la quantità, o una scheda per oggetto | Una scheda con la quantità |
| **Blocca automaticamente dopo** | Richiede di nuovo la password quando non ci sei | 15 minuti |
| **Chiave di emergenza** | Crea una nuova chiave. Quella vecchia non funziona più | |
| **Cartella dei dati** | Sposta i tuoi dati in un'altra cartella | |
| **Copia su un altro disco** | Una copia completa ogni settimana | Disattivato |
| **Importa acquisti** | Aggiunge acquisti da un file CSV | |
| **Cerca a ogni avvio** | Cerca una nuova versione dell'app | Attivo |

## Formati

| Fatture | Da sapere |
|---|---|
| PDF | La scelta migliore: il testo viene letto direttamente |
| JPG, PNG, PDF scansionato | Letto con il riconoscimento del testo. L'immagine deve essere nitida e dritta |

| File creati dall'app | Formati |
|---|---|
| Dossier assicurazione | PDF, con o senza password |
| Dossier del guasto | PDF |
| Spese | CSV o Excel, con o senza password |
| Copia di sicurezza completa | ZIP, cifrato |

## Risolvere i problemi

| Problema | Soluzione |
|---|---|
| Una fattura viene letta male | Correggila nella sua pagina prima di confermare. Un PDF nitido del negozio funziona meglio di una foto |
| L'app dice che una fattura è già importata | Non è stato creato nulla due volte: l'acquisto è già nell'app |
| Ho dimenticato la password | Nella schermata di blocco, usa la chiave di emergenza |
| La copia settimanale è in ritardo | Collega il disco scelto e lascia l'app aperta un momento |
| Nessun promemoria su Windows | Controlla che PurchaseKeeper sia consentito in Impostazioni, "App", "Avvio" |
| Nessun promemoria su un Mac | Controlla che PurchaseKeeper sia consentito in Impostazioni di Sistema, "Generali", "Elementi login" |
| L'app non trova aggiornamenti | Controlla la connessione, o guarda la [pagina delle versioni](https://github.com/TGGSIO/PurchaseKeeper/releases/latest) |

Se il problema continua, [segnalalo](#segnalare-un-problema).

## Privacy e sicurezza

PurchaseKeeper non raccoglie nulla: nessun account, nessuna statistica, nessuna pubblicità. I tuoi acquisti, le fatture e le foto non vengono mai inviati. Contatta solo questi servizi:

| Servizio | Perché | Quando |
|---|---|---|
| GitHub | Per cercare gli aggiornamenti. Come ogni sito, vede il tuo indirizzo IP | A ogni apertura dell'app, si può disattivare |
| Ollama | Per proporre una marca o una categoria, sul tuo computer | Solo se l'hai installato |

- Database, fatture, foto e copie sono cifrati (AES-256-GCM). La chiave è protetta dalla tua password (Argon2id).
- La password non è scritta da nessuna parte.
- Se attivi il promemoria, le date di fine delle garanzie restano in chiaro in `config.json`, senza nomi né prezzi: la notifica appare prima che tu scriva la password. PurchaseKeeper viene anche aggiunto ai programmi che partono con il computer.
- Il registro degli errori contiene solo il tipo di errore e il punto del programma, mai i tuoi dati.
- I file PDF, CSV ed Excel possono essere letti da chiunque li abbia, a meno che tu non dia loro una password.

La cifratura non è stata controllata da un esperto indipendente.

### Dove sono i miei dati

- **Windows**: `%LOCALAPPDATA%\PurchaseKeeper`. Se usavi la versione 3.1 o precedente, i tuoi dati restano in `%LOCALAPPDATA%\InventaireDepenses`.
- **Mac**: `~/Library/Application Support/PurchaseKeeper`

Puoi scegliere un'altra cartella in **Impostazioni**.

| Elemento | Contenuto |
|---|---|
| `inventaire.db` | Acquisti, garanzie, spese |
| `securite.json` | Ciò che serve per aprire i dati con la tua password. Non eliminarlo |
| `factures`, `photos`, `pieces` | I tuoi file, cifrati |
| `sauvegardes` | Il database a ciascuno degli ultimi 14 avvii |

## Domande

<details>
<summary>È davvero gratuita?</summary>

Sì. Non c'è pubblicità e non c'è niente da comprare.

Le donazioni sono facoltative e non sbloccano nulla.

</details>

<details>
<summary>Legge le fatture che non sono in francese?</summary>

È fatta per le fatture francesi, in euro. Le altre possono essere lette male: controllale prima di confermare.

</details>

<details>
<summary>Perché il mio antivirus o Windows mostra un avviso?</summary>

Perché l'app non è firmata e finora l'hanno scaricata in pochi. Puoi leggere tutto il codice qui, creare l'app da te, o confrontare l'impronta del tuo file con quella della pagina della versione.

</details>

<details>
<summary>Esiste una versione per Android, iPhone o Linux?</summary>

No, solo per Windows e Mac.

</details>

<details>
<summary>Posso usarla su due computer?</summary>

Sì, ma non condividono i dati. Per spostare tutto, fai una copia completa su uno e ripristinala sull'altro.

</details>

<details>
<summary>Posso cambiare lingua più tardi?</summary>

Sì. Fai clic sulle due lettere in basso a sinistra nella finestra. L'app si riapre nella nuova lingua.

</details>

## Per gli sviluppatori

L'app è scritta in Python. La sua finestra è fatta con [Qt for Python](https://www.qt.io/qt-for-python).

```mermaid
flowchart LR
  I["Fattura<br>PDF, JPG, PNG"] --> L["Lettura del testo"]
  L --> C["Controlli"]
  C -->|"tutto corrisponde"| A["Acquisto e garanzia"]
  C -->|"un dubbio"| V["Da controllare"]
  V -->|"corretto"| A
  A --> D["Database cifrato"]
```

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

### Creare l'app

| Comando | Risultato |
|---|---|
| `.venv\Scripts\python construire.py` | Esegue i test, crea il `.exe`, lo prova, poi lo mette in `dist\` |
| `bash construire_mac.sh` | L'app per Mac e il suo file `.dmg`, su un Mac |
| `.venv\Scripts\python outils\creer_factures_exemple.py` | Crea fatture inventate per provare |

### Test

`lancer_tests.bat` esegue più di 700 test: lettura delle fatture, garanzie, cifratura, copie, file PDF, lingue e interfaccia. Usano cartelle temporanee, quindi i tuoi dati non vengono toccati.

La versione per Mac viene creata e provata sui Mac di GitHub, con `.github/workflows/mac.yml`.

### Struttura del progetto

```
main.py                    punto di ingresso
construire.py              crea il .exe
construire_mac.sh          crea l'app per Mac
inventaire/                database, regole, sicurezza, copie
inventaire/factures/       lettura e controllo delle fatture
inventaire/langues/        traduzioni
inventaire/ia/             IA locale, facoltativa
inventaire/ui/             l'interfaccia
inventaire/simulateurs/    servizi e fatture finti per i test
ressources/                icona, carattere, immagini, dati per il riconoscimento del testo
tests/                     test automatici
```

Il codice e i suoi commenti sono in francese. Alcune parti, come il tracciamento dei pacchi, non sono più mostrate nell'app.

### Aggiungere una lingua

1. Copia `inventaire/langues/es.py` e traduci i suoi testi.
2. Aggiungi la lingua a `LANGUES`, `_WINDOWS` e `_embarquer` in `inventaire/langues/__init__.py`.
3. Esegui `python -m pytest tests/test_langues.py`: segnala i testi mancanti.

## Segnalare un problema

Apri una [segnalazione](https://github.com/TGGSIO/PurchaseKeeper/issues) e indica:

- la tua versione di PurchaseKeeper e di Windows o macOS;
- che cosa hai fatto e che cosa è successo.

Non pubblicare mai una fattura vera, la tua password o la tua chiave di recupero.

Anche le correzioni alle traduzioni sono benvenute: nessun madrelingua le ha ancora rilette.

## Sostenere il progetto

PurchaseKeeper è gratuito, che tu faccia una donazione o no. Se ti è utile, puoi sostenerne lo sviluppo:

- [GitHub Sponsors](https://github.com/sponsors/TGGSIO): con un account GitHub
- [Ko-fi](https://ko-fi.com/tggsio): senza account

## Ringraziamenti

| Progetto | Ruolo | Licenza |
|---|---|---|
| [Qt for Python](https://www.qt.io/qt-for-python) | La finestra | LGPL |
| [PyMuPDF](https://github.com/pymupdf/PyMuPDF) | Lettura dei PDF | AGPL |
| [Tesseract](https://github.com/tesseract-ocr/tesseract), [tesserocr](https://github.com/sirfz/tesserocr) | Lettura delle immagini | Apache 2.0, MIT |
| [cryptography](https://cryptography.io) | Cifratura | Apache 2.0, BSD |
| [openpyxl](https://openpyxl.readthedocs.io) | File Excel | MIT |
| [Inter](https://rsms.me/inter/) | Carattere | OFL |

## Licenza e note legali

Il codice è pubblicato con la [licenza MIT](../LICENSE). L'app da scaricare contiene anche PyMuPDF, con licenza AGPL: se distribuisci l'app, o una versione modificata, devi anche rendere disponibile tutto il suo codice sorgente.

Le date di garanzia sono promemoria, non consulenza legale. PurchaseKeeper non è affiliata ai negozi e ai marchi citati qui. Gli acquisti e le fatture visibili nelle immagini sono esempi inventati.
