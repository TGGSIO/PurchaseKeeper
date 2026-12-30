<p align="center"><img src="logo.png" width="120" alt=""></p>

<h1 align="center">PurchaseKeeper</h1>

<p align="center">Sleep een factuur erin, en de app bewaart de aankoop, de prijs en de garantie.<br>Een gratis app voor Windows en Mac. Geen reclame, geen account.</p>

<p align="center">
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="images/nl/button-windows.svg" height="46" alt="Downloaden voor Windows"></a>
  &nbsp;
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="images/nl/button-mac.svg" height="46" alt="Downloaden voor Mac"></a>
</p>

<p align="center"><a href="https://github.com/TGGSIO/PurchaseKeeper/releases/tag/v3.6.0-rust-beta">Rust-versie voor Windows (bèta)</a></p>

<p align="center">
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="https://img.shields.io/github/v/release/TGGSIO/PurchaseKeeper?color=0071e3&amp;style=flat-square&amp;labelColor=3a3a3c&amp;label=version" alt="versie"></a>
  <a href="../LICENSE"><img src="https://img.shields.io/badge/_-MIT-0071e3?color=0071e3&amp;style=flat-square&amp;labelColor=3a3a3c&amp;label=license" alt="licentie MIT"></a>
</p>

<p align="center"><a href="../README.md">English</a> · <a href="README.fr.md">Français</a> · <a href="README.es.md">Español</a> · <a href="README.de.md">Deutsch</a> · <a href="README.it.md">Italiano</a> · <a href="README.pt.md">Português</a> · <b>Nederlands</b> · <a href="README.pl.md">Polski</a> · <a href="README.tr.md">Türkçe</a> · <a href="README.ru.md">Русский</a> · <a href="README.uk.md">Українська</a> · <a href="README.ar.md">العربية</a>‎ · <a href="README.fa.md">فارسی</a>‎ · <a href="README.ur.md">اردو</a>‎ · <a href="README.hi.md">हिन्दी</a> · <a href="README.bn.md">বাংলা</a> · <a href="README.ta.md">தமிழ்</a> · <a href="README.zh.md">简体中文</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.vi.md">Tiếng Việt</a> · <a href="README.th.md">ไทย</a> · <a href="README.id.md">Bahasa Indonesia</a> · <a href="README.tl.md">Filipino</a> · <a href="README.sw.md">Kiswahili</a></p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/nl/demo-sombre.webp">
    <img src="images/nl/demo.webp" width="820" alt="Een factuur op het venster slepen: de aankoop wordt gemaakt met prijs en garantie">
  </picture>
</p>

## Inhoud

