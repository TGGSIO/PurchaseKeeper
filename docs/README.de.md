<p align="center"><img src="logo.png" width="120" alt=""></p>

<h1 align="center">PurchaseKeeper</h1>

<p align="center">Ziehen Sie eine Rechnung hinein: Die App ordnet Kauf, Preis und Garantie ein.<br>Eine kostenlose App für Windows und Mac. Ohne Werbung, ohne Konto.</p>

<p align="center">
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="images/de/button-windows.svg" height="46" alt="Für Windows laden"></a>
  &nbsp;
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="images/de/button-mac.svg" height="46" alt="Für Mac laden"></a>
</p>

<p align="center"><a href="https://github.com/TGGSIO/PurchaseKeeper/releases/tag/v3.6.0-rust-beta">Rust-Version für Windows (Beta)</a></p>

<p align="center">
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="https://img.shields.io/github/v/release/TGGSIO/PurchaseKeeper?color=0071e3&amp;style=flat-square&amp;labelColor=3a3a3c&amp;label=version" alt="Version"></a>
  <a href="../LICENSE"><img src="https://img.shields.io/badge/_-MIT-0071e3?color=0071e3&amp;style=flat-square&amp;labelColor=3a3a3c&amp;label=license" alt="Lizenz MIT"></a>
</p>

<p align="center"><a href="../README.md">English</a> · <a href="README.fr.md">Français</a> · <a href="README.es.md">Español</a> · <b>Deutsch</b> · <a href="README.it.md">Italiano</a> · <a href="README.pt.md">Português</a> · <a href="README.nl.md">Nederlands</a> · <a href="README.pl.md">Polski</a> · <a href="README.tr.md">Türkçe</a> · <a href="README.ru.md">Русский</a> · <a href="README.uk.md">Українська</a> · <a href="README.ar.md">العربية</a>‎ · <a href="README.fa.md">فارسی</a>‎ · <a href="README.ur.md">اردو</a>‎ · <a href="README.hi.md">हिन्दी</a> · <a href="README.bn.md">বাংলা</a> · <a href="README.ta.md">தமிழ்</a> · <a href="README.zh.md">简体中文</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.vi.md">Tiếng Việt</a> · <a href="README.th.md">ไทย</a> · <a href="README.id.md">Bahasa Indonesia</a> · <a href="README.tl.md">Filipino</a> · <a href="README.sw.md">Kiswahili</a></p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/de/demo-sombre.webp">
    <img src="images/de/demo.webp" width="820" alt="Eine Rechnung wird ins Fenster gezogen: Der Kauf wird mit Preis und Garantie angelegt">
  </picture>
</p>

## Inhalt

