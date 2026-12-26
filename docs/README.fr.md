<p align="center"><img src="logo.png" width="120" alt=""></p>

<h1 align="center">PurchaseKeeper</h1>

<p align="center">Glissez une facture : l'appli range l'achat, son prix et sa garantie.<br>Une appli gratuite pour Windows. Sans compte, vos données restent sur votre ordinateur. En français et en anglais.</p>

<p align="center">
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="images/bouton-fr.svg" height="46" alt="Télécharger pour Windows"></a>
</p>

<p align="center">
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="https://img.shields.io/github/v/release/TGGSIO/PurchaseKeeper?color=0071e3&amp;style=flat-square&amp;labelColor=3a3a3c&amp;label=version" alt="version"></a>
  <a href="../LICENSE"><img src="https://img.shields.io/badge/_-MIT-0071e3?color=0071e3&amp;style=flat-square&amp;labelColor=3a3a3c&amp;label=licence" alt="licence MIT"></a>
</p>

<p align="center"><a href="../README.md">English</a> · <b>Français</b></p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/fr/accueil-sombre.webp">
    <img src="images/fr/accueil-clair.webp" width="860" alt="L'accueil : garanties qui se terminent bientôt et derniers achats">
  </picture>
</p>

## Sommaire

- [En bref](#en-bref)
- [Fonctions](#fonctions)
- [Installer](#installer)
- [Mode d'emploi](#mode-demploi)
- [Vie privée et sécurité](#vie-privée-et-sécurité)
- [Questions](#questions)
- [Pour les développeurs](#pour-les-développeurs)
- [Signaler un problème](#signaler-un-problème)
- [Remerciements](#remerciements)
- [Licence et mentions](#licence-et-mentions)

## En bref

PurchaseKeeper garde la trace de ce que vous achetez : l'objet, sa facture, ses photos, sa garantie et son prix. Vous glissez une facture dans la fenêtre, l'appli la lit et crée l'achat.

- **Automatique** : le magasin, la date, les articles, les prix et le numéro de commande sont lus sur la facture, puis vérifiés au centime près.
- **Prudente** : si quelque chose ne tombe pas juste, rien n'est enregistré. L'appli vous montre quoi vérifier.
- **Privée** : tout reste sur votre ordinateur, chiffré avec votre mot de passe.
- **Gratuite et ouverte** : pas de publicité, pas de compte, pas de version payante.

## Fonctions

| Factures | |
|---|---|
| Fichiers | PDF, JPG et PNG, y compris les photos et les captures d'écran (le texte est lu sans Internet) |
| Plusieurs articles | Un achat par article, avec les frais de port et les remises répartis |
| Plusieurs factures | Un fichier qui en contient plusieurs est découpé |
| Contrôles | Total, dates, doublons. Une valeur douteuse est encadrée en orange |
| Commandes sans facture | Une capture d'écran d'une commande AliExpress suffit |

| Achats et garanties | |
|---|---|
| Achats | Recherche, filtres, liste ou étiquettes, photos, numéros de série |
| Garanties | Date de fin de chaque objet. Celles qui se terminent bientôt sont sur l'accueil |
| SAV | Un dossier par panne, avec son historique et ses documents |
| Dépenses | Par mois et par catégorie, comparées à l'année d'avant, à exporter en CSV ou Excel |

| L'appli | |
|---|---|
| Sécurité | Mot de passe, chiffrement, clé de secours |
| Sauvegarde | Automatique à chaque démarrage, chaque semaine sur un autre disque, ou complète en un seul fichier |
| Apparence | Claire, sombre ou comme Windows. L'interface grossit avec la fenêtre |
| Langues | Français et anglais |
| Mises à jour | Annoncées au démarrage, installées en un clic |

## Installer

Il faut Windows 10 ou 11 (64 bits).

1. Téléchargez `PurchaseKeeper.exe` sur la [page des versions](https://github.com/TGGSIO/PurchaseKeeper/releases/latest).
2. Mettez-le dans le dossier de votre choix et ouvrez-le. Il n'y a rien à installer.
3. Choisissez un mot de passe, puis notez la clé de secours.

> **« Windows a protégé votre ordinateur » ?** C'est normal : l'appli n'est pas signée, car un certificat se paie chaque année. Cliquez sur « Informations complémentaires », puis « Exécuter quand même ».

> **Gardez votre clé de secours.** Sans le mot de passe et sans cette clé, personne ne peut ouvrir vos données, pas même l'auteur de l'appli.

**Pour désinstaller**, supprimez le fichier. Vos données restent dans leur dossier : voir [Où sont mes données](#où-sont-mes-données).

### Mettre à jour

L'appli cherche une nouvelle version à chaque démarrage. Cliquez sur **Installer** : elle se ferme, se met à jour et se rouvre. Si vous cliquez sur **Plus tard**, elle ne reparle plus de cette version pendant une semaine. Vous pouvez aussi chercher dans **Réglages**, **Mises à jour**, ou y couper cette recherche. Vos données ne changent pas.

Les versions 3.1 et plus anciennes, et la toute première 3.2.0, ne savent pas le faire : remplacez vous-même le fichier par le nouveau, une seule fois.

## Mode d'emploi

### Ajouter une facture

Glissez un ou plusieurs fichiers dans la fenêtre, faites Ctrl+V, ou cliquez sur **Ajouter une facture**.

- **Tout est bon** : l'achat est créé. Vous pouvez le voir, le corriger ou l'annuler.
- **Quelque chose cloche** : la facture va dans **À vérifier**, et sa page montre les champs à contrôler à côté du document.

<p align="center"><img src="images/fr/facture.webp" width="760" alt="Vérification d'une facture : le total faux est encadré en orange"></p>

### Retrouver un achat

**Achats** montre tout. Cherchez par nom, magasin ou numéro de série, filtrez par catégorie, magasin ou année, et choisissez la liste ou les étiquettes.

<p align="center"><img src="images/fr/etiquettes.webp" width="760" alt="Les achats en étiquettes"></p>

Cliquez sur un achat pour ouvrir sa fiche : détails, garantie et notes, photos et factures.

<p align="center"><img src="images/fr/fiche.webp" width="760" alt="La fiche d'un achat"></p>

### Suivre les garanties et les pannes

**Garanties** montre combien de temps chaque objet est encore couvert : 2 ans pour du neuf, 1 an pour de l'occasion, à partir de la livraison, ou plus si le magasin offre davantage. Si un objet tombe en panne, ouvrez un dossier dans **Dossiers SAV**.

Dans **Réglages**, **Prévenir avant la fin** affiche une notification Windows 1 semaine, 1 mois ou 3 mois avant, même appli fermée. C'est éteint tant que vous n'avez pas choisi de délai.

<p align="center"><img src="images/fr/garanties.webp" width="760" alt="Les garanties, triées par date de fin"></p>

### Voir ses dépenses

**Dépenses** montre chaque mois et chaque catégorie. **Exporter** crée un fichier CSV ou Excel.

<p align="center"><img src="images/fr/depenses.webp" width="760" alt="Les dépenses par mois et par catégorie"></p>

### Sauvegarder

Dans **Réglages**, **Copie sur un autre disque** fait une sauvegarde complète chaque semaine dans le dossier choisi, quand l'appli est ouverte et le disque branché. Les 8 dernières sont gardées. Vous pouvez aussi cliquer sur **Sauvegarder** pour créer un seul fichier avec tout. **Restaurer** le remet en place : il faut le mot de passe que vous aviez en faisant la sauvegarde, ou sa clé de secours.

### IA locale (facultatif)

Avec [Ollama](https://ollama.com) sur votre ordinateur, l'appli peut aussi proposer la marque, le modèle et la catégorie d'un objet. Installez-le, puis lancez `ollama pull gemma3:4b`. Les propositions sont marquées « supposé » tant que vous ne les avez pas confirmées. Sans Ollama, tout le reste marche pareil.

## Vie privée et sécurité

- Vos achats, factures et photos ne sont jamais envoyés, et l'appli ne collecte rien.
- Elle se connecte à Internet pour une seule chose : demander à GitHub la dernière version, et la télécharger si vous êtes d'accord. Comme tout site, GitHub voit alors votre adresse IP. Vous pouvez couper cela dans **Réglages**.
- Elle peut aussi communiquer avec Ollama, sur votre ordinateur, si vous l'avez installé.
- La base, les factures, les photos et les sauvegardes sont chiffrées (AES-256-GCM). La clé est protégée par votre mot de passe (Argon2id).
- Le mot de passe n'est écrit nulle part.
- Si vous activez la notification de garantie, les dates de fin de vos garanties sont gardées en clair dans `config.json`, sans nom ni prix : Windows affiche la notification avant que vous tapiez le mot de passe. PurchaseKeeper est aussi ajouté aux programmes lancés avec Windows.
- Le journal des erreurs contient seulement le type d'erreur et son endroit dans le programme, jamais vos données.
- Un export CSV ou Excel peut être lu par toute personne qui a le fichier, sauf si vous lui donnez un mot de passe.

Le chiffrement n'a pas été contrôlé par un expert indépendant.

### Où sont mes données

Dans `%LOCALAPPDATA%\PurchaseKeeper`. Vous pouvez choisir un autre dossier dans **Réglages**. Si vous aviez la version 3.1 ou une plus ancienne, vos données restent dans `%LOCALAPPDATA%\InventaireDepenses`.

| Élément | Contenu |
|---|---|
| `inventaire.db` | Achats, garanties, dépenses |
| `securite.json` | Ce qu'il faut pour ouvrir vos données avec votre mot de passe. Ne le supprimez pas |
| `factures`, `photos`, `pieces` | Vos fichiers, chiffrés |
| `sauvegardes` | La base à chacun des 14 derniers démarrages |

## Questions

**L'appli marche-t-elle sur Mac ou Linux ?** Non, seulement sur Windows.

**Quelles langues parle-t-elle ?** Le français et l'anglais. Elle démarre en français si Windows est en français, sinon en anglais. Vous pouvez changer dans **Réglages**.

**Lit-elle des factures dans une autre langue ?** Elle est faite pour des factures françaises, en euros. Les autres peuvent être mal lues : vérifiez-les avant de valider.

**Une facture est mal lue. Que faire ?** Corrigez-la sur sa page avant de valider. Un PDF net du magasin marche mieux qu'une photo.

**J'ai oublié mon mot de passe.** Sur l'écran de verrouillage, cliquez sur **Mot de passe oublié ?** et tapez votre clé de secours.

## Pour les développeurs

### Lancer depuis le code

Il faut Windows et Python 3.14, la version utilisée pour fabriquer l'appli.

```
git clone https://github.com/TGGSIO/PurchaseKeeper.git
cd PurchaseKeeper
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python main.py
```

Pour l'essayer avec des données d'exemple, dans PowerShell :

```powershell
$env:INVENTAIRE_DOSSIER = "$env:TEMP\inventaire_essai"
.venv\Scripts\python main.py --demo
```

### Fabriquer et tester

| Commande | Résultat |
|---|---|
| `lancer_tests.bat` | Lance 399 essais, dans des dossiers temporaires |
| `.venv\Scripts\python construire.py` | Lance les essais, fabrique le `.exe`, l'essaie, puis le met dans `dist\` |
| `.venv\Scripts\python outils\creer_factures_exemple.py` | Crée des factures inventées pour essayer |

### Organisation

```
main.py                    point d'entrée
construire.py              fabrique le .exe
inventaire/                base de données, règles, sécurité, sauvegardes
inventaire/factures/       lecture et contrôle des factures
inventaire/langues/        textes anglais, associés aux textes français du code
inventaire/ia/             IA locale facultative
inventaire/ui/             l'interface
inventaire/simulateurs/    faux services et fausses factures pour les essais
ressources/                icône, police, images, données de lecture du texte
tests/                     essais automatiques
```

Quelques parties, comme le suivi des colis, ne sont plus affichées dans l'appli.

## Signaler un problème

Ouvrez un [ticket](https://github.com/TGGSIO/PurchaseKeeper/issues) avec votre version de l'appli et de Windows, et ce que vous avez fait. Ne publiez jamais une vraie facture, votre mot de passe ou votre clé de secours.

## Remerciements

| Projet | Rôle | Licence |
|---|---|---|
| [Qt for Python](https://www.qt.io/qt-for-python) | La fenêtre | LGPL |
| [PyMuPDF](https://github.com/pymupdf/PyMuPDF) | Lecture des PDF | AGPL |
| [Tesseract](https://github.com/tesseract-ocr/tesseract) et [tesserocr](https://github.com/sirfz/tesserocr) | Lecture du texte des images | Apache 2.0, MIT |
| [cryptography](https://cryptography.io) | Chiffrement | Apache 2.0 ou BSD |
| [openpyxl](https://openpyxl.readthedocs.io) | Fichiers Excel | MIT |
| [Inter](https://rsms.me/inter/) | Police | OFL |

## Licence et mentions

Le code est publié sous [licence MIT](../LICENSE). L'appli à télécharger contient aussi PyMuPDF, sous licence AGPL : si vous distribuez l'appli, ou une version modifiée, vous devez aussi rendre disponible tout son code source.

Les dates de garantie sont des rappels, pas des conseils juridiques. L'appli n'est pas affiliée aux magasins et marques cités. Les achats et factures montrés dans les images sont des exemples inventés.
