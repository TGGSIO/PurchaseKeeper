<p align="center"><img src="logo.png" width="120" alt=""></p>

<h1 align="center">PurchaseKeeper</h1>

<p align="center">Glissez une facture : l'appli range l'achat, son prix et sa garantie.<br>Une appli gratuite pour Windows et Mac. Sans publicité, sans compte.</p>

<p align="center">
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="images/fr/button-windows.svg" height="46" alt="Télécharger pour Windows"></a>
  &nbsp;
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="images/fr/button-mac.svg" height="46" alt="Télécharger pour Mac"></a>
</p>

<p align="center"><a href="https://github.com/TGGSIO/PurchaseKeeper/releases/tag/v3.6.0-rust-beta">Version Rust pour Windows (bêta)</a></p>

<p align="center">
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="https://img.shields.io/github/v/release/TGGSIO/PurchaseKeeper?color=0071e3&amp;style=flat-square&amp;labelColor=3a3a3c&amp;label=version" alt="version"></a>
  <a href="../LICENSE"><img src="https://img.shields.io/badge/_-MIT-0071e3?color=0071e3&amp;style=flat-square&amp;labelColor=3a3a3c&amp;label=license" alt="licence MIT"></a>
</p>

<p align="center"><a href="../README.md">English</a> · <b>Français</b> · <a href="README.es.md">Español</a> · <a href="README.de.md">Deutsch</a> · <a href="README.it.md">Italiano</a> · <a href="README.pt.md">Português</a> · <a href="README.nl.md">Nederlands</a> · <a href="README.pl.md">Polski</a> · <a href="README.tr.md">Türkçe</a> · <a href="README.ru.md">Русский</a> · <a href="README.uk.md">Українська</a> · <a href="README.ar.md">العربية</a>‎ · <a href="README.fa.md">فارسی</a>‎ · <a href="README.ur.md">اردو</a>‎ · <a href="README.hi.md">हिन्दी</a> · <a href="README.bn.md">বাংলা</a> · <a href="README.ta.md">தமிழ்</a> · <a href="README.zh.md">简体中文</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.vi.md">Tiếng Việt</a> · <a href="README.th.md">ไทย</a> · <a href="README.id.md">Bahasa Indonesia</a> · <a href="README.tl.md">Filipino</a> · <a href="README.sw.md">Kiswahili</a></p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/fr/demo-sombre.webp">
    <img src="images/fr/demo.webp" width="820" alt="Une facture glissée dans la fenêtre : l'achat est créé avec son prix et sa garantie">
  </picture>
</p>

## Sommaire

