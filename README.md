<p align="center"><img src="docs/logo.png" width="120" alt=""></p>

<h1 align="center">PurchaseKeeper</h1>

<p align="center">Drop an invoice, and the app files the purchase, its price and its warranty.<br>A free app for Windows and Mac. No ads, no account.</p>

<p align="center">
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="docs/images/en/button-windows.svg" height="46" alt="Download for Windows"></a>
  &nbsp;
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="docs/images/en/button-mac.svg" height="46" alt="Download for Mac"></a>
</p>

<p align="center"><a href="https://github.com/TGGSIO/PurchaseKeeper/releases/tag/v3.6.0-rust-beta">Rust version for Windows (beta)</a></p>

<p align="center">
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="https://img.shields.io/github/v/release/TGGSIO/PurchaseKeeper?color=0071e3&amp;style=flat-square&amp;labelColor=3a3a3c&amp;label=version" alt="version"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/_-MIT-0071e3?color=0071e3&amp;style=flat-square&amp;labelColor=3a3a3c&amp;label=license" alt="license MIT"></a>
</p>

<p align="center"><b>English</b> · <a href="docs/README.fr.md">Français</a> · <a href="docs/README.es.md">Español</a> · <a href="docs/README.de.md">Deutsch</a> · <a href="docs/README.it.md">Italiano</a> · <a href="docs/README.pt.md">Português</a> · <a href="docs/README.nl.md">Nederlands</a> · <a href="docs/README.pl.md">Polski</a> · <a href="docs/README.tr.md">Türkçe</a> · <a href="docs/README.ru.md">Русский</a> · <a href="docs/README.uk.md">Українська</a> · <a href="docs/README.ar.md">العربية</a>‎ · <a href="docs/README.fa.md">فارسی</a>‎ · <a href="docs/README.ur.md">اردو</a>‎ · <a href="docs/README.hi.md">हिन्दी</a> · <a href="docs/README.bn.md">বাংলা</a> · <a href="docs/README.ta.md">தமிழ்</a> · <a href="docs/README.zh.md">简体中文</a> · <a href="docs/README.ja.md">日本語</a> · <a href="docs/README.ko.md">한국어</a> · <a href="docs/README.vi.md">Tiếng Việt</a> · <a href="docs/README.th.md">ไทย</a> · <a href="docs/README.id.md">Bahasa Indonesia</a> · <a href="docs/README.tl.md">Filipino</a> · <a href="docs/README.sw.md">Kiswahili</a></p>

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
- [Formats](#formats)
- [Troubleshooting](#troubleshooting)
- [Privacy and security](#privacy-and-security)
- [Questions](#questions)
- [For developers](#for-developers)
- [Report a problem](#report-a-problem)
- [Support the project](#support-the-project)
- [Credits](#credits)
- [License and legal notice](#license-and-legal-notice)

## Overview

PurchaseKeeper keeps track of what you buy: the object, its invoice, its photos, its warranty and what it cost. You drop an invoice on the window, the app reads it and creates the purchase. Everything happens in one window, and there is nothing else to install.

- **Automatic**: shop, date, items, prices and order number are read from the invoice, then checked to the cent.
- **Careful**: if something does not add up, nothing is saved. The app shows you what to check.
- **Private**: everything stays on your computer, encrypted with your password.
- **Free and open**: no ads, no account, no paid version. All the code is here.
- **25 languages**: from English and Spanish to Arabic, Hindi, Chinese and Japanese. The full list is at the top of this page.

### New in version 3.6

- The app is available in **25 languages**.
- In Arabic, Persian and Urdu, the whole window reads from right to left.
- In the PDF files, titles and amounts stand out better.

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
| Languages | 25, and you can change at any time |
| Updates | Announced when the app starts |

## Install

| Computer | File | You need |
|---|---|---|
| Windows | `PurchaseKeeper.exe` | Windows 10 or 11 (64-bit) |
| Mac with an Apple chip (M1 or later) | `PurchaseKeeper_v3.6.0_Mac_Apple.dmg` | macOS 15 or later |
| Mac with an Intel processor | `PurchaseKeeper_v3.6.0_Mac_Intel.dmg` | macOS 15 or later |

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

The app starts in the language of your computer. To change it, click the two letters at the bottom left and choose your language.

### Check the file you downloaded

The SHA-256 fingerprint of each file is on its release page. To compare it with yours:

```powershell
Get-FileHash .\PurchaseKeeper.exe
```

```bash
shasum -a 256 PurchaseKeeper_v3.6.0_Mac_Apple.dmg
```

### Update

The app looks for a new version each time it starts. If you click **Later**, it does not mention that version again for a week. On Windows, click **Install**: it closes, updates and opens again. On a Mac, it opens the download page: drag the new app into Applications. Your data does not change.

Versions 3.1 and earlier, and the very first 3.2.0, do not have this: replace the file with the new one yourself, once.

### Uninstall

- **Windows**: delete `PurchaseKeeper.exe`.
- **Mac**: drag PurchaseKeeper from Applications to the Trash.

Your data stays on your computer: to erase it, delete the folder shown in [Where things are stored](#where-things-are-stored).

## User guide

### Add an invoice

1. Drop one or several files on the window, paste them (Ctrl+V, or Cmd+V on a Mac), or click **Add an invoice**.
2. **Everything matches**: the purchase is created. You can open it, correct it or undo it.
3. **Something is wrong**: the invoice goes to **To check**, and its page shows the fields to check next to the document.

<p align="center"><img src="docs/images/en/verification.webp" width="760" alt="A doubtful invoice: the wrong total is outlined in orange, then corrected and saved"></p>

### Find a purchase

**Purchases** lists everything. Search by name, shop or serial number, filter by category, shop or year, and choose the list or the cards. Click a purchase to open it: details, warranty and notes, photos and invoices.

<p align="center"><img src="docs/images/en/recherche.webp" width="760" alt="Searching for a purchase, then switching to cards"></p>

### Follow warranties and repairs

**Warranties** shows how long each object is still covered: 2 years for a new one, 1 year for a used one, counted from delivery, or longer if the shop gives more. If something breaks, open a file in **Repairs**.

In **Settings**, **Tell me before they end** shows a notification 1 week, 1 month or 3 months before, when you log in to your computer, even if the app is closed. It is off until you choose a delay.

<p align="center"><img src="docs/images/en/garanties.webp" width="760" alt="The warranties sorted by end date, then the repairs"></p>

### If something breaks down

1. Open the purchase and click **If it breaks down**.
2. Write what is wrong. The message to the shop is ready, with the dates and the numbers.
3. Click **Copy the message**, or **Create the PDF file…** to get the message, the photo and the invoice in one PDF.

<p align="center"><img src="docs/images/en/panne.webp" width="760" alt="Writing what is wrong, then creating the PDF for the shop"></p>

### Prepare an insurance file

In **Purchases**, click **Insurance file**. One PDF gathers everything you own, with the prices, photos, serial numbers and original invoices. Click **Choose** to keep only some objects, for example after a theft. The app also shows what is missing, and you can add a password.

Keep a copy somewhere other than your home.

<p align="center"><img src="docs/images/en/assurance.webp" width="760" alt="Creating the insurance file, then the PDF opens"></p>

### See your spending

**Spending** shows each month and each category. **Export** creates a CSV or Excel file.

<p align="center"><img src="docs/images/en/depenses.webp" width="760" alt="Spending by month and by category, then the export menu"></p>

### Back up

In **Settings**, **Copy on another drive** makes a complete backup every week in the folder you choose, when the app is open and the drive is plugged in. The last 8 are kept. **Full backup** creates one file with everything. **Restore a backup** puts it back: you need the password you had when you made the backup, or its recovery key.

A backup made on Windows can be restored on a Mac, and the other way round.

### Local AI (optional)

With [Ollama](https://ollama.com) on your computer, the app can also suggest the brand, model and category of an object. Install it, then run `ollama pull gemma3:4b`. Suggestions are marked "guessed" until you confirm them. Without Ollama, everything else works the same.

### Shortcuts

| Action | How |
|---|---|
| Add invoices | Drop files on the window, or Ctrl+V (Cmd+V on a Mac) |
| Move in a list or a menu | Up and down arrows |
| Open the selected purchase, or confirm | Enter |
| Close a panel or a menu | Esc |
| Zoom in on a document | Ctrl (Cmd on a Mac) with the mouse wheel |

## Settings

The theme and language buttons are also at the bottom left of the window. Your purchases are not translated.

<p align="center"><img src="docs/images/en/reglages.webp" width="760" alt="The theme button, then the language button, at the bottom left"></p>

| Setting | What it does | At first |
|---|---|---|
| **Theme** | Light, dark or like your computer | Dark |
| **Language** | The app opens again in the language you choose | Your computer's |
| **Tell me before they end** | Notification 1 week, 1 month or 3 months before a warranty ends | Never |
| **Create purchases automatically** | If you turn it off, you check every invoice yourself | On |
| **Default payment method** | Used when the invoice does not say how you paid | None |
| **“Pack of 4” on the invoice** | One entry with the quantity, or one entry per object | One entry with the quantity |
| **Lock automatically after** | Asks for the password again when you are away | 15 minutes |
| **Recovery key** | Creates a new key. The old one stops working | |
| **Data folder** | Moves your data to another folder | |
| **Copy on another drive** | A complete backup every week | Off |
| **Import purchases** | Adds purchases from a CSV file | |
| **Check each time the app starts** | Looks for a new version of the app | On |

## Formats

| Invoices | Good to know |
|---|---|
| PDF | The best choice: the text is read directly |
| JPG, PNG, scanned PDF | Read by text recognition. The picture must be sharp and straight |

| Files the app creates | Formats |
|---|---|
| Insurance file | PDF, with or without a password |
| Fault report | PDF |
| Spending | CSV or Excel, with or without a password |
| Full backup | ZIP, encrypted |

## Troubleshooting

| Problem | Solution |
|---|---|
| An invoice is badly read | Correct it on its page before you validate. A sharp PDF from the shop works better than a photo |
| The app says an invoice is already imported | Nothing was created twice: the purchase is already in the app |
| I forgot my password | On the lock screen, use your recovery key |
| The weekly backup is late | Plug in the drive you chose and leave the app open for a moment |
| No reminder on Windows | Check that PurchaseKeeper is allowed in Settings, "Apps", "Startup" |
| No reminder on a Mac | Check that PurchaseKeeper is allowed in System Settings, "General", "Login Items" |
| The app does not find an update | Check your Internet connection, or look at the [Releases page](https://github.com/TGGSIO/PurchaseKeeper/releases/latest) |

If the problem remains, [report it](#report-a-problem).

## Privacy and security

PurchaseKeeper collects nothing: no account, no statistics, no advertising. Your purchases, invoices and photos are never sent anywhere. It only contacts these services:

| Service | Why | When |
|---|---|---|
| GitHub | To look for updates. Like any website, it sees your IP address | Each time the app opens, can be turned off |
| Ollama | To suggest a brand or a category, on your own computer | Only if you installed it |

- The database, invoices, photos and backups are encrypted (AES-256-GCM). The key is protected by your password (Argon2id).
- The password is not written anywhere.
- If you turn on the reminder, the end dates of your warranties are kept unencrypted in `config.json`, without names or prices: the notification is shown before you type your password. PurchaseKeeper is also added to the programs that start with your computer.
- The error log only holds the type of error and its place in the program, never your data.
- PDF, CSV and Excel files can be read by anyone who has them, unless you give them a password.

The encryption has not been reviewed by an independent expert.

### Where things are stored

- **Windows**: `%LOCALAPPDATA%\PurchaseKeeper`. If you used version 3.1 or earlier, your data stays in `%LOCALAPPDATA%\InventaireDepenses`.
- **Mac**: `~/Library/Application Support/PurchaseKeeper`

You can choose another folder in **Settings**.

| Item | Content |
|---|---|
| `inventaire.db` | Purchases, warranties, spending |
| `securite.json` | What is needed to open your data with your password. Do not delete it |
| `factures`, `photos`, `pieces` | Your files, encrypted |
| `sauvegardes` | The database at each of the last 14 starts |

## Questions

<details>
<summary>Is it really free?</summary>

Yes. There are no ads and nothing to buy.

Donations are optional and unlock nothing.

</details>

<details>
<summary>Can it read invoices that are not in French?</summary>

It is made for French invoices, in euros. Others may be read badly: check them before you validate.

</details>

<details>
<summary>Why does my antivirus or Windows show a warning?</summary>

Because the app is not signed and few people have downloaded it yet. You can read all the code here, build the app yourself, or compare the fingerprint of your file with the one on the release page.

</details>

<details>
<summary>Is there a version for Android, iPhone or Linux?</summary>

No, only for Windows and Mac.

</details>

<details>
<summary>Can I use it on two computers?</summary>

Yes, but they do not share their data. To move everything, make a full backup on one and restore it on the other.

</details>

<details>
<summary>Can I change the language later?</summary>

Yes. Click the two letters at the bottom left of the window. The app opens again in the new language.

</details>

## For developers

The app is written in Python. Its window is made with [Qt for Python](https://www.qt.io/qt-for-python).

```mermaid
flowchart LR
  I["Invoice<br>PDF, JPG, PNG"] --> L["Reading the text"]
  L --> C["Checks"]
  C -->|"everything matches"| A["Purchase and warranty"]
  C -->|"a doubt"| V["To check"]
  V -->|"corrected"| A
  A --> D["Encrypted database"]
```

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

### Build the app

| Command | Result |
|---|---|
| `.venv\Scripts\python construire.py` | Runs the tests, builds the `.exe`, tries it, then puts it in `dist\` |
| `bash construire_mac.sh` | The Mac app and its `.dmg` file, on a Mac |
| `.venv\Scripts\python outils\creer_factures_exemple.py` | Creates made-up invoices to try |

### Tests

`lancer_tests.bat` runs more than 700 tests: reading invoices, warranties, encryption, backups, PDF files, languages and interface. They use temporary folders, so your own data is not touched.

The Mac version is built and tested on GitHub's Macs, by `.github/workflows/mac.yml`.

### Project layout

```
main.py                    entry point
construire.py              builds the .exe
construire_mac.sh          builds the Mac app
inventaire/                database, rules, security, backups
inventaire/factures/       reading and checking invoices
inventaire/langues/        translations
inventaire/ia/             optional local AI
inventaire/ui/             the interface
inventaire/simulateurs/    fake services and invoices for the tests
ressources/                icon, font, pictures, text recognition data
tests/                     automated tests
```

The code and its comments are in French. A few parts, such as parcel tracking, are no longer shown in the app.

### Add a language

1. Copy `inventaire/langues/es.py` and translate its texts.
2. Add the language to `LANGUES`, `_WINDOWS` and `_embarquer` in `inventaire/langues/__init__.py`.
3. Run `python -m pytest tests/test_langues.py`: it points out missing texts.

## Report a problem

Open an [issue](https://github.com/TGGSIO/PurchaseKeeper/issues) and give:

- your version of PurchaseKeeper and of Windows or macOS;
- what you did, and what happened.

Never post a real invoice, your password or your recovery key.

Corrections to the translations are welcome too: they have not been proofread by native speakers yet.

## Support the project

PurchaseKeeper is free, whether you donate or not. If it is useful to you, you can support its development:

- [GitHub Sponsors](https://github.com/sponsors/TGGSIO): with a GitHub account
- [Ko-fi](https://ko-fi.com/tggsio): no account needed

## Credits

| Project | Role | License |
|---|---|---|
| [Qt for Python](https://www.qt.io/qt-for-python) | The window | LGPL |
| [PyMuPDF](https://github.com/pymupdf/PyMuPDF) | Reading PDF files | AGPL |
| [Tesseract](https://github.com/tesseract-ocr/tesseract), [tesserocr](https://github.com/sirfz/tesserocr) | Text recognition | Apache 2.0, MIT |
| [cryptography](https://cryptography.io) | Encryption | Apache 2.0, BSD |
| [openpyxl](https://openpyxl.readthedocs.io) | Excel files | MIT |
| [Inter](https://rsms.me/inter/) | Font | OFL |

## License and legal notice

The code is released under the [MIT license](LICENSE). The downloadable app also contains PyMuPDF, which is under the AGPL: if you distribute the app, or a changed version of it, you must also make its full source code available.

Warranty dates are reminders, not legal advice. PurchaseKeeper is not affiliated with the shops and brands mentioned here. The purchases and invoices shown in the images are made-up examples.
