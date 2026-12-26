<p align="center"><img src="docs/logo.png" width="120" alt=""></p>

<h1 align="center">PurchaseKeeper</h1>

<p align="center">Drop an invoice, and the app files the purchase, its price and its warranty.<br>A free app for Windows. No account, your data stays on your computer. In English and French.</p>

<p align="center">
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="docs/images/bouton-en.svg" height="46" alt="Download for Windows"></a>
</p>

<p align="center">
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="https://img.shields.io/github/v/release/TGGSIO/PurchaseKeeper?color=0071e3&amp;style=flat-square&amp;labelColor=3a3a3c&amp;label=version" alt="version"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/_-MIT-0071e3?color=0071e3&amp;style=flat-square&amp;labelColor=3a3a3c&amp;label=license" alt="license MIT"></a>
</p>

<p align="center"><b>English</b> · <a href="docs/README.fr.md">Français</a></p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/en/accueil-sombre.webp">
    <img src="docs/images/en/accueil-clair.webp" width="860" alt="The home page: warranties ending soon and latest purchases">
  </picture>
</p>

## Contents

- [Overview](#overview)
- [Features](#features)
- [Install](#install)
- [User guide](#user-guide)
- [Privacy and security](#privacy-and-security)
- [Questions](#questions)
- [For developers](#for-developers)
- [Report a problem](#report-a-problem)
- [Credits](#credits)
- [License and legal notice](#license-and-legal-notice)

## Overview

PurchaseKeeper keeps track of what you buy: the object, its invoice, its photos, its warranty and what it cost. You drop an invoice on the window, the app reads it and creates the purchase.

- **Automatic**: shop, date, items, prices and order number are read from the invoice, then checked to the cent.
- **Careful**: if something does not add up, nothing is saved. The app shows you what to check.
- **Private**: everything stays on your computer, encrypted with your password.
- **Free and open**: no ads, no account, no paid version.

## Features

| Invoices | |
|---|---|
| Files | PDF, JPG and PNG, including photos and screenshots (text recognition works offline) |
| Several items | One purchase per item, with shipping and discounts shared between them |
| Several invoices | A file that holds more than one is split |
| Checks | Total, dates, duplicates. A doubtful value is outlined in orange |
| Marketplace orders | An AliExpress order screenshot works when there is no real invoice |

| Purchases and warranties | |
|---|---|
| Purchases | Search, filters, list or cards, photos, serial numbers |
| Warranties | End date of each object, and the ones that end soon on the home page |
| Repairs | A file for each breakdown, with its history and documents |
| Spending | By month and by category, compared with the year before, exported to CSV or Excel |

| The app | |
|---|---|
| Security | Password, encryption, recovery key |
| Backup | Automatic at each start, every week on another drive, or complete in one file |
| Appearance | Light, dark or like Windows. The interface grows with the window |
| Languages | English and French |
| Updates | Announced when the app starts, installed in one click |

## Install

You need Windows 10 or 11 (64-bit).

1. Download `PurchaseKeeper.exe` from the [Releases page](https://github.com/TGGSIO/PurchaseKeeper/releases/latest).
2. Put it in a folder of your choice and open it. There is nothing to install.
3. Choose a password, then write down the recovery key.

> **"Windows protected your PC"?** That is normal: the app is not signed, because a certificate costs money every year. Click "More info", then "Run anyway".

> **Keep your recovery key.** Without the password and without this key, nobody can open your data, not even the author of the app.

**To uninstall**, delete the file. Your data stays in its own folder: see [Where things are stored](#where-things-are-stored).

### Update

The app looks for a new version each time it starts. Click **Install**: it closes, updates and opens again. If you click **Later**, it does not mention that version again for a week. You can also check in **Settings**, **Updates**, or turn the check off there. Your data does not change.

Versions 3.1 and earlier, and the very first 3.2.0, do not have this: replace the file with the new one yourself, once.

## User guide

### Add an invoice

Drop one or several files on the window, press Ctrl+V, or click **Add an invoice**.

- **Everything matches**: the purchase is created. You can open it, correct it or undo it.
- **Something is wrong**: the invoice goes to **To check**, and its page shows the fields to check next to the document.

<p align="center"><img src="docs/images/en/facture.webp" width="760" alt="Checking an invoice: the wrong total is outlined in orange"></p>

### Find a purchase

**Purchases** lists everything. Search by name, shop or serial number, filter by category, shop or year, and choose the list or the cards.

<p align="center"><img src="docs/images/en/etiquettes.webp" width="760" alt="Purchases shown as cards"></p>

Click a purchase to open it: details, warranty and notes, photos and invoices.

<p align="center"><img src="docs/images/en/fiche.webp" width="760" alt="The page of a purchase"></p>

### Follow warranties and repairs

**Warranties** shows how long each object is still covered: 2 years for a new one, 1 year for a used one, counted from delivery, or longer if the shop gives more. If something breaks, open a repair file in **Repairs**.

In **Settings**, **Tell me before they end** shows a Windows notification 1 week, 1 month or 3 months before, even if the app is closed. It is off until you choose a delay.

<p align="center"><img src="docs/images/en/garanties.webp" width="760" alt="The warranties, sorted by end date"></p>

### See your spending

**Spending** shows each month and each category. **Export** creates a CSV or Excel file.

<p align="center"><img src="docs/images/en/depenses.webp" width="760" alt="Spending by month and by category"></p>

### Back up

In **Settings**, **Copy on another drive** makes a complete backup every week in the folder you choose, when the app is open and the drive is plugged in. The last 8 are kept. You can also click **Back up** to create one file with everything. **Restore** puts it back: you need the password you had when you made the backup, or its recovery key.

### Local AI (optional)

With [Ollama](https://ollama.com) on your computer, the app can also suggest the brand, model and category of an object. Install it, then run `ollama pull gemma3:4b`. Suggestions are marked "guessed" until you confirm them. Without Ollama, everything else works the same.

## Privacy and security

- Your purchases, invoices and photos are never sent anywhere, and the app collects nothing.
- It goes online for one thing: asking GitHub for the latest version, and downloading it if you agree. Like any website, GitHub then sees your IP address. You can turn this off in **Settings**.
- It can also talk to Ollama, on your own computer, if you installed it.
- The database, invoices, photos and backups are encrypted (AES-256-GCM). The key is protected by your password (Argon2id).
- The password is not written anywhere.
- If you turn on the warranty notification, the end dates of your warranties are kept unencrypted in `config.json`, without names or prices: Windows shows the notification before you type your password. It also adds PurchaseKeeper to the programs that start with Windows.
- The error log only holds the type of error and its place in the program, never your data.
- CSV and Excel exports can be read by anyone who has the file, unless you give them a password.

The encryption has not been reviewed by an independent expert.

### Where things are stored

In `%LOCALAPPDATA%\PurchaseKeeper`. You can choose another folder in **Settings**. If you used version 3.1 or earlier, your data stays in `%LOCALAPPDATA%\InventaireDepenses`.

| Item | Content |
|---|---|
| `inventaire.db` | Purchases, warranties, spending |
| `securite.json` | What is needed to open your data with your password. Do not delete it |
| `factures`, `photos`, `pieces` | Your files, encrypted |
| `sauvegardes` | The database at each of the last 14 starts |

## Questions

**Which languages does it speak?** English and French. It starts in French if Windows is in French, in English otherwise. You can change it in **Settings**.

**Can it read invoices that are not in French?** It is made for French invoices, in euros. Others may be read badly: check them before you validate.

**Does it work on Mac or Linux?** No, only on Windows.

**An invoice is badly read. What can I do?** Correct it on its page before you validate. A sharp PDF from the shop works better than a photo.

**I forgot my password.** On the lock screen, click **Forgot your password?** and type your recovery key.

## For developers

### Run from source

You need Windows and Python 3.14, the version used to build the app.

```
git clone https://github.com/TGGSIO/PurchaseKeeper.git
cd PurchaseKeeper
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python main.py
```

To try it with sample data, in PowerShell:

```powershell
$env:INVENTAIRE_DOSSIER = "$env:TEMP\inventaire_essai"
.venv\Scripts\python main.py --demo
```

### Build and test

| Command | Result |
|---|---|
| `lancer_tests.bat` | Runs 399 tests, in temporary folders |
| `.venv\Scripts\python construire.py` | Runs the tests, builds the `.exe`, tries it, then puts it in `dist\` |
| `.venv\Scripts\python outils\creer_factures_exemple.py` | Creates made-up invoices to try |

### Project layout

```
main.py                    entry point
construire.py              builds the .exe
inventaire/                database, rules, security, backups
inventaire/factures/       reading and checking invoices
inventaire/langues/        English texts, matched to the French ones in the code
inventaire/ia/             optional local AI
inventaire/ui/             the interface
inventaire/simulateurs/    fake services and invoices for the tests
ressources/                icon, font, pictures, text recognition data
tests/                     automated tests
```

The code and its comments are in French. A few parts, such as parcel tracking, are no longer shown in the app.

## Report a problem

Open an [issue](https://github.com/TGGSIO/PurchaseKeeper/issues) with your version of the app and of Windows, and what you did. Never post a real invoice, your password or your recovery key.

## Credits

| Project | Role | License |
|---|---|---|
| [Qt for Python](https://www.qt.io/qt-for-python) | The window | LGPL |
| [PyMuPDF](https://github.com/pymupdf/PyMuPDF) | Reading PDF files | AGPL |
| [Tesseract](https://github.com/tesseract-ocr/tesseract) and [tesserocr](https://github.com/sirfz/tesserocr) | Text recognition | Apache 2.0, MIT |
| [cryptography](https://cryptography.io) | Encryption | Apache 2.0 or BSD |
| [openpyxl](https://openpyxl.readthedocs.io) | Excel files | MIT |
| [Inter](https://rsms.me/inter/) | Font | OFL |

## License and legal notice

The code is released under the [MIT license](LICENSE). The downloadable app also contains PyMuPDF, which is under the AGPL: if you distribute the app, or a changed version of it, you must also make its full source code available.

Warranty dates are reminders, not legal advice. The app is not affiliated with the shops and brands mentioned here. The purchases and invoices shown in the images are made-up examples.