- [Overzicht](#overzicht)
- [Functies](#functies)
- [Installeren](#installeren)
- [Handleiding](#handleiding)
- [Instellingen](#instellingen)
- [Formaten](#formaten)
- [Problemen oplossen](#problemen-oplossen)
- [Privacy en veiligheid](#privacy-en-veiligheid)
- [Vragen](#vragen)
- [Voor ontwikkelaars](#voor-ontwikkelaars)
- [Een probleem melden](#een-probleem-melden)
- [Het project steunen](#het-project-steunen)
- [Dankwoord](#dankwoord)
- [Licentie en juridische informatie](#licentie-en-juridische-informatie)

## Overzicht

PurchaseKeeper houdt bij wat je koopt: het voorwerp, de factuur, de foto's, de garantie en de prijs. Je sleept een factuur op het venster, de app leest hem en maakt de aankoop. Alles gebeurt in één venster, en er hoeft niets anders geïnstalleerd te worden.

- **Automatisch**: winkel, datum, artikelen, prijzen en bestelnummer worden van de factuur gelezen en tot op de cent gecontroleerd.
- **Zorgvuldig**: als iets niet klopt, wordt er niets opgeslagen. De app laat zien wat je moet controleren.
- **Privé**: alles blijft op je computer, versleuteld met je wachtwoord.
- **Gratis en open**: geen reclame, geen account, geen betaalde versie. Alle code staat hier.
- **25 talen**: van Nederlands en Engels tot Arabisch, Hindi, Chinees en Japans. De volledige lijst staat bovenaan deze pagina.

### Nieuw in versie 3.6

- De app is beschikbaar in **25 talen**.
- In het Arabisch, Perzisch en Urdu leest het hele venster van rechts naar links.
- In de PDF-bestanden vallen titels en bedragen beter op.

De lijst met wijzigingen per versie staat op de [releasepagina](https://github.com/TGGSIO/PurchaseKeeper/releases/latest).

## Functies

| Facturen | |
|---|---|
| Bestanden | PDF, JPG en PNG, ook foto's en schermafbeeldingen (tekstherkenning werkt zonder internet) |
| Meerdere artikelen | Eén aankoop per artikel, met verzendkosten en kortingen verdeeld |
| Meerdere facturen | Een bestand met meer dan één factuur wordt gesplitst |
| Controles | Totaal, datums, dubbele. Een twijfelachtige waarde krijgt een oranje rand |
| Bestellingen op marktplaatsen | Een schermafbeelding van een AliExpress-bestelling werkt als er geen echte factuur is |

| Aankopen en garanties | |
|---|---|
| Aankopen | Zoeken, filters, lijst of kaarten, foto's, serienummers |
| Garanties | Einddatum van elk voorwerp, en wat binnenkort afloopt op de startpagina |
| Herinnering | Een melding voordat een garantie afloopt, ook als de app gesloten is |
| Reparaties | Een dossier voor elk defect, met geschiedenis en documenten |
| Defectdossier | Het bericht aan de winkel, de foto en de factuur in één PDF |
| Verzekeringsdossier | Eén PDF met je voorwerpen, prijzen, foto's, serienummers en originele facturen. Wachtwoord mogelijk |
| Uitgaven | Per maand en per categorie, vergeleken met het jaar ervoor, te exporteren naar CSV of Excel |

| De app | |
|---|---|
| Beveiliging | Wachtwoord, versleuteling, herstelsleutel |
| Back-up | Automatisch bij elke start, elke week op een andere schijf, of volledig in één bestand |
| Uiterlijk | Licht, donker of zoals je computer |
| Talen | 25, en je kunt altijd wisselen |
| Updates | Gemeld als de app start |

## Installeren

| Computer | Bestand | Je hebt nodig |
|---|---|---|
| Windows | `PurchaseKeeper.exe` | Windows 10 of 11 (64-bits) |
| Mac met een Apple-chip (M1 of nieuwer) | `PurchaseKeeper_v3.6.0_Mac_Apple.dmg` | macOS 15 of nieuwer |
| Mac met een Intel-processor | `PurchaseKeeper_v3.6.0_Mac_Intel.dmg` | macOS 15 of nieuwer |

Alle bestanden staan op de [releasepagina](https://github.com/TGGSIO/PurchaseKeeper/releases/latest).

### Windows

1. Download het bestand, zet het in een map naar keuze en open het. Er valt niets te installeren.
2. Kies een wachtwoord en schrijf de herstelsleutel op.

> **"Uw pc is door Windows beveiligd"?** Dat is normaal: de app is niet ondertekend, omdat een certificaat elk jaar geld kost. Klik op "Meer informatie" en dan op "Toch uitvoeren".

### Mac

1. Kijk welke Mac je hebt: Apple-menu, "Over deze Mac".
2. Download het bijbehorende bestand en open het.
3. Sleep PurchaseKeeper naar Apps en open het daar.
4. macOS blokkeert het de eerste keer, omdat de app niet door Apple is ondertekend. Open Systeeminstellingen, "Privacy en beveiliging", scrol omlaag en klik op "Open toch".
5. Kies een wachtwoord en schrijf de herstelsleutel op.

> **Bewaar je herstelsleutel.** Zonder het wachtwoord en zonder deze sleutel kan niemand je gegevens openen, ook de maker van de app niet.

De app start in de taal van je computer. Om die te wijzigen klik je linksonder op de twee letters en kies je je taal.

### Het gedownloade bestand controleren

De SHA-256-vingerafdruk van elk bestand staat op de releasepagina. Zo vergelijk je hem met die van jou:

```powershell
Get-FileHash .\PurchaseKeeper.exe
```

```bash
shasum -a 256 PurchaseKeeper_v3.6.0_Mac_Apple.dmg
```

### Bijwerken

De app zoekt bij elke start naar een nieuwe versie. Klik je op **Later**, dan begint hij een week lang niet meer over die versie. Klik op Windows op **Installeren**: de app sluit, werkt zich bij en opent opnieuw. Op een Mac opent hij de downloadpagina: sleep de nieuwe app naar Apps. Je gegevens veranderen niet.

Versies 3.1 en ouder, en de allereerste 3.2.0, hebben dit niet: vervang het bestand één keer zelf door het nieuwe.

### Verwijderen

- **Windows**: verwijder `PurchaseKeeper.exe`.
- **Mac**: sleep PurchaseKeeper van Apps naar de Prullenmand.

Je gegevens blijven op je computer: om ze te wissen verwijder je de map die staat bij [Waar alles wordt opgeslagen](#waar-alles-wordt-opgeslagen).

## Handleiding

### Factuur toevoegen

1. Sleep een of meer bestanden op het venster, plak ze (Ctrl+V, of Cmd+V op een Mac), of klik op **Factuur toevoegen**.
2. **Alles klopt**: de aankoop wordt gemaakt. Je kunt hem openen, verbeteren of ongedaan maken.
3. **Er klopt iets niet**: de factuur gaat naar **Te controleren**, en op zijn pagina staan de velden om te controleren naast het document.

<p align="center"><img src="images/nl/verification.webp" width="760" alt="Een twijfelachtige factuur: het foute totaal krijgt een oranje rand, wordt verbeterd en opgeslagen"></p>

### Een aankoop terugvinden

**Aankopen** toont alles. Zoek op naam, winkel of serienummer, filter op categorie, winkel of jaar, en kies de lijst of de kaarten. Klik op een aankoop om hem te openen: details, garantie en notities, foto's en facturen.

<p align="center"><img src="images/nl/recherche.webp" width="760" alt="Een aankoop zoeken en daarna overschakelen naar kaarten"></p>

### Garanties en reparaties volgen

**Garanties** laat zien hoelang elk voorwerp nog gedekt is: 2 jaar voor nieuw, 1 jaar voor tweedehands, gerekend vanaf de levering, of langer als de winkel meer geeft. Gaat er iets kapot, open dan een dossier in **Reparaties**.

In **Instellingen** toont **Waarschuwen voor de einddatum** een melding 1 week, 1 maand of 3 maanden van tevoren, als je je aanmeldt op je computer, ook als de app gesloten is. Dit staat uit tot je een termijn kiest.

<p align="center"><img src="images/nl/garanties.webp" width="760" alt="De garanties op einddatum, daarna de reparaties"></p>

### Als het stukgaat

1. Open de aankoop en klik op **Als het stukgaat**.
2. Schrijf wat er mis is. Het bericht aan de winkel staat klaar, met de datums en de nummers.
3. Klik op **Bericht kopiëren**, of op **PDF-dossier maken…** voor het bericht, de foto en de factuur in één PDF.

<p align="center"><img src="images/nl/panne.webp" width="760" alt="Schrijven wat er mis is en dan de PDF voor de winkel maken"></p>

### Een verzekeringsdossier voorbereiden

Klik in **Aankopen** op **Verzekeringsdossier**. Eén PDF bevat alles wat je hebt, met de prijzen, foto's, serienummers en originele facturen. Klik op **Kiezen** om maar enkele voorwerpen op te nemen, bijvoorbeeld na een diefstal. De app laat ook zien wat er ontbreekt, en je kunt een wachtwoord toevoegen.

Bewaar een kopie ergens anders dan thuis.

<p align="center"><img src="images/nl/assurance.webp" width="760" alt="Het verzekeringsdossier maken, daarna opent de PDF"></p>

### Je uitgaven bekijken

**Uitgaven** toont elke maand en elke categorie. **Exporteren** maakt een CSV- of Excel-bestand.

<p align="center"><img src="images/nl/depenses.webp" width="760" alt="Uitgaven per maand en per categorie, daarna het exportmenu"></p>

### Een back-up maken

In **Instellingen** maakt **Kopie op een andere schijf** elke week een volledige back-up in de map die je kiest, als de app open is en de schijf is aangesloten. De laatste 8 worden bewaard. **Volledige back-up** maakt één bestand met alles. **Back-up terugzetten** zet het terug: je hebt het wachtwoord nodig dat je had toen je de back-up maakte, of de herstelsleutel ervan.

Een back-up van Windows kan op een Mac worden teruggezet, en andersom.

### Lokale AI (niet verplicht)

Met [Ollama](https://ollama.com) op je computer kan de app ook het merk, het model en de categorie van een voorwerp voorstellen. Installeer het en voer `ollama pull gemma3:4b` uit. Voorstellen krijgen het label "aangenomen" tot je ze bevestigt. Zonder Ollama werkt al het andere hetzelfde.

### Sneltoetsen

| Actie | Hoe |
|---|---|
| Facturen toevoegen | Bestanden op het venster slepen, of Ctrl+V (Cmd+V op een Mac) |
| Door een lijst of menu gaan | Pijltjes omhoog en omlaag |
| De gekozen aankoop openen, of bevestigen | Enter |
| Een paneel of menu sluiten | Esc |
| Een document vergroten | Ctrl (Cmd op een Mac) met het muiswiel |

## Instellingen

De knoppen voor thema en taal staan ook linksonder in het venster. Je aankopen worden niet vertaald.

<p align="center"><img src="images/nl/reglages.webp" width="760" alt="De knop voor het thema, daarna die voor de taal, linksonder"></p>

| Instelling | Wat het doet | In het begin |
|---|---|---|
| **Thema** | Licht, donker of zoals je computer | Donker |
| **Taal** | De app opent opnieuw in de taal die je kiest | Die van je computer |
| **Waarschuwen voor de einddatum** | Melding 1 week, 1 maand of 3 maanden voordat een garantie afloopt | Nooit |
| **Aankopen automatisch aanmaken** | Zet je dit uit, dan controleer je elke factuur zelf | Aan |
| **Standaard betaalmethode** | Gebruikt als de factuur niet zegt hoe je hebt betaald | Geen |
| **“Set van 4” op de factuur** | Eén kaart met het aantal, of één kaart per voorwerp | Eén aankoop met het aantal |
| **Automatisch vergrendelen na** | Vraagt opnieuw om het wachtwoord als je weg bent | 15 minuten |
| **Herstelsleutel** | Maakt een nieuwe sleutel. De oude werkt niet meer | |
| **Gegevensmap** | Verplaatst je gegevens naar een andere map | |
| **Kopie op een andere schijf** | Elke week een volledige back-up | Uit |
| **Aankopen importeren** | Voegt aankopen toe uit een CSV-bestand | |
| **Zoeken bij elke start** | Zoekt een nieuwe versie van de app | Aan |

## Formaten

| Facturen | Goed om te weten |
|---|---|
| PDF | De beste keuze: de tekst wordt direct gelezen |
| JPG, PNG, gescande PDF | Gelezen met tekstherkenning. De afbeelding moet scherp en recht zijn |

| Bestanden die de app maakt | Formaten |
|---|---|
| Verzekeringsdossier | PDF, met of zonder wachtwoord |
| Defectdossier | PDF |
| Uitgaven | CSV of Excel, met of zonder wachtwoord |
| Volledige back-up | ZIP, versleuteld |

## Problemen oplossen

| Probleem | Oplossing |
|---|---|
| Een factuur is slecht gelezen | Verbeter hem op zijn pagina voordat je bevestigt. Een scherpe PDF van de winkel werkt beter dan een foto |
| De app zegt dat een factuur al geïmporteerd is | Er is niets dubbel gemaakt: de aankoop staat al in de app |
| Ik ben mijn wachtwoord vergeten | Gebruik op het vergrendelscherm je herstelsleutel |
| De wekelijkse back-up is te laat | Sluit de gekozen schijf aan en laat de app even open |
| Geen herinnering op Windows | Controleer of PurchaseKeeper is toegestaan in Instellingen, "Apps", "Opstarten" |
| Geen herinnering op een Mac | Controleer of PurchaseKeeper is toegestaan in Systeeminstellingen, "Algemeen", "Inloggen" |
| De app vindt geen update | Controleer je internetverbinding, of kijk op de [releasepagina](https://github.com/TGGSIO/PurchaseKeeper/releases/latest) |

Blijft het probleem, [meld het dan](#een-probleem-melden).

## Privacy en veiligheid

PurchaseKeeper verzamelt niets: geen account, geen statistieken, geen reclame. Je aankopen, facturen en foto's worden nooit verstuurd. De app maakt alleen verbinding met deze diensten:

| Dienst | Waarom | Wanneer |
|---|---|---|
| GitHub | Om updates te zoeken. Net als elke website ziet hij je IP-adres | Bij elke start van de app, kan uit |
| Ollama | Om een merk of categorie voor te stellen, op je eigen computer | Alleen als je het hebt geïnstalleerd |

- De database, facturen, foto's en back-ups zijn versleuteld (AES-256-GCM). De sleutel is beschermd met je wachtwoord (Argon2id).
- Het wachtwoord wordt nergens opgeschreven.
- Als je de herinnering aanzet, worden de einddatums van je garanties onversleuteld bewaard in `config.json`, zonder namen of prijzen: de melding verschijnt voordat je je wachtwoord typt. PurchaseKeeper wordt dan ook toegevoegd aan de programma's die met je computer starten.
- Het foutenlogboek bevat alleen het soort fout en de plaats in het programma, nooit je gegevens.
- PDF-, CSV- en Excel-bestanden kunnen gelezen worden door iedereen die ze heeft, tenzij je er een wachtwoord op zet.

De versleuteling is niet door een onafhankelijke deskundige gecontroleerd.

### Waar alles wordt opgeslagen

- **Windows**: `%LOCALAPPDATA%\PurchaseKeeper`. Heb je versie 3.1 of ouder gebruikt, dan blijven je gegevens in `%LOCALAPPDATA%\InventaireDepenses`.
- **Mac**: `~/Library/Application Support/PurchaseKeeper`

Je kunt een andere map kiezen in **Instellingen**.

| Onderdeel | Inhoud |
|---|---|
| `inventaire.db` | Aankopen, garanties, uitgaven |
| `securite.json` | Wat nodig is om je gegevens met je wachtwoord te openen. Niet verwijderen |
| `factures`, `photos`, `pieces` | Je bestanden, versleuteld |
| `sauvegardes` | De database bij elk van de laatste 14 keer starten |

## Vragen

<details>
<summary>Is het echt gratis?</summary>

Ja. Er is geen reclame en niets te koop.

Donaties zijn vrijwillig en ontgrendelen niets.

</details>

<details>
<summary>Kan hij facturen lezen die niet in het Frans zijn?</summary>

Hij is gemaakt voor Franse facturen, in euro's. Andere kunnen slecht gelezen worden: controleer ze voordat je bevestigt.

</details>

<details>
<summary>Waarom geeft mijn antivirus of Windows een waarschuwing?</summary>

Omdat de app niet ondertekend is en nog weinig mensen hem hebben gedownload. Je kunt hier alle code lezen, de app zelf bouwen, of de vingerafdruk van je bestand vergelijken met die op de releasepagina.

</details>

<details>
<summary>Is er een versie voor Android, iPhone of Linux?</summary>

Nee, alleen voor Windows en Mac.

</details>

<details>
<summary>Kan ik hem op twee computers gebruiken?</summary>

Ja, maar ze delen hun gegevens niet. Om alles te verplaatsen maak je op de ene een volledige back-up en zet je die op de andere terug.

</details>

<details>
<summary>Kan ik de taal later wijzigen?</summary>

Ja. Klik linksonder in het venster op de twee letters. De app opent opnieuw in de nieuwe taal.

</details>

## Voor ontwikkelaars

De app is geschreven in Python. Het venster is gemaakt met [Qt for Python](https://www.qt.io/qt-for-python).

```mermaid
flowchart LR
  I["Factuur<br>PDF, JPG, PNG"] --> L["De tekst lezen"]
  L --> C["Controles"]
  C -->|"alles klopt"| A["Aankoop en garantie"]
  C -->|"twijfel"| V["Te controleren"]
  V -->|"verbeterd"| A
  A --> D["Versleutelde database"]
```

### Starten vanuit de broncode

Je hebt Python 3.14 nodig, de versie waarmee de app is gebouwd.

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

Om hem te proberen met voorbeeldgegevens:

```powershell
# Windows
$env:INVENTAIRE_DOSSIER = "$env:TEMP\inventaire_essai"
.venv\Scripts\python main.py --demo
```

```bash
# Mac
INVENTAIRE_DOSSIER=/tmp/inventaire_essai .venv/bin/python main.py --demo
```

### De app bouwen

| Opdracht | Resultaat |
|---|---|
| `.venv\Scripts\python construire.py` | Voert de tests uit, bouwt de `.exe`, probeert hem en zet hem in `dist\` |
| `bash construire_mac.sh` | De Mac-app en het `.dmg`-bestand, op een Mac |
| `.venv\Scripts\python outils\creer_factures_exemple.py` | Maakt verzonnen facturen om te proberen |

### Tests

`lancer_tests.bat` voert meer dan 700 tests uit: facturen lezen, garanties, versleuteling, back-ups, PDF-bestanden, talen en interface. Ze gebruiken tijdelijke mappen, dus je eigen gegevens blijven onaangeroerd.

De Mac-versie wordt gebouwd en getest op de Macs van GitHub, door `.github/workflows/mac.yml`.

### Indeling van het project

```
main.py                    startpunt
construire.py              bouwt de .exe
construire_mac.sh          bouwt de Mac-app
inventaire/                database, regels, beveiliging, back-ups
inventaire/factures/       facturen lezen en controleren
inventaire/langues/        vertalingen
inventaire/ia/             lokale AI, niet verplicht
inventaire/ui/             de interface
inventaire/simulateurs/    nepdiensten en nepfacturen voor de tests
ressources/                pictogram, lettertype, afbeeldingen, gegevens voor tekstherkenning
tests/                     automatische tests
```

De code en het commentaar zijn in het Frans. Een paar onderdelen, zoals het volgen van pakketten, zijn niet meer zichtbaar in de app.

### Een taal toevoegen

1. Kopieer `inventaire/langues/es.py` en vertaal de teksten.
2. Voeg de taal toe aan `LANGUES`, `_WINDOWS` en `_embarquer` in `inventaire/langues/__init__.py`.
3. Voer `python -m pytest tests/test_langues.py` uit: dat wijst ontbrekende teksten aan.

## Een probleem melden

Open een [issue](https://github.com/TGGSIO/PurchaseKeeper/issues) en vermeld:

- je versie van PurchaseKeeper en van Windows of macOS;
- wat je deed en wat er gebeurde.

Plaats nooit een echte factuur, je wachtwoord of je herstelsleutel.

Verbeteringen van de vertalingen zijn ook welkom: ze zijn nog niet nagelezen door moedertaalsprekers.

## Het project steunen

PurchaseKeeper is gratis, of je nu doneert of niet. Heb je er iets aan, dan kun je de ontwikkeling steunen:

- [GitHub Sponsors](https://github.com/sponsors/TGGSIO): met een GitHub-account
- [Ko-fi](https://ko-fi.com/tggsio): zonder account

## Dankwoord

| Project | Rol | Licentie |
|---|---|---|
| [Qt for Python](https://www.qt.io/qt-for-python) | Het venster | LGPL |
| [PyMuPDF](https://github.com/pymupdf/PyMuPDF) | PDF-bestanden lezen | AGPL |
| [Tesseract](https://github.com/tesseract-ocr/tesseract), [tesserocr](https://github.com/sirfz/tesserocr) | Tekstherkenning | Apache 2.0, MIT |
| [cryptography](https://cryptography.io) | Versleuteling | Apache 2.0, BSD |
| [openpyxl](https://openpyxl.readthedocs.io) | Excel-bestanden | MIT |
| [Inter](https://rsms.me/inter/) | Lettertype | OFL |

## Licentie en juridische informatie

De code valt onder de [MIT-licentie](../LICENSE). De app om te downloaden bevat ook PyMuPDF, dat onder de AGPL valt: verspreid je de app, of een aangepaste versie, dan moet je ook de volledige broncode beschikbaar maken.

Garantiedatums zijn herinneringen, geen juridisch advies. PurchaseKeeper is niet verbonden met de winkels en merken die hier genoemd worden. De aankopen en facturen in de afbeeldingen zijn verzonnen voorbeelden.
