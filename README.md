<p align="center"><img src="docs/logo.png" width="120" alt=""></p>

<h1 align="center">PurchaseKeeper</h1>

<p align="center">Drop an invoice, and the app files the purchase, its price and its warranty.<br>A free app for Windows and Mac. No account, your data stays on your computer.</p>

<p align="center">
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="docs/images/en/button-windows.svg" height="46" alt="Download for Windows"></a>
  &nbsp;
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="docs/images/en/button-mac.svg" height="46" alt="Download for Mac"></a>
</p>

<p align="center">
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="https://img.shields.io/github/v/release/TGGSIO/PurchaseKeeper?color=0071e3&amp;style=flat-square&amp;labelColor=3a3a3c&amp;label=version" alt="version"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/_-MIT-0071e3?color=0071e3&amp;style=flat-square&amp;labelColor=3a3a3c&amp;label=license" alt="MIT"></a>
</p>

<p align="center"><b>English</b> · <a href="docs/README.fr.md">Français</a> · <a href="docs/README.es.md">Español</a> · <a href="docs/README.de.md">Deutsch</a> · <a href="docs/README.it.md">Italiano</a></p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/en/demo-sombre.webp">
    <img src="docs/images/en/demo.webp" width="820" alt="Dropping an invoice on the window: the purchase is created with its price and its warranty">
  </picture>
</p>

## Contents