- [Überblick](#überblick)
- [Funktionen](#funktionen)
- [Installieren](#installieren)
- [Anleitung](#anleitung)
- [Einstellungen](#einstellungen)
- [Formate](#formate)
- [Probleme lösen](#probleme-lösen)
- [Datenschutz und Sicherheit](#datenschutz-und-sicherheit)
- [Fragen](#fragen)
- [Für Entwickler](#für-entwickler)
- [Ein Problem melden](#ein-problem-melden)
- [Das Projekt unterstützen](#das-projekt-unterstützen)
- [Danksagung](#danksagung)
- [Lizenz und Hinweise](#lizenz-und-hinweise)

## Überblick

PurchaseKeeper merkt sich, was Sie kaufen: den Gegenstand, seine Rechnung, seine Fotos, seine Garantie und seinen Preis. Sie ziehen eine Rechnung auf das Fenster, die App liest sie und legt den Kauf an. Alles geschieht in einem einzigen Fenster, und sonst muss nichts installiert werden.

- **Automatisch**: Händler, Datum, Artikel, Preise und Bestellnummer werden aus der Rechnung gelesen und auf den Cent geprüft.
- **Vorsichtig**: Wenn etwas nicht stimmt, wird nichts gespeichert. Die App zeigt, was zu prüfen ist.
- **Privat**: Alles bleibt auf Ihrem Computer, mit Ihrem Passwort verschlüsselt.
- **Kostenlos und offen**: keine Werbung, kein Konto, keine Bezahlversion. Der ganze Code ist hier.
- **25 Sprachen**: von Deutsch und Englisch bis Arabisch, Hindi, Chinesisch und Japanisch. Die ganze Liste steht oben auf dieser Seite.

### Neu in Version 3.6

- Die App gibt es in **25 Sprachen**.
- Auf Arabisch, Persisch und Urdu liest sich das ganze Fenster von rechts nach links.
- In den PDF-Dateien heben sich Titel und Beträge besser ab.

Die Änderungen jeder Version stehen auf der [Versionsseite](https://github.com/TGGSIO/PurchaseKeeper/releases/latest).

## Funktionen

| Rechnungen | |
|---|---|
| Dateien | PDF, JPG und PNG, auch Fotos und Bildschirmfotos (die Texterkennung arbeitet offline) |
| Mehrere Artikel | Ein Kauf pro Artikel, Versand und Nachlass werden verteilt |
| Mehrere Rechnungen | Eine Datei mit mehreren Rechnungen wird aufgeteilt |
| Prüfungen | Summe, Datum, Duplikate. Ein zweifelhafter Wert wird orange umrandet |
| Online-Bestellungen | Ein Bildschirmfoto einer AliExpress-Bestellung genügt, wenn es keine echte Rechnung gibt |

| Käufe und Garantien | |
|---|---|
| Käufe | Suche, Filter, Liste oder Kacheln, Fotos, Seriennummern |
| Garantien | Enddatum jedes Gegenstands. Bald endende stehen auf der Startseite |
| Erinnerung | Eine Benachrichtigung vor dem Ende einer Garantie, auch wenn die App geschlossen ist |
| Reparaturen | Ein Vorgang pro Defekt, mit Verlauf und Dokumenten |
| Schadensmappe | Nachricht an den Händler, Foto und Rechnung in einem einzigen PDF |
| Versicherungsmappe | Ein einziges PDF mit Gegenständen, Preisen, Fotos, Seriennummern und Originalrechnungen. Passwort optional |
| Ausgaben | Nach Monat und Kategorie, im Vergleich zum Vorjahr, als CSV oder Excel exportierbar |

| Die App | |
|---|---|
| Sicherheit | Passwort, Verschlüsselung, Notfallschlüssel |
| Sicherung | Automatisch bei jedem Start, wöchentlich auf ein anderes Laufwerk oder vollständig in einer Datei |
| Darstellung | Hell, dunkel oder wie Ihr Computer |
| Sprachen | 25, jederzeit umstellbar |
| Updates | Werden beim Start angekündigt |

## Installieren

| Computer | Datei | Voraussetzung |
|---|---|---|
| Windows | `PurchaseKeeper.exe` | Windows 10 oder 11 (64 Bit) |
| Mac mit Apple-Chip (M1 oder neuer) | `PurchaseKeeper_v3.6.0_Mac_Apple.dmg` | macOS 15 oder neuer |
| Mac mit Intel-Prozessor | `PurchaseKeeper_v3.6.0_Mac_Intel.dmg` | macOS 15 oder neuer |

Alle Dateien stehen auf der [Versionsseite](https://github.com/TGGSIO/PurchaseKeeper/releases/latest).

### Windows

1. Laden Sie die Datei herunter, legen Sie sie in einen Ordner Ihrer Wahl und öffnen Sie sie. Es gibt nichts zu installieren.
2. Wählen Sie ein Passwort und schreiben Sie den Notfallschlüssel auf.

> **„Der Computer wurde durch Windows geschützt“?** Das ist normal: Die App ist nicht signiert, weil ein Zertifikat jedes Jahr Geld kostet. Klicken Sie auf „Weitere Informationen“, dann auf „Trotzdem ausführen“.

### Mac

1. Sehen Sie nach, welchen Mac Sie haben: Apple-Menü, „Über diesen Mac“.
2. Laden Sie die passende Datei herunter und öffnen Sie sie.
3. Ziehen Sie PurchaseKeeper in „Programme“ und öffnen Sie es dort.
4. macOS blockiert die App beim ersten Mal, weil sie nicht von Apple signiert ist. Öffnen Sie die Systemeinstellungen, „Datenschutz & Sicherheit“, scrollen Sie nach unten und klicken Sie auf „Dennoch öffnen“.
5. Wählen Sie ein Passwort und schreiben Sie den Notfallschlüssel auf.

> **Bewahren Sie Ihren Notfallschlüssel auf.** Ohne Passwort und ohne diesen Schlüssel kann niemand Ihre Daten öffnen, auch nicht der Autor der App.

Die App startet in der Sprache Ihres Computers. Zum Ändern klicken Sie unten links auf die zwei Buchstaben und wählen Ihre Sprache.

### Die geladene Datei prüfen

Der SHA-256-Fingerabdruck jeder Datei steht auf der Seite ihrer Version. So vergleichen Sie ihn mit Ihrem:

```powershell
Get-FileHash .\PurchaseKeeper.exe
```

```bash
shasum -a 256 PurchaseKeeper_v3.6.0_Mac_Apple.dmg
```

### Aktualisieren

Die App sucht bei jedem Start nach einer neuen Version. Wenn Sie auf **Später** klicken, erwähnt sie diese Version eine Woche lang nicht mehr. Unter Windows klicken Sie auf **Installieren**: Die App schließt sich, aktualisiert sich und öffnet sich wieder. Auf dem Mac öffnet sie die Download-Seite: Ziehen Sie die neue App in „Programme“. Ihre Daten ändern sich nicht.

Die Versionen bis 3.1 und die allererste 3.2.0 können das nicht: Ersetzen Sie die Datei einmal selbst durch die neue.

### Deinstallieren

- **Windows**: Löschen Sie `PurchaseKeeper.exe`.
- **Mac**: Ziehen Sie PurchaseKeeper aus „Programme“ in den Papierkorb.

Ihre Daten bleiben auf Ihrem Computer: Um sie zu löschen, löschen Sie den Ordner, der unter [Wo liegen meine Daten](#wo-liegen-meine-daten) steht.

## Anleitung

### Eine Rechnung hinzufügen

1. Ziehen Sie eine oder mehrere Dateien ins Fenster, fügen Sie sie ein (Strg+V, auf dem Mac Cmd+V) oder klicken Sie auf **Rechnung hinzufügen**.
2. **Alles stimmt**: Der Kauf wird angelegt. Sie können ihn ansehen, korrigieren oder rückgängig machen.
3. **Etwas stimmt nicht**: Die Rechnung kommt zu **Zu prüfen**, und ihre Seite zeigt die zu prüfenden Felder neben dem Dokument.

<p align="center"><img src="images/de/verification.webp" width="760" alt="Eine zweifelhafte Rechnung: Die falsche Summe wird orange umrandet, dann korrigiert und gespeichert"></p>

### Einen Kauf finden

**Käufe** zeigt alles. Suchen Sie nach Name, Händler oder Seriennummer, filtern Sie nach Kategorie, Händler oder Jahr, und wählen Sie Liste oder Kacheln. Klicken Sie auf einen Kauf, um ihn zu öffnen: Details, Garantie und Notizen, Fotos und Rechnungen.

<p align="center"><img src="images/de/recherche.webp" width="760" alt="Suche nach einem Kauf, dann Wechsel zu Kacheln"></p>

### Garantien und Reparaturen verfolgen

**Garantien** zeigt, wie lange jeder Gegenstand noch abgedeckt ist: 2 Jahre bei Neuware, 1 Jahr bei Gebrauchtem, ab der Lieferung, oder länger, wenn der Händler mehr gibt. Wenn etwas kaputtgeht, legen Sie unter **Reparaturen** einen Vorgang an.

Unter **Einstellungen** zeigt **Vor dem Ende erinnern** 1 Woche, 1 Monat oder 3 Monate vorher eine Benachrichtigung, wenn Sie sich am Computer anmelden, auch wenn die App geschlossen ist. Das ist aus, bis Sie eine Frist wählen.

<p align="center"><img src="images/de/garanties.webp" width="760" alt="Die Garantien nach Enddatum sortiert, dann die Reparaturen"></p>

### Wenn es kaputtgeht

1. Öffnen Sie den Kauf und klicken Sie auf **Wenn es kaputtgeht**.
2. Schreiben Sie, was nicht stimmt. Die Nachricht an den Händler ist fertig, mit Daten und Nummern.
3. Klicken Sie auf **Nachricht kopieren** oder auf **PDF-Mappe erstellen…**, um Nachricht, Foto und Rechnung in einem einzigen PDF zu erhalten.

<p align="center"><img src="images/de/panne.webp" width="760" alt="Schreiben, was nicht stimmt, dann das PDF für den Händler erstellen"></p>

### Eine Mappe für die Versicherung vorbereiten

Klicken Sie unter **Käufe** auf **Versicherungsmappe**. Ein einziges PDF enthält alles, was Sie besitzen, mit Preisen, Fotos, Seriennummern und Originalrechnungen. Mit **Auswählen** nehmen Sie nur einzelne Gegenstände auf, zum Beispiel nach einem Diebstahl. Die App zeigt auch, was fehlt, und Sie können ein Passwort hinzufügen.

Bewahren Sie eine Kopie außerhalb Ihrer Wohnung auf.

<p align="center"><img src="images/de/assurance.webp" width="760" alt="Die Versicherungsmappe erstellen, dann öffnet sich das PDF"></p>

### Ausgaben ansehen

**Ausgaben** zeigt jeden Monat und jede Kategorie. **Exportieren** erstellt eine CSV- oder Excel-Datei.

<p align="center"><img src="images/de/depenses.webp" width="760" alt="Die Ausgaben nach Monat und Kategorie, dann das Exportmenü"></p>

### Daten sichern

Unter **Einstellungen** macht **Kopie auf anderem Laufwerk** jede Woche eine vollständige Sicherung in den gewählten Ordner, wenn die App offen und das Laufwerk angeschlossen ist. Die letzten 8 bleiben erhalten. **Vollständige Sicherung** erstellt eine einzige Datei mit allem. **Sicherung wiederherstellen** spielt sie zurück: Sie brauchen das Passwort, das Sie bei der Sicherung hatten, oder deren Notfallschlüssel.

Eine unter Windows erstellte Sicherung lässt sich auf einem Mac wiederherstellen, und umgekehrt.

### Lokale KI (optional)

Mit [Ollama](https://ollama.com) auf Ihrem Computer kann die App auch Marke, Modell und Kategorie eines Gegenstands vorschlagen. Installieren Sie es und führen Sie `ollama pull gemma3:4b` aus. Vorschläge bleiben als vermutet markiert, bis Sie sie bestätigen. Ohne Ollama funktioniert alles andere genauso.

### Tastenkürzel

| Aktion | So geht es |
|---|---|
| Rechnungen hinzufügen | Dateien auf das Fenster ziehen, oder Strg+V (Cmd+V auf einem Mac) |
| Sich in einer Liste oder einem Menü bewegen | Pfeiltasten nach oben und unten |
| Den gewählten Kauf öffnen, oder bestätigen | Enter |
| Ein Feld oder Menü schließen | Esc |
| Ein Dokument vergrößern | Strg (Cmd auf einem Mac) mit dem Mausrad |

## Einstellungen

Die Knöpfe für Design und Sprache sind auch unten links im Fenster. Ihre Käufe werden nicht übersetzt.

<p align="center"><img src="images/de/reglages.webp" width="760" alt="Die Schaltfläche für das Design, dann die für die Sprache, unten links"></p>

| Einstellung | Wirkung | Am Anfang |
|---|---|---|
| **Design** | Hell, dunkel oder wie Ihr Computer | Dunkel |
| **Sprache** | Die App öffnet sich in der gewählten Sprache neu | Die des Computers |
| **Vor dem Ende erinnern** | Benachrichtigung 1 Woche, 1 Monat oder 3 Monate vor dem Ende einer Garantie | Nie |
| **Käufe automatisch anlegen** | Ausgeschaltet prüfen Sie jede Rechnung selbst | Ein |
| **Standard-Zahlungsart** | Wird benutzt, wenn die Rechnung nicht sagt, wie Sie bezahlt haben | Keine |
| **„4er-Pack“ auf der Rechnung** | Ein Eintrag mit der Menge, oder ein Eintrag pro Gegenstand | Ein Eintrag mit der Menge |
| **Automatisch sperren nach** | Fragt wieder nach dem Passwort, wenn Sie weg sind | 15 Minuten |
| **Notfallschlüssel** | Erstellt einen neuen Schlüssel. Der alte funktioniert dann nicht mehr | |
| **Datenordner** | Verschiebt Ihre Daten in einen anderen Ordner | |
| **Kopie auf anderem Laufwerk** | Jede Woche eine vollständige Sicherung | Aus |
| **Käufe importieren** | Fügt Käufe aus einer CSV-Datei hinzu | |
| **Bei jedem Start suchen** | Sucht eine neue Version der App | Ein |

## Formate

| Rechnungen | Gut zu wissen |
|---|---|
| PDF | Die beste Wahl: Der Text wird direkt gelesen |
| JPG, PNG, gescanntes PDF | Wird per Texterkennung gelesen. Das Bild muss scharf und gerade sein |

| Dateien, die die App erstellt | Formate |
|---|---|
| Versicherungsmappe | PDF, mit oder ohne Passwort |
| Schadensmappe | PDF |
| Ausgaben | CSV oder Excel, mit oder ohne Passwort |
| Vollständige Sicherung | ZIP, verschlüsselt |

## Probleme lösen

| Problem | Lösung |
|---|---|
| Eine Rechnung wird schlecht gelesen | Korrigieren Sie sie auf ihrer Seite, bevor Sie bestätigen. Ein scharfes PDF vom Händler ist besser als ein Foto |
| Die App sagt, eine Rechnung sei bereits importiert | Es wurde nichts doppelt angelegt: Der Kauf ist schon in der App |
| Passwort vergessen | Benutzen Sie auf dem Sperrbildschirm Ihren Notfallschlüssel |
| Die wöchentliche Sicherung ist überfällig | Schließen Sie das gewählte Laufwerk an und lassen Sie die App kurz offen |
| Keine Erinnerung unter Windows | Prüfen Sie, ob PurchaseKeeper unter Einstellungen, „Apps“, „Autostart“ erlaubt ist |
| Keine Erinnerung auf dem Mac | Prüfen Sie, ob PurchaseKeeper unter Systemeinstellungen, „Allgemein“, „Anmeldeobjekte“ erlaubt ist |
| Die App findet kein Update | Prüfen Sie Ihre Verbindung oder sehen Sie auf der [Versionsseite](https://github.com/TGGSIO/PurchaseKeeper/releases/latest) nach |

Besteht das Problem weiter, [melden Sie es](#ein-problem-melden).

## Datenschutz und Sicherheit

PurchaseKeeper sammelt nichts: kein Konto, keine Statistik, keine Werbung. Ihre Käufe, Rechnungen und Fotos werden nie verschickt. Die App kontaktiert nur diese Dienste:

| Dienst | Warum | Wann |
|---|---|---|
| GitHub | Um nach Updates zu suchen. Wie jede Website sieht er Ihre IP-Adresse | Bei jedem Öffnen der App, abschaltbar |
| Ollama | Um eine Marke oder Kategorie vorzuschlagen, auf Ihrem eigenen Computer | Nur wenn Sie es installiert haben |

- Datenbank, Rechnungen, Fotos und Sicherungen sind verschlüsselt (AES-256-GCM). Der Schlüssel ist durch Ihr Passwort geschützt (Argon2id).
- Das Passwort steht nirgends.
- Wenn Sie die Erinnerung einschalten, stehen die Enddaten Ihrer Garantien unverschlüsselt in `config.json`, ohne Namen und Preise: Die Benachrichtigung erscheint, bevor Sie Ihr Passwort eingeben. PurchaseKeeper kommt dann auch zu den Programmen, die mit dem Computer starten.
- Das Fehlerprotokoll enthält nur die Art des Fehlers und die Stelle im Programm, nie Ihre Daten.
- PDF-, CSV- und Excel-Dateien kann jeder lesen, der sie hat, außer Sie geben ihnen ein Passwort.

Die Verschlüsselung wurde nicht von einer unabhängigen Fachperson geprüft.

### Wo liegen meine Daten

- **Windows**: `%LOCALAPPDATA%\PurchaseKeeper`. Wenn Sie Version 3.1 oder älter benutzt haben, bleiben Ihre Daten in `%LOCALAPPDATA%\InventaireDepenses`.
- **Mac**: `~/Library/Application Support/PurchaseKeeper`

Unter **Einstellungen** können Sie einen anderen Ordner wählen.

| Element | Inhalt |
|---|---|
| `inventaire.db` | Käufe, Garantien, Ausgaben |
| `securite.json` | Was nötig ist, um Ihre Daten mit Ihrem Passwort zu öffnen. Nicht löschen |
| `factures`, `photos`, `pieces` | Ihre Dateien, verschlüsselt |
| `sauvegardes` | Die Datenbank bei jedem der letzten 14 Starts |

## Fragen

<details>
<summary>Ist sie wirklich kostenlos?</summary>

Ja. Es gibt keine Werbung und nichts zu kaufen.

Spenden sind freiwillig und schalten nichts frei.

</details>

<details>
<summary>Liest sie Rechnungen, die nicht französisch sind?</summary>

Sie ist für französische Rechnungen in Euro gemacht. Andere können schlecht gelesen werden: Prüfen Sie sie, bevor Sie bestätigen.

</details>

<details>
<summary>Warum zeigt mein Virenschutz oder Windows eine Warnung?</summary>

Weil die App nicht signiert ist und sie bisher nur wenige Leute heruntergeladen haben. Sie können hier den gesamten Code lesen, die App selbst bauen oder die Prüfsumme Ihrer Datei mit der auf der Seite der Version vergleichen.

</details>

<details>
<summary>Gibt es eine Version für Android, iPhone oder Linux?</summary>

Nein, nur für Windows und Mac.

</details>

<details>
<summary>Kann ich sie auf zwei Computern benutzen?</summary>

Ja, aber sie teilen ihre Daten nicht. Um alles umzuziehen, machen Sie auf dem einen eine vollständige Sicherung und stellen Sie sie auf dem anderen wieder her.

</details>

<details>
<summary>Kann ich die Sprache später ändern?</summary>

Ja. Klicken Sie unten links im Fenster auf die zwei Buchstaben. Die App öffnet sich wieder in der neuen Sprache.

</details>

## Für Entwickler

Die App ist in Python geschrieben. Ihr Fenster ist mit [Qt for Python](https://www.qt.io/qt-for-python) gemacht.

```mermaid
flowchart LR
  I["Rechnung<br>PDF, JPG, PNG"] --> L["Text lesen"]
  L --> C["Prüfungen"]
  C -->|"alles stimmt"| A["Kauf und Garantie"]
  C -->|"ein Zweifel"| V["Zu prüfen"]
  V -->|"korrigiert"| A
  A --> D["Verschlüsselte Datenbank"]
```

### Aus dem Code starten

Sie brauchen Python 3.14, die Version, mit der die App gebaut wird.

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

Zum Ausprobieren mit Beispieldaten:

```powershell
# Windows
$env:INVENTAIRE_DOSSIER = "$env:TEMP\inventaire_essai"
.venv\Scripts\python main.py --demo
```

```bash
# Mac
INVENTAIRE_DOSSIER=/tmp/inventaire_essai .venv/bin/python main.py --demo
```

### Die App bauen

| Befehl | Ergebnis |
|---|---|
| `.venv\Scripts\python construire.py` | Startet die Tests, baut die `.exe`, probiert sie aus und legt sie in `dist\` |
| `bash construire_mac.sh` | Die Mac-App und ihre Datei `.dmg`, auf einem Mac |
| `.venv\Scripts\python outils\creer_factures_exemple.py` | Erstellt erfundene Rechnungen zum Ausprobieren |

### Tests

`lancer_tests.bat` führt mehr als 700 Tests aus: Rechnungen lesen, Garantien, Verschlüsselung, Sicherungen, PDF-Dateien, Sprachen und Oberfläche. Sie benutzen temporäre Ordner, Ihre Daten bleiben unberührt.

Die Mac-Version wird auf den Macs von GitHub gebaut und getestet, mit `.github/workflows/mac.yml`.

### Aufbau des Projekts

```
main.py                    Einstiegspunkt
construire.py              baut die .exe
construire_mac.sh          baut die Mac-App
inventaire/                Datenbank, Regeln, Sicherheit, Sicherungen
inventaire/factures/       Rechnungen lesen und prüfen
inventaire/langues/        Übersetzungen
inventaire/ia/             lokale KI, optional
inventaire/ui/             die Oberfläche
inventaire/simulateurs/    falsche Dienste und Rechnungen für die Tests
ressources/                Symbol, Schrift, Bilder, Daten für die Texterkennung
tests/                     automatische Tests
```

Der Code und seine Kommentare sind auf Französisch. Einige Teile, etwa die Paketverfolgung, werden in der App nicht mehr angezeigt.

### Eine Sprache hinzufügen

1. Kopieren Sie `inventaire/langues/es.py` und übersetzen Sie die Texte.
2. Fügen Sie die Sprache in `inventaire/langues/__init__.py` zu `LANGUES`, `_WINDOWS` und `_embarquer` hinzu.
3. Führen Sie `python -m pytest tests/test_langues.py` aus: Es nennt fehlende Texte.

## Ein Problem melden

Öffnen Sie ein [Issue](https://github.com/TGGSIO/PurchaseKeeper/issues) und nennen Sie:

- Ihre Version von PurchaseKeeper und von Windows oder macOS;
- was Sie getan haben und was passiert ist.

Veröffentlichen Sie nie eine echte Rechnung, Ihr Passwort oder Ihren Wiederherstellungsschlüssel.

Korrekturen an den Übersetzungen sind ebenfalls willkommen: Sie wurden noch nicht von Muttersprachlern geprüft.

## Das Projekt unterstützen

PurchaseKeeper ist kostenlos, ob Sie spenden oder nicht. Wenn die App Ihnen nützt, können Sie ihre Entwicklung unterstützen:

- [GitHub Sponsors](https://github.com/sponsors/TGGSIO): mit einem GitHub-Konto
- [Ko-fi](https://ko-fi.com/tggsio): ohne Konto

## Danksagung

| Projekt | Aufgabe | Lizenz |
|---|---|---|
| [Qt for Python](https://www.qt.io/qt-for-python) | Das Fenster | LGPL |
| [PyMuPDF](https://github.com/pymupdf/PyMuPDF) | PDF-Dateien lesen | AGPL |
| [Tesseract](https://github.com/tesseract-ocr/tesseract), [tesserocr](https://github.com/sirfz/tesserocr) | Texterkennung | Apache 2.0, MIT |
| [cryptography](https://cryptography.io) | Verschlüsselung | Apache 2.0, BSD |
| [openpyxl](https://openpyxl.readthedocs.io) | Excel-Dateien | MIT |
| [Inter](https://rsms.me/inter/) | Schrift | OFL |

## Lizenz und Hinweise

Der Code steht unter der [MIT-Lizenz](../LICENSE). Die App zum Herunterladen enthält auch PyMuPDF unter der AGPL: Wenn Sie die App oder eine geänderte Version weitergeben, müssen Sie auch ihren vollständigen Quellcode bereitstellen.

Garantiedaten sind Erinnerungen, keine Rechtsberatung. PurchaseKeeper steht in keiner Verbindung zu den hier genannten Händlern und Marken. Die Käufe und Rechnungen in den Bildern sind erfundene Beispiele.