- [Présentation](#présentation)
- [Fonctions](#fonctions)
- [Installer](#installer)
- [Mode d'emploi](#mode-demploi)
- [Réglages](#réglages)
- [Formats](#formats)
- [En cas de problème](#en-cas-de-problème)
- [Vie privée et sécurité](#vie-privée-et-sécurité)
- [Questions](#questions)
- [Pour les développeurs](#pour-les-développeurs)
- [Signaler un problème](#signaler-un-problème)
- [Soutenir le projet](#soutenir-le-projet)
- [Remerciements](#remerciements)
- [Licence et mentions](#licence-et-mentions)

## Présentation

PurchaseKeeper garde une trace de ce que vous achetez : l'objet, sa facture, ses photos, sa garantie et son prix. Vous déposez une facture sur la fenêtre, l'appli la lit et crée l'achat. Tout se passe dans une seule fenêtre, et il n'y a rien d'autre à installer.

- **Automatique** : magasin, date, articles, prix et numéro de commande sont lus sur la facture, puis contrôlés au centime.
- **Prudente** : si quelque chose ne colle pas, rien n'est enregistré. L'appli montre ce qu'il faut vérifier.
- **Privée** : tout reste sur votre ordinateur, chiffré avec votre mot de passe.
- **Gratuite et ouverte** : pas de publicité, pas de compte, pas de version payante. Tout le code est ici.
- **25 langues** : du français et de l'anglais à l'arabe, l'hindi, le chinois et le japonais. La liste complète est en haut de cette page.

### Nouveautés de la version 3.6

- L'appli est disponible en **25 langues**.
- En arabe, en persan et en ourdou, toute la fenêtre se lit de droite à gauche.
- Dans les fichiers PDF, les titres et les montants ressortent mieux.

Les changements de chaque version sont sur la [page des versions](https://github.com/TGGSIO/PurchaseKeeper/releases/latest).

## Fonctions

| Factures | |
|---|---|
| Fichiers | PDF, JPG et PNG, y compris photos et captures d'écran (la lecture des images marche hors ligne) |
| Plusieurs articles | Un achat par article, avec le port et la remise répartis |
| Plusieurs factures | Un fichier qui en contient plusieurs est découpé |
| Contrôles | Total, dates, doublons. Une valeur douteuse est encadrée en orange |
| Commandes en ligne | Une capture de commande AliExpress suffit quand il n'y a pas de vraie facture |

| Achats et garanties | |
|---|---|
| Achats | Recherche, filtres, liste ou étiquettes, photos, numéros de série |
| Garanties | Date de fin de chaque objet. Celles qui se terminent bientôt sont sur l'accueil |
| Rappel | Une notification avant la fin d'une garantie, même appli fermée |
| SAV | Un dossier par panne, avec son historique et ses documents |
| Dossier de panne | Le message au magasin, la photo et la facture dans un seul PDF |
| Dossier d'assurance | Un seul PDF avec vos objets, prix, photos, numéros de série et factures d'origine. Mot de passe facultatif |
| Dépenses | Par mois et par catégorie, comparées à l'année d'avant, à exporter en CSV ou Excel |

| L'appli | |
|---|---|
| Sécurité | Mot de passe, chiffrement, clé de secours |
| Sauvegarde | Automatique à chaque démarrage, chaque semaine sur un autre disque, ou complète en un seul fichier |
| Apparence | Clair, sombre ou comme votre ordinateur |
| Langues | 25, et vous pouvez en changer quand vous voulez |
| Mises à jour | Annoncées au démarrage |

## Installer

| Ordinateur | Fichier | Il faut |
|---|---|---|
| Windows | `PurchaseKeeper.exe` | Windows 10 ou 11 (64 bits) |
| Mac avec une puce Apple (M1 ou plus récent) | `PurchaseKeeper_v3.6.0_Mac_Apple.dmg` | macOS 15 ou plus récent |
| Mac avec un processeur Intel | `PurchaseKeeper_v3.6.0_Mac_Intel.dmg` | macOS 15 ou plus récent |

Tous les fichiers sont sur la [page des versions](https://github.com/TGGSIO/PurchaseKeeper/releases/latest).

### Windows

1. Téléchargez le fichier, mettez-le dans le dossier de votre choix et ouvrez-le. Il n'y a rien à installer.
2. Choisissez un mot de passe, puis notez la clé de secours.

> **« Windows a protégé votre ordinateur » ?** C'est normal : l'appli n'est pas signée, car un certificat se paie chaque année. Cliquez sur « Informations complémentaires », puis « Exécuter quand même ».

### Mac

1. Regardez quel Mac vous avez : menu Pomme, « À propos de ce Mac ».
2. Téléchargez le fichier qui correspond et ouvrez-le.
3. Glissez PurchaseKeeper dans Applications, puis ouvrez-le depuis là.
4. macOS le bloque la première fois, car l'appli n'est pas signée par Apple. Ouvrez Réglages Système, « Confidentialité et sécurité », descendez et cliquez sur « Ouvrir quand même ».
5. Choisissez un mot de passe, puis notez la clé de secours.

> **Gardez votre clé de secours.** Sans le mot de passe et sans cette clé, personne ne peut ouvrir vos données, pas même l'auteur de l'appli.

L'appli démarre dans la langue de votre ordinateur. Pour en changer, cliquez sur les deux lettres en bas à gauche et choisissez votre langue.

### Vérifier le fichier téléchargé

L'empreinte SHA-256 de chaque fichier est sur la page de sa version. Pour la comparer avec la vôtre :

```powershell
Get-FileHash .\PurchaseKeeper.exe
```

```bash
shasum -a 256 PurchaseKeeper_v3.6.0_Mac_Apple.dmg
```

### Mettre à jour

L'appli cherche une nouvelle version à chaque démarrage. Si vous cliquez sur **Plus tard**, elle ne reparle plus de cette version pendant une semaine. Sous Windows, cliquez sur **Installer** : elle se ferme, se met à jour et se rouvre. Sur Mac, elle ouvre la page de téléchargement : glissez la nouvelle appli dans Applications. Vos données ne changent pas.

Les versions 3.1 et plus anciennes, et la toute première 3.2.0, ne savent pas le faire : remplacez vous-même le fichier par le nouveau, une seule fois.

### Désinstaller

- **Windows** : supprimez `PurchaseKeeper.exe`.
- **Mac** : glissez PurchaseKeeper du dossier Applications vers la corbeille.

Vos données restent sur votre ordinateur : pour les effacer, supprimez le dossier indiqué dans [Où sont mes données](#où-sont-mes-données).

## Mode d'emploi

### Ajouter une facture

1. Glissez un ou plusieurs fichiers dans la fenêtre, collez-les (Ctrl+V, ou Cmd+V sur Mac), ou cliquez sur **Ajouter une facture**.
2. **Tout est bon** : l'achat est créé. Vous pouvez le voir, le corriger ou l'annuler.
3. **Quelque chose cloche** : la facture va dans **À vérifier**, et sa page montre les champs à contrôler à côté du document.

<p align="center"><img src="images/fr/verification.webp" width="760" alt="Une facture douteuse : le total faux est encadré en orange, puis corrigé et enregistré"></p>

### Retrouver un achat

**Achats** montre tout. Cherchez par nom, magasin ou numéro de série, filtrez par catégorie, magasin ou année, et choisissez la liste ou les étiquettes. Cliquez sur un achat pour ouvrir sa fiche : détails, garantie et notes, photos et factures.

<p align="center"><img src="images/fr/recherche.webp" width="760" alt="Recherche d'un achat, puis passage en étiquettes"></p>

### Suivre les garanties et les pannes

**Garanties** montre combien de temps chaque objet est encore couvert : 2 ans pour du neuf, 1 an pour de l'occasion, à partir de la livraison, ou plus si le magasin offre davantage. Si un objet tombe en panne, ouvrez un dossier dans **Dossiers SAV**.

Dans **Réglages**, **Prévenir avant la fin** affiche une notification 1 semaine, 1 mois ou 3 mois avant, à l'ouverture de votre session, même appli fermée. C'est éteint tant que vous n'avez pas choisi de délai.

<p align="center"><img src="images/fr/garanties.webp" width="760" alt="Les garanties triées par date de fin, puis les dossiers SAV"></p>

### Si ça tombe en panne

1. Ouvrez l'achat et cliquez sur **Si ça tombe en panne**.
2. Écrivez ce qui ne va pas. Le message pour le magasin est prêt, avec les dates et les numéros.
3. Cliquez sur **Copier le message**, ou sur **Créer le dossier PDF…** pour réunir le message, la photo et la facture dans un seul PDF.

<p align="center"><img src="images/fr/panne.webp" width="760" alt="Écrire ce qui ne va pas, puis créer le PDF pour le magasin"></p>

### Préparer un dossier pour l'assurance

Dans **Achats**, cliquez sur **Dossier d'assurance**. Un seul PDF réunit tout ce que vous avez, avec les prix, les photos, les numéros de série et les factures d'origine. Cliquez sur **Choisir** pour ne garder que certains objets, par exemple après un vol. L'appli montre aussi ce qui manque, et vous pouvez ajouter un mot de passe.

Gardez une copie ailleurs que chez vous.

<p align="center"><img src="images/fr/assurance.webp" width="760" alt="Créer le dossier d'assurance, puis le PDF s'ouvre"></p>

### Voir ses dépenses

**Dépenses** montre chaque mois et chaque catégorie. **Exporter** crée un fichier CSV ou Excel.

<p align="center"><img src="images/fr/depenses.webp" width="760" alt="Les dépenses par mois et par catégorie, puis le menu d'export"></p>

### Sauvegarder

Dans **Réglages**, **Copie sur un autre disque** fait une sauvegarde complète chaque semaine dans le dossier choisi, quand l'appli est ouverte et le disque branché. Les 8 dernières sont gardées. **Sauvegarde complète** crée un seul fichier avec tout. **Restaurer une sauvegarde** le remet en place : il faut le mot de passe que vous aviez en faisant la sauvegarde, ou sa clé de secours.

Une sauvegarde faite sous Windows peut être restaurée sur un Mac, et inversement.

### IA locale (facultatif)

Avec [Ollama](https://ollama.com) sur votre ordinateur, l'appli peut aussi proposer la marque, le modèle et la catégorie d'un objet. Installez-le, puis lancez `ollama pull gemma3:4b`. Les propositions sont marquées « supposé » tant que vous ne les avez pas confirmées. Sans Ollama, tout le reste marche pareil.

### Raccourcis

| Action | Comment |
|---|---|
| Ajouter des factures | Déposer les fichiers sur la fenêtre, ou Ctrl+V (Cmd+V sur un Mac) |
| Se déplacer dans une liste ou un menu | Flèches haut et bas |
| Ouvrir l'achat choisi, ou confirmer | Enter |
| Fermer un panneau ou un menu | Esc |
| Agrandir un document | Ctrl (Cmd sur un Mac) avec la molette de la souris |

## Réglages

Les boutons du thème et de la langue sont aussi en bas à gauche de la fenêtre. Vos achats ne sont pas traduits.

<p align="center"><img src="images/fr/reglages.webp" width="760" alt="Le bouton du thème, puis celui de la langue, en bas à gauche"></p>

| Réglage | À quoi il sert | Au départ |
|---|---|---|
| **Thème** | Clair, sombre ou comme votre ordinateur | Sombre |
| **Langue** | L'appli se rouvre dans la langue choisie | Celle de l'ordinateur |
| **Prévenir avant la fin** | Notification 1 semaine, 1 mois ou 3 mois avant la fin d'une garantie | Jamais |
| **Créer les achats automatiquement** | Éteint, vous vérifiez chaque facture vous-même | Activé |
| **Moyen de paiement par défaut** | Utilisé quand la facture ne dit pas comment vous avez payé | Aucun |
| **« Lot de 4 » sur la facture** | Une fiche avec la quantité, ou une fiche par objet | Une fiche avec la quantité |
| **Verrouiller automatiquement après** | Redemande le mot de passe quand vous êtes absent | 15 minutes |
| **Clé de secours** | Crée une nouvelle clé. L'ancienne ne marche plus | |
| **Dossier des données** | Déplace vos données dans un autre dossier | |
| **Copie sur un autre disque** | Une sauvegarde complète chaque semaine | Désactivé |
| **Importer des achats** | Ajoute des achats depuis un fichier CSV | |
| **Chercher à chaque démarrage** | Cherche une nouvelle version de l'appli | Activé |

## Formats

| Factures | Bon à savoir |
|---|---|
| PDF | Le meilleur choix : le texte est lu directement |
| JPG, PNG, PDF scanné | Lu par reconnaissance de texte. L'image doit être nette et droite |

| Fichiers créés par l'appli | Formats |
|---|---|
| Dossier d'assurance | PDF, avec ou sans mot de passe |
| Dossier de panne | PDF |
| Dépenses | CSV ou Excel, avec ou sans mot de passe |
| Sauvegarde complète | ZIP, chiffré |

## En cas de problème

| Problème | Solution |
|---|---|
| Une facture est mal lue | Corrigez-la sur sa page avant de valider. Un PDF net du magasin marche mieux qu'une photo |
| L'appli dit qu'une facture est déjà importée | Rien n'a été créé en double : l'achat est déjà dans l'appli |
| Mot de passe oublié | Sur l'écran de verrouillage, utilisez votre clé de secours |
| La sauvegarde de la semaine est en retard | Branchez le disque choisi et laissez l'appli ouverte un moment |
| Pas de rappel sous Windows | Vérifiez que PurchaseKeeper est autorisé dans Paramètres, « Applications », « Démarrage » |
| Pas de rappel sur Mac | Vérifiez que PurchaseKeeper est autorisé dans Réglages Système, « Général », « Ouverture » |
| L'appli ne trouve pas de mise à jour | Vérifiez votre connexion, ou regardez la [page des versions](https://github.com/TGGSIO/PurchaseKeeper/releases/latest) |

Si le problème continue, [signalez-le](#signaler-un-problème).

## Vie privée et sécurité

PurchaseKeeper ne collecte rien : pas de compte, pas de statistiques, pas de publicité. Vos achats, vos factures et vos photos ne sont jamais envoyés. L'appli ne contacte que ces services :

| Service | Pourquoi | Quand |
|---|---|---|
| GitHub | Pour chercher les mises à jour. Comme tout site, il voit votre adresse IP | À chaque ouverture de l'appli, désactivable |
| Ollama | Pour proposer une marque ou une catégorie, sur votre propre ordinateur | Seulement si vous l'avez installé |

- La base, les factures, les photos et les sauvegardes sont chiffrées (AES-256-GCM). La clé est protégée par votre mot de passe (Argon2id).
- Le mot de passe n'est écrit nulle part.
- Si vous activez le rappel, les dates de fin de vos garanties sont gardées en clair dans `config.json`, sans nom ni prix : la notification s'affiche avant que vous tapiez votre mot de passe. PurchaseKeeper est aussi ajouté aux programmes qui démarrent avec l'ordinateur.
- Le journal d'erreurs ne contient que le type d'erreur et l'endroit du programme, jamais vos données.
- Les fichiers PDF, CSV et Excel sont lisibles par toute personne qui les a, sauf si vous leur donnez un mot de passe.

Le chiffrement n'a pas été contrôlé par un expert indépendant.

### Où sont mes données

- **Windows** : `%LOCALAPPDATA%\PurchaseKeeper`. Si vous aviez la version 3.1 ou plus ancienne, vos données restent dans `%LOCALAPPDATA%\InventaireDepenses`.
- **Mac**: `~/Library/Application Support/PurchaseKeeper`

Vous pouvez choisir un autre dossier dans **Réglages**.

| Élément | Contenu |
|---|---|
| `inventaire.db` | Achats, garanties, dépenses |
| `securite.json` | Ce qu'il faut pour ouvrir vos données avec votre mot de passe. Ne le supprimez pas |
| `factures`, `photos`, `pieces` | Vos fichiers, chiffrés |
| `sauvegardes` | La base à chacun des 14 derniers démarrages |

## Questions

<details>
<summary>Est-ce vraiment gratuit ?</summary>

Oui. Il n'y a ni publicité ni rien à acheter.

Les dons sont libres et ne débloquent rien.

</details>

<details>
<summary>Lit-elle les factures étrangères ?</summary>

Elle est faite pour les factures françaises, en euros. Les autres peuvent être mal lues : vérifiez-les avant de valider.

</details>

<details>
<summary>Pourquoi mon antivirus ou Windows affiche un avertissement ?</summary>

Parce que l'appli n'est pas signée et que peu de gens l'ont encore téléchargée. Vous pouvez lire tout le code ici, fabriquer l'appli vous-même, ou comparer l'empreinte de votre fichier avec celle de la page de la version.

</details>

<details>
<summary>Y a-t-il une version pour Android, iPhone ou Linux ?</summary>

Non, seulement pour Windows et Mac.

</details>

<details>
<summary>Puis-je l'utiliser sur deux ordinateurs ?</summary>

Oui, mais ils ne partagent pas leurs données. Pour tout déplacer, faites une sauvegarde complète sur l'un et restaurez-la sur l'autre.

</details>

<details>
<summary>Puis-je changer de langue plus tard ?</summary>

Oui. Cliquez sur les deux lettres en bas à gauche de la fenêtre. L'appli se rouvre dans la nouvelle langue.

</details>

## Pour les développeurs

L'appli est écrite en Python. Sa fenêtre est faite avec [Qt for Python](https://www.qt.io/qt-for-python).

```mermaid
flowchart LR
  I["Facture<br>PDF, JPG, PNG"] --> L["Lecture du texte"]
  L --> C["Contrôles"]
  C -->|"tout correspond"| A["Achat et garantie"]
  C -->|"un doute"| V["À vérifier"]
  V -->|"corrigé"| A
  A --> D["Base chiffrée"]
```

### Lancer depuis le code

Il faut Python 3.14, la version utilisée pour fabriquer l'appli.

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

Pour l'essayer avec des données d'exemple :

```powershell
# Windows
$env:INVENTAIRE_DOSSIER = "$env:TEMP\inventaire_essai"
.venv\Scripts\python main.py --demo
```

```bash
# Mac
INVENTAIRE_DOSSIER=/tmp/inventaire_essai .venv/bin/python main.py --demo
```

### Fabriquer l'appli

| Commande | Résultat |
|---|---|
| `.venv\Scripts\python construire.py` | Lance les tests, fabrique le `.exe`, l'essaie, puis le met dans `dist\` |
| `bash construire_mac.sh` | L'appli Mac et son fichier `.dmg`, sur un Mac |
| `.venv\Scripts\python outils\creer_factures_exemple.py` | Crée des factures inventées pour essayer |

### Tests

`lancer_tests.bat` lance plus de 700 tests : lecture des factures, garanties, chiffrement, sauvegardes, fichiers PDF, langues et interface. Ils utilisent des dossiers temporaires : vos données ne sont pas touchées.

La version Mac est fabriquée et testée sur les Mac de GitHub, par `.github/workflows/mac.yml`.

### Organisation du projet

```
main.py                    point d'entrée
construire.py              fabrique le .exe
construire_mac.sh          fabrique l'appli Mac
inventaire/                base, règles, sécurité, sauvegardes
inventaire/factures/       lecture et contrôle des factures
inventaire/langues/        traductions
inventaire/ia/             IA locale, facultative
inventaire/ui/             l'interface
inventaire/simulateurs/    faux services et fausses factures pour les tests
ressources/                icône, police, images, données de reconnaissance de texte
tests/                     tests automatiques
```

Le code et ses commentaires sont en français. Quelques parties, comme le suivi de colis, ne sont plus affichées dans l'appli.

### Ajouter une langue

1. Copiez `inventaire/langues/es.py` et traduisez ses textes.
2. Ajoutez la langue à `LANGUES`, `_WINDOWS` et `_embarquer` dans `inventaire/langues/__init__.py`.
3. Lancez `python -m pytest tests/test_langues.py` : il signale les textes oubliés.

## Signaler un problème

Ouvrez un [ticket](https://github.com/TGGSIO/PurchaseKeeper/issues) et donnez :

- votre version de PurchaseKeeper et de Windows ou macOS ;
- ce que vous avez fait, et ce qui s'est passé.

Ne publiez jamais une vraie facture, votre mot de passe ni votre clé de secours.

Les corrections de traduction sont aussi les bienvenues : aucune n'a encore été relue par une personne dont c'est la langue.

## Soutenir le projet

PurchaseKeeper est gratuit, que vous fassiez un don ou non. S'il vous est utile, vous pouvez soutenir son développement :

- [GitHub Sponsors](https://github.com/sponsors/TGGSIO) : avec un compte GitHub
- [Ko-fi](https://ko-fi.com/tggsio) : sans compte

## Remerciements

| Projet | Rôle | Licence |
|---|---|---|
| [Qt for Python](https://www.qt.io/qt-for-python) | La fenêtre | LGPL |
| [PyMuPDF](https://github.com/pymupdf/PyMuPDF) | Lecture des PDF | AGPL |
| [Tesseract](https://github.com/tesseract-ocr/tesseract), [tesserocr](https://github.com/sirfz/tesserocr) | Lecture des images | Apache 2.0, MIT |
| [cryptography](https://cryptography.io) | Chiffrement | Apache 2.0, BSD |
| [openpyxl](https://openpyxl.readthedocs.io) | Fichiers Excel | MIT |
| [Inter](https://rsms.me/inter/) | Police | OFL |

## Licence et mentions

Le code est sous [licence MIT](../LICENSE). L'appli à télécharger contient aussi PyMuPDF, sous licence AGPL : si vous distribuez l'appli, ou une version modifiée, vous devez aussi rendre tout son code source disponible.

Les dates de garantie sont des rappels, pas des conseils juridiques. PurchaseKeeper n'est pas lié aux magasins et aux marques cités ici. Les achats et les factures visibles sur les images sont des exemples inventés.