- [Overview](#overview)
- [Features](#features)
- [Install](#install)
- [User guide](#user-guide)
- [Settings](#settings)
- [Troubleshooting](#troubleshooting)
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
- **Free and open**: no ads, no account, no paid version. All the code is here.

### New in version 3.5

- An **insurance file**: one PDF with everything you own, the prices, photos, serial numbers and original invoices. All your objects or only some, with a password if you want.
- A **fault report**: the message to the shop, the photo and the invoice in one PDF, ready to send.

The list of changes for every version is on the [Releases page](https://github.com/TGGSIO/PurchaseKeeper/releases/latest).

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
| Reminder | A notification before a warranty ends, even if the app is closed |
| Repairs | A file for each breakdown, with its history and documents |
| Fault report | The message to the shop, the photo and the invoice in one PDF |
| Insurance file | One PDF with your objects, prices, photos, serial numbers and original invoices. Optional password |
| Spending | By month and by category, compared with the year before, exported to CSV or Excel |

| The app | |
|---|---|
| Security | Password, encryption, recovery key |
| Backup | Automatic at each start, every week on another drive, or complete in one file |
| Appearance | Light, dark or like your computer |
| Languages | English, French, Spanish, German and Italian |
| Updates | Announced when the app starts |

## Install

| Computer | File | You need |
|---|---|---|
| Windows | `PurchaseKeeper.exe` | Windows 10 or 11 (64-bit) |
| Mac with an Apple chip (M1 or later) | `PurchaseKeeper_v3.5.0_Mac_Apple.dmg` | macOS 15 or later |
| Mac with an Intel processor | `PurchaseKeeper_v3.5.0_Mac_Intel.dmg` | macOS 15 or later |

All the files are on the [Releases page](https://github.com/TGGSIO/PurchaseKeeper/releases/latest).

### Windows

1. Download the file, put it in a folder of your choice and open it. There is nothing to install.
2. Choose a password, then write down the recovery key.

> **"Windows protected your PC"?** That is normal: the app is not signed, because a certificate costs money every year. Click "More info", then "Run anyway".

### Mac

1. Check which Mac you have: Apple menu, "About This Mac".
2. Download the matching file and open it.
3. Drag PurchaseKeeper into Applications, then open it from there.
4. macOS blocks it the first time, because the app is not signed by Apple. Open System Settings, "Privacy & Security", scroll down and click "Open Anyway".
5. Choose a password, then write down the recovery key.

> **Keep your recovery key.** Without the password and without this key, nobody can open your data, not even the author of the app.

### Check the file you downloaded

The SHA-256 fingerprint of each file is on its release page. To compare it with yours:

```powershell
Get-FileHash .\PurchaseKeeper.exe
```

```bash
shasum -a 256 PurchaseKeeper_v3.5.0_Mac_Apple.dmg
```

### Update

The app looks for a new version each time it starts. If you click **Later**, it does not mention that version again for a week. On Windows, click **Install**: it closes, updates and opens again. On a Mac, it opens the download page: drag the new app into Applications. Your data does not change.

Versions 3.1 and earlier, and the very first 3.2.0, do not have this: replace the file with the new one yourself, once.

### Uninstall

- **Windows**: delete `PurchaseKeeper.exe`.
- **Mac**: drag PurchaseKeeper from Applications to the Trash.

Your data stays in its own folder: see [Where things are stored](#where-things-are-stored).

## User guide

### Add an invoice

Drop one or several files on the window, paste them (Ctrl+V, or Cmd+V on a Mac), or click **Add an invoice**.

- **Everything matches**: the purchase is created. You can open it, correct it or undo it.
- **Something is wrong**: the invoice goes to **To check**, and its page shows the fields to check next to the document.

<p align="center"><img src="docs/images/en/verification.webp" width="760" alt="A doubtful invoice: the wrong total is outlined in orange, then corrected and saved"></p>

### Find a purchase

**Purchases** lists everything. Search by name, shop or serial number, filter by category, shop or year, and choose the list or the cards. Click a purchase to open it: details, warranty and notes, photos and invoices.

<p align="center"><img src="docs/images/en/recherche.webp" width="760" alt="Searching for a purchase, then switching to cards"></p>

### Follow warranties and repairs

**Warranties** shows how long each object is still covered: 2 years for a new one, 1 year for a used one, counted from delivery, or longer if the shop gives more. If something breaks, open a file in **Repairs**.

In **Settings**, **Tell me before they end** shows a notification 1 week, 1 month or 3 months before, when you log in to your computer, even if the app is closed. It is off until you choose a delay.

<p align="center"><img src="docs/images/en/garanties.webp" width="760" alt="The warranties sorted by end date, then the repairs"></p>

### See your spending

**Spending** shows each month and each category. **Export** creates a CSV or Excel file.

<p align="center"><img src="docs/images/en/depenses.webp" width="760" alt="Spending by month and by category, then the export menu"></p>

### Change the language or the theme

Both buttons are at the bottom left of the window. The app opens again in the language you choose. Your purchases are not translated.

<p align="center"><img src="docs/images/en/reglages.webp" width="760" alt="The theme button, then the language button, at the bottom left"></p>

### Back up

In **Settings**, **Copy on another drive** makes a complete backup every week in the folder you choose, when the app is open and the drive is plugged in. The last 8 are kept. **Full backup** creates one file with everything. **Restore a backup** puts it back: you need the password you had when you made the backup, or its recovery key.

A backup made on Windows can be restored on a Mac, and the other way round.

### Local AI (optional)

With [Ollama](https://ollama.com) on your computer, the app can also suggest the brand, model and category of an object. Install it, then run `ollama pull gemma3:4b`. Suggestions are marked "guessed" until you confirm them. Without Ollama, everything else works the same.

## Settings

| Setting | What it does |
|---|---|
| **Theme** | Light, dark or like your computer |
| **Language** | The app opens again in the language you choose |
| **Tell me before they end** | Notification 1 week, 1 month or 3 months before a warranty ends |
| **Create purchases automatically** | If you turn it off, you check every invoice yourself |
| **Lock automatically after** | Asks for the password again when you are away |
| **Recovery key** | Creates a new key. The old one stops working |
| **Data folder** | Moves your data to another folder |
| **Copy on another drive** | A complete backup every week |
| **Updates** | Checks for a new version, or turns the check off |

## Troubleshooting

| Problem | What to do |
|---|---|
| An invoice is badly read | Correct it on its page before you validate. A sharp PDF from the shop works better than a photo |
| "Already imported" | This invoice is already in the app: nothing was created twice |
| I forgot my password | On the lock screen, use your recovery key |
| The weekly backup is late | Plug in the drive you chose and leave the app open for a moment |
| No reminder on Windows | Check that PurchaseKeeper is allowed in Settings, "Apps", "Startup" |
| No reminder on a Mac | Check that PurchaseKeeper is allowed in System Settings, "General", "Login Items" |
| The app does not find an update | Check your Internet connection, or look at the [Releases page](https://github.com/TGGSIO/PurchaseKeeper/releases/latest) |

## Privacy and security

- Your purchases, invoices and photos are never sent anywhere, and the app collects nothing.
- It goes online for one thing: asking GitHub for the latest version, and downloading it if you agree. Like any website, GitHub then sees your IP address. You can turn this off in **Settings**.
- It can also talk to Ollama, on your own computer, if you installed it.
- The database, invoices, photos and backups are encrypted (AES-256-GCM). The key is protected by your password (Argon2id).
- The password is not written anywhere.
- If you turn on the reminder, the end dates of your warranties are kept unencrypted in `config.json`, without names or prices: the notification is shown before you type your password. PurchaseKeeper is also added to the programs that start with your computer.
- The error log only holds the type of error and its place in the program, never your data.
- CSV and Excel exports can be read by anyone who has the file, unless you give them a password.

The encryption has not been reviewed by an independent expert.

### Where things are stored

- **Windows**: `%LOCALAPPDATA%\PurchaseKeeper`. If you used version 3.1 or earlier, your data stays in `%LOCALAPPDATA%\InventaireDepenses`.
- **Mac**: `~/Library/Application Support/PurchaseKeeper`.

You can choose another folder in **Settings**.

| Item | Content |
|---|---|
| `inventaire.db` | Purchases, warranties, spending |
| `securite.json` | What is needed to open your data with your password. Do not delete it |
| `factures`, `photos`, `pieces` | Your files, encrypted |
| `sauvegardes` | The database at each of the last 14 starts |

## Questions

**Which languages does it speak?** English, French, Spanish, German and Italian. It starts in the language of your computer, or in English if it does not know it.

**Can it read invoices that are not in French?** It is made for French invoices, in euros. Others may be read badly: check them before you validate.

**Does it work on Linux or on a phone?** No, only on Windows and Mac.

**Is it really free?** Yes. There are no ads and nothing to buy.

**Can I use it on two computers?** Yes, but they do not share their data. To move everything, make a full backup on one and restore it on the other.

## For developers

### Run from source

You need Python 3.14, the version used to build the app.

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

To try it with sample data:

```powershell
# Windows
$env:INVENTAIRE_DOSSIER = "$env:TEMP\inventaire_essai"
.venv\Scripts\python main.py --demo
```

```bash
# Mac
INVENTAIRE_DOSSIER=/tmp/inventaire_essai .venv/bin/python main.py --demo
```

### Build and test

| Command | Result |
|---|---|
| `lancer_tests.bat` | Runs 525 tests, in temporary folders |
| `.venv\Scripts\python construire.py` | Runs the tests, builds the `.exe`, tries it, then puts it in `dist\` |
| `bash construire_mac.sh` | On a Mac: builds the app and its `.dmg` in `dist/` |
| `bash outils/essai_mac.sh captures` | On a Mac: installs the `.dmg` in a separate folder and tries the app |
| `.venv\Scripts\python outils\creer_factures_exemple.py` | Creates made-up invoices to try |

### Project layout

```
main.py                    entry point
construire.py              builds the .exe
construire_mac.sh          builds the Mac app
inventaire/                database, rules, security, backups
inventaire/factures/       reading and checking invoices
inventaire/langues/        the texts in 4 languages, matched to the French ones in the code
inventaire/ia/             optional local AI
inventaire/ui/             the interface
inventaire/simulateurs/    fake services and invoices for the tests
ressources/                icon, font, pictures, text recognition data
tests/                     automated tests
```

The code and its comments are in French. A few parts, such as parcel tracking, are no longer shown in the app.

## Report a problem

Open an [issue](https://github.com/TGGSIO/PurchaseKeeper/issues) with your version of the app and of Windows or macOS, and what you did. Never post a real invoice, your password or your recovery key.

## Credits

| Project | Role | License |
|---|---|---|
| [Qt for Python](https://www.qt.io/qt-for-python) | The window | LGPL |
| [PyMuPDF](https://github.com/pymupdf/PyMuPDF) | Reading PDF files | AGPL |
| [Tesseract](https://github.com/tesseract-ocr/tesseract), [tesserocr](https://github.com/sirfz/tesserocr) | Text recognition | Apache 2.0, MIT |
| [cryptography](https://cryptography.io) | Encryption | Apache 2.0 or BSD |
| [openpyxl](https://openpyxl.readthedocs.io) | Excel files | MIT |
| [Inter](https://rsms.me/inter/) | Font | OFL |

## License and legal notice

The code is released under the [MIT license](LICENSE). The downloadable app also contains PyMuPDF, which is under the AGPL: if you distribute the app, or a changed version of it, you must also make its full source code available.

Warranty dates are reminders, not legal advice. The app is not affiliated with the shops and brands mentioned here. The purchases and invoices shown in the images are made-up examples.
