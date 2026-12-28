<p align="center"><img src="logo.png" width="120" alt=""></p>

<h1 align="center">PurchaseKeeper</h1>

<p align="center">Ziehen Sie eine Rechnung hinein: Die App ordnet Kauf, Preis und Garantie ein.<br>Eine kostenlose App für Windows und Mac. Ohne Konto, Ihre Daten bleiben auf Ihrem Computer.</p>

<p align="center">
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="images/de/button-windows.svg" height="46" alt="Für Windows laden"></a>
  &nbsp;
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="images/de/button-mac.svg" height="46" alt="Für Mac laden"></a>
</p>

<p align="center">
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="https://img.shields.io/github/v/release/TGGSIO/PurchaseKeeper?color=0071e3&amp;style=flat-square&amp;labelColor=3a3a3c&amp;label=version" alt="Version"></a>
  <a href="../LICENSE"><img src="https://img.shields.io/badge/_-MIT-0071e3?color=0071e3&amp;style=flat-square&amp;labelColor=3a3a3c&amp;label=license" alt="MIT"></a>
</p>

<p align="center"><a href="../README.md">English</a> · <a href="README.fr.md">Français</a> · <a href="README.es.md">Español</a> · <b>Deutsch</b> · <a href="README.it.md">Italiano</a></p>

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
- [Probleme lösen](#probleme-lösen)
- [Datenschutz und Sicherheit](#datenschutz-und-sicherheit)
- [Fragen](#fragen)
- [Für Entwickler](#für-entwickler)
- [Ein Problem melden](#ein-problem-melden)
- [Danksagung](#danksagung)
- [Lizenz und Hinweise](#lizenz-und-hinweise)

## Überblick

PurchaseKeeper merkt sich, was Sie kaufen: den Gegenstand, die Rechnung, die Fotos, die Garantie und den Preis. Sie ziehen eine Rechnung ins Fenster, die App liest sie und legt den Kauf an.

- **Automatisch**: Händler, Datum, Artikel, Preise und Bestellnummer werden aus der Rechnung gelesen und auf den Cent geprüft.
- **Vorsichtig**: Wenn etwas nicht stimmt, wird nichts gespeichert. Die App zeigt, was zu prüfen ist.
- **Privat**: Alles bleibt auf Ihrem Computer, mit Ihrem Passwort verschlüsselt.
- **Kostenlos und offen**: keine Werbung, kein Konto, keine Bezahlversion. Der ganze Code ist hier.

### Neu in Version 3.5

- Eine **Versicherungsmappe**: ein einziges PDF mit allem, was Sie haben, mit Preisen, Fotos, Seriennummern und Originalrechnungen. Alle Gegenstände oder nur einige, auf Wunsch mit Passwort.
- Eine **Schadensmappe**: Nachricht an den Händler, Foto und Rechnung in einem einzigen PDF, fertig zum Versenden.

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
| Sprachen | Deutsch, Englisch, Französisch, Spanisch und Italienisch |
| Updates | Werden beim Start angekündigt |

## Installieren

| Computer | Datei | Voraussetzung |
|---|---|---|
| Windows | `PurchaseKeeper.exe` | Windows 10 oder 11 (64 Bit) |
| Mac mit Apple-Chip (M1 oder neuer) | `PurchaseKeeper_v3.5.0_Mac_Apple.dmg` | macOS 15 oder neuer |
| Mac mit Intel-Prozessor | `PurchaseKeeper_v3.5.0_Mac_Intel.dmg` | macOS 15 oder neuer |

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

### Die geladene Datei prüfen

Der SHA-256-Fingerabdruck jeder Datei steht auf der Seite ihrer Version. So vergleichen Sie ihn mit Ihrem:

```powershell
Get-FileHash .\PurchaseKeeper.exe
```

```bash
shasum -a 256 PurchaseKeeper_v3.5.0_Mac_Apple.dmg
```

### Aktualisieren

Die App sucht bei jedem Start nach einer neuen Version. Wenn Sie auf **Später** klicken, erwähnt sie diese Version eine Woche lang nicht mehr. Unter Windows klicken Sie auf **Installieren**: Die App schließt sich, aktualisiert sich und öffnet sich wieder. Auf dem Mac öffnet sie die Download-Seite: Ziehen Sie die neue App in „Programme“. Ihre Daten ändern sich nicht.

Die Versionen bis 3.1 und die allererste 3.2.0 können das nicht: Ersetzen Sie die Datei einmal selbst durch die neue.

### Deinstallieren

- **Windows**: Löschen Sie `PurchaseKeeper.exe`.
- **Mac**: Ziehen Sie PurchaseKeeper aus „Programme“ in den Papierkorb.

Ihre Daten bleiben in ihrem Ordner: siehe [Wo liegen meine Daten](#wo-liegen-meine-daten).

## Anleitung

### Eine Rechnung hinzufügen

Ziehen Sie eine oder mehrere Dateien ins Fenster, fügen Sie sie ein (Strg+V, auf dem Mac Cmd+V) oder klicken Sie auf **Rechnung hinzufügen**.

- **Alles stimmt**: Der Kauf wird angelegt. Sie können ihn ansehen, korrigieren oder rückgängig machen.
- **Etwas stimmt nicht**: Die Rechnung kommt zu **Zu prüfen**, und ihre Seite zeigt die zu prüfenden Felder neben dem Dokument.

<p align="center"><img src="images/de/verification.webp" width="760" alt="Eine zweifelhafte Rechnung: Die falsche Summe wird orange umrandet, dann korrigiert und gespeichert"></p>

### Einen Kauf finden

**Käufe** zeigt alles. Suchen Sie nach Name, Händler oder Seriennummer, filtern Sie nach Kategorie, Händler oder Jahr, und wählen Sie Liste oder Kacheln. Klicken Sie auf einen Kauf, um ihn zu öffnen: Details, Garantie und Notizen, Fotos und Rechnungen.

<p align="center"><img src="images/de/recherche.webp" width="760" alt="Suche nach einem Kauf, dann Wechsel zu Kacheln"></p>

### Garantien und Reparaturen verfolgen

**Garantien** zeigt, wie lange jeder Gegenstand noch abgedeckt ist: 2 Jahre bei Neuware, 1 Jahr bei Gebrauchtem, ab der Lieferung, oder länger, wenn der Händler mehr gibt. Wenn etwas kaputtgeht, legen Sie unter **Reparaturen** einen Vorgang an.

Unter **Einstellungen** zeigt **Vor dem Ende erinnern** 1 Woche, 1 Monat oder 3 Monate vorher eine Benachrichtigung, wenn Sie sich am Computer anmelden, auch wenn die App geschlossen ist. Das ist aus, bis Sie eine Frist wählen.

<p align="center"><img src="images/de/garanties.webp" width="760" alt="Die Garantien nach Enddatum sortiert, dann die Reparaturen"></p>

### Ausgaben ansehen

**Ausgaben** zeigt jeden Monat und jede Kategorie. **Exportieren** erstellt eine CSV- oder Excel-Datei.

<p align="center"><img src="images/de/depenses.webp" width="760" alt="Die Ausgaben nach Monat und Kategorie, dann das Exportmenü"></p>

### Sprache oder Design wechseln

Beide Schaltflächen sind unten links im Fenster. Die App öffnet sich in der gewählten Sprache neu. Ihre Käufe werden nicht übersetzt.

<p align="center"><img src="images/de/reglages.webp" width="760" alt="Die Schaltfläche für das Design, dann die für die Sprache, unten links"></p>

### Daten sichern

Unter **Einstellungen** macht **Kopie auf anderem Laufwerk** jede Woche eine vollständige Sicherung in den gewählten Ordner, wenn die App offen und das Laufwerk angeschlossen ist. Die letzten 8 bleiben erhalten. **Vollständige Sicherung** erstellt eine einzige Datei mit allem. **Sicherung wiederherstellen** spielt sie zurück: Sie brauchen das Passwort, das Sie bei der Sicherung hatten, oder deren Notfallschlüssel.

Eine unter Windows erstellte Sicherung lässt sich auf einem Mac wiederherstellen, und umgekehrt.

### Lokale KI (optional)

Mit [Ollama](https://ollama.com) auf Ihrem Computer kann die App auch Marke, Modell und Kategorie eines Gegenstands vorschlagen. Installieren Sie es und führen Sie `ollama pull gemma3:4b` aus. Vorschläge bleiben als vermutet markiert, bis Sie sie bestätigen. Ohne Ollama funktioniert alles andere genauso.

## Einstellungen

| Einstellung | Wirkung |
|---|---|
| **Design** | Hell, dunkel oder wie Ihr Computer |
| **Sprache** | Die App öffnet sich in der gewählten Sprache neu |
| **Vor dem Ende erinnern** | Benachrichtigung 1 Woche, 1 Monat oder 3 Monate vor dem Ende einer Garantie |
| **Käufe automatisch anlegen** | Ausgeschaltet prüfen Sie jede Rechnung selbst |
| **Automatisch sperren nach** | Fragt wieder nach dem Passwort, wenn Sie weg sind |
| **Notfallschlüssel** | Erstellt einen neuen Schlüssel. Der alte funktioniert dann nicht mehr |
| **Datenordner** | Verschiebt Ihre Daten in einen anderen Ordner |
| **Kopie auf anderem Laufwerk** | Jede Woche eine vollständige Sicherung |
| **Updates** | Sucht eine neue Version oder schaltet die Suche aus |

## Probleme lösen

| Problem | Was tun |
|---|---|
| Eine Rechnung wird schlecht gelesen | Korrigieren Sie sie auf ihrer Seite, bevor Sie bestätigen. Ein scharfes PDF vom Händler ist besser als ein Foto |
| Die Rechnung wurde schon importiert | Sie ist bereits in der App: Nichts wurde doppelt angelegt |
| Passwort vergessen | Benutzen Sie auf dem Sperrbildschirm Ihren Notfallschlüssel |
| Die wöchentliche Sicherung ist überfällig | Schließen Sie das gewählte Laufwerk an und lassen Sie die App kurz offen |
| Keine Erinnerung unter Windows | Prüfen Sie, ob PurchaseKeeper unter Einstellungen, „Apps“, „Autostart“ erlaubt ist |
| Keine Erinnerung auf dem Mac | Prüfen Sie, ob PurchaseKeeper unter Systemeinstellungen, „Allgemein“, „Anmeldeobjekte“ erlaubt ist |
| Die App findet kein Update | Prüfen Sie Ihre Verbindung oder sehen Sie auf der [Versionsseite](https://github.com/TGGSIO/PurchaseKeeper/releases/latest) nach |

## Datenschutz und Sicherheit

- Ihre Käufe, Rechnungen und Fotos werden nie verschickt, und die App sammelt nichts.
- Sie geht nur für eines ins Internet: um GitHub nach der neuesten Version zu fragen und sie zu laden, wenn Sie zustimmen. Wie jede Website sieht GitHub dann Ihre IP-Adresse. Sie können das unter **Einstellungen** ausschalten.
- Sie kann auch mit Ollama auf Ihrem eigenen Computer sprechen, wenn Sie es installiert haben.
- Datenbank, Rechnungen, Fotos und Sicherungen sind verschlüsselt (AES-256-GCM). Der Schlüssel ist durch Ihr Passwort geschützt (Argon2id).
- Das Passwort steht nirgends.
- Wenn Sie die Erinnerung einschalten, stehen die Enddaten Ihrer Garantien unverschlüsselt in `config.json`, ohne Namen und Preise: Die Benachrichtigung erscheint, bevor Sie Ihr Passwort eingeben. PurchaseKeeper kommt dann auch zu den Programmen, die mit dem Computer starten.
- Das Fehlerprotokoll enthält nur die Art des Fehlers und die Stelle im Programm, nie Ihre Daten.
- CSV- und Excel-Exporte kann jeder lesen, der die Datei hat, außer Sie geben ihnen ein Passwort.

Die Verschlüsselung wurde nicht von einer unabhängigen Fachperson geprüft.

### Wo liegen meine Daten

- **Windows**: `%LOCALAPPDATA%\PurchaseKeeper`. Wenn Sie Version 3.1 oder älter benutzt haben, bleiben Ihre Daten in `%LOCALAPPDATA%\InventaireDepenses`.
- **Mac**: `~/Library/Application Support/PurchaseKeeper`.

Unter **Einstellungen** können Sie einen anderen Ordner wählen.

| Element | Inhalt |
|---|---|
| `inventaire.db` | Käufe, Garantien, Ausgaben |
| `securite.json` | Was nötig ist, um Ihre Daten mit Ihrem Passwort zu öffnen. Nicht löschen |
| `factures`, `photos`, `pieces` | Ihre Dateien, verschlüsselt |
| `sauvegardes` | Die Datenbank bei jedem der letzten 14 Starts |

## Fragen

**Welche Sprachen spricht sie?** Deutsch, Englisch, Französisch, Spanisch und Italienisch. Sie startet in der Sprache Ihres Computers, oder auf Englisch, wenn sie diese nicht kennt.

**Liest sie Rechnungen, die nicht französisch sind?** Sie ist für französische Rechnungen in Euro gemacht. Andere können schlecht gelesen werden: Prüfen Sie sie, bevor Sie bestätigen.

**Läuft sie unter Linux oder auf dem Handy?** Nein, nur unter Windows und auf dem Mac.

**Ist sie wirklich kostenlos?** Ja. Es gibt keine Werbung und nichts zu kaufen.

**Kann ich sie auf zwei Computern benutzen?** Ja, aber sie teilen ihre Daten nicht. Um alles umzuziehen, machen Sie auf dem einen eine vollständige Sicherung und stellen Sie sie auf dem anderen wieder her.

## Für Entwickler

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

### Bauen und testen

| Befehl | Ergebnis |
|---|---|
| `lancer_tests.bat` | Startet 525 Tests in temporären Ordnern |
| `.venv\Scripts\python construire.py` | Startet die Tests, baut die `.exe`, probiert sie aus und legt sie in `dist\` |
| `bash construire_mac.sh` | Auf einem Mac: baut die App und ihr `.dmg` in `dist/` |
| `bash outils/essai_mac.sh captures` | Auf einem Mac: installiert das `.dmg` in einem eigenen Ordner und probiert die App aus |
| `.venv\Scripts\python outils\creer_factures_exemple.py` | Erstellt erfundene Rechnungen zum Ausprobieren |

### Aufbau des Projekts

```
main.py                    Einstiegspunkt
construire.py              baut die .exe
construire_mac.sh          baut die Mac-App
inventaire/                Datenbank, Regeln, Sicherheit, Sicherungen
inventaire/factures/       Rechnungen lesen und prüfen
inventaire/langues/        die Texte in 4 Sprachen, mit den französischen im Code verknüpft
inventaire/ia/             optionale lokale KI
inventaire/ui/             die Oberfläche
inventaire/simulateurs/    falsche Dienste und Rechnungen für die Tests
ressources/                Symbol, Schrift, Bilder, Daten der Texterkennung
tests/                     automatische Tests
```

Der Code und seine Kommentare sind auf Französisch. Einige Teile, etwa die Paketverfolgung, werden in der App nicht mehr angezeigt.

## Ein Problem melden

Öffnen Sie ein [Ticket](https://github.com/TGGSIO/PurchaseKeeper/issues) mit Ihrer Version der App und von Windows oder macOS und mit dem, was Sie getan haben. Veröffentlichen Sie nie eine echte Rechnung, Ihr Passwort oder Ihren Notfallschlüssel.

## Danksagung

| Projekt | Aufgabe | Lizenz |
|---|---|---|
| [Qt for Python](https://www.qt.io/qt-for-python) | Das Fenster | LGPL |
| [PyMuPDF](https://github.com/pymupdf/PyMuPDF) | PDF-Dateien lesen | AGPL |
| [Tesseract](https://github.com/tesseract-ocr/tesseract), [tesserocr](https://github.com/sirfz/tesserocr) | Texterkennung | Apache 2.0, MIT |
| [cryptography](https://cryptography.io) | Verschlüsselung | Apache 2.0 oder BSD |
| [openpyxl](https://openpyxl.readthedocs.io) | Excel-Dateien | MIT |
| [Inter](https://rsms.me/inter/) | Schrift | OFL |

## Lizenz und Hinweise

Der Code steht unter der [MIT-Lizenz](../LICENSE). Die App zum Herunterladen enthält auch PyMuPDF unter der AGPL: Wenn Sie die App oder eine geänderte Version weitergeben, müssen Sie auch ihren vollständigen Quellcode bereitstellen.

Garantiedaten sind Erinnerungen, keine Rechtsberatung. Die App steht in keiner Verbindung zu den hier genannten Händlern und Marken. Die Käufe und Rechnungen auf den Bildern sind erfundene Beispiele.
