<p align="center"><img src="logo.png" width="120" alt=""></p>

<h1 align="center">PurchaseKeeper</h1>

<p align="center">Upuść fakturę, a aplikacja zapisze zakup, cenę i gwarancję.<br>Darmowa aplikacja na Windows i Mac. Bez reklam i bez konta.</p>

<p align="center">
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="images/pl/button-windows.svg" height="46" alt="Pobierz na Windows"></a>
  &nbsp;
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="images/pl/button-mac.svg" height="46" alt="Pobierz na Maca"></a>
</p>

<p align="center"><a href="https://github.com/TGGSIO/PurchaseKeeper/releases/tag/v3.6.0-rust-beta">Wersja w Ruście na Windows (beta)</a></p>

<p align="center">
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="https://img.shields.io/github/v/release/TGGSIO/PurchaseKeeper?color=0071e3&amp;style=flat-square&amp;labelColor=3a3a3c&amp;label=version" alt="wersja"></a>
  <a href="../LICENSE"><img src="https://img.shields.io/badge/_-MIT-0071e3?color=0071e3&amp;style=flat-square&amp;labelColor=3a3a3c&amp;label=license" alt="licencja MIT"></a>
</p>

<p align="center"><a href="../README.md">English</a> · <a href="README.fr.md">Français</a> · <a href="README.es.md">Español</a> · <a href="README.de.md">Deutsch</a> · <a href="README.it.md">Italiano</a> · <a href="README.pt.md">Português</a> · <a href="README.nl.md">Nederlands</a> · <b>Polski</b> · <a href="README.tr.md">Türkçe</a> · <a href="README.ru.md">Русский</a> · <a href="README.uk.md">Українська</a> · <a href="README.ar.md">العربية</a>‎ · <a href="README.fa.md">فارسی</a>‎ · <a href="README.ur.md">اردو</a>‎ · <a href="README.hi.md">हिन्दी</a> · <a href="README.bn.md">বাংলা</a> · <a href="README.ta.md">தமிழ்</a> · <a href="README.zh.md">简体中文</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.vi.md">Tiếng Việt</a> · <a href="README.th.md">ไทย</a> · <a href="README.id.md">Bahasa Indonesia</a> · <a href="README.tl.md">Filipino</a> · <a href="README.sw.md">Kiswahili</a></p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/pl/demo-sombre.webp">
    <img src="images/pl/demo.webp" width="820" alt="Upuszczenie faktury na okno: zakup powstaje z ceną i gwarancją">
  </picture>
</p>

## Spis treści

- [O programie](#o-programie)
- [Funkcje](#funkcje)
- [Instalacja](#instalacja)
- [Poradnik](#poradnik)
- [Ustawienia](#ustawienia)
- [Formaty](#formaty)
- [Rozwiązywanie problemów](#rozwiązywanie-problemów)
- [Prywatność i bezpieczeństwo](#prywatność-i-bezpieczeństwo)
- [Pytania](#pytania)
- [Dla programistów](#dla-programistów)
- [Zgłaszanie problemu](#zgłaszanie-problemu)
- [Wsparcie projektu](#wsparcie-projektu)
- [Podziękowania](#podziękowania)
- [Licencja i informacje prawne](#licencja-i-informacje-prawne)

## O programie

PurchaseKeeper pamięta, co kupujesz: przedmiot, fakturę, zdjęcia, gwarancję i cenę. Upuszczasz fakturę na okno, aplikacja ją odczytuje i tworzy zakup. Wszystko dzieje się w jednym oknie i nie trzeba instalować nic więcej.

- **Automatyczna**: sklep, data, pozycje, ceny i numer zamówienia są odczytywane z faktury i sprawdzane co do grosza.
- **Ostrożna**: jeśli coś się nie zgadza, nic nie zostaje zapisane. Aplikacja pokazuje, co sprawdzić.
- **Prywatna**: wszystko zostaje na Twoim komputerze, zaszyfrowane Twoim hasłem.
- **Darmowy i otwarty**: bez reklam, bez konta, bez wersji płatnej. Cały kod jest tutaj.
- **25 języków**: od polskiego i angielskiego po arabski, hindi, chiński i japoński. Pełna lista jest na górze tej strony.

### Nowości w wersji 3.6

- Aplikacja jest dostępna w **25 językach**.
- Po arabsku, persku i w urdu całe okno czyta się od prawej do lewej.
- W plikach PDF tytuły i kwoty lepiej się wyróżniają.

Lista zmian w każdej wersji jest na [stronie wydań](https://github.com/TGGSIO/PurchaseKeeper/releases/latest).

## Funkcje

| Faktury | |
|---|---|
| Pliki | PDF, JPG i PNG, także zdjęcia i zrzuty ekranu (rozpoznawanie tekstu działa bez internetu) |
| Kilka pozycji | Jeden zakup na pozycję, z podziałem kosztów dostawy i rabatów |
| Kilka faktur | Plik, który zawiera więcej niż jedną, jest dzielony |
| Kontrole | Suma, daty, duplikaty. Wątpliwa wartość ma pomarańczową ramkę |
| Zamówienia z platform handlowych | Zrzut ekranu zamówienia z AliExpress wystarczy, gdy nie ma prawdziwej faktury |

| Zakupy i gwarancje | |
|---|---|
| Zakupy | Wyszukiwanie, filtry, lista lub karty, zdjęcia, numery seryjne |
| Gwarancje | Data końca dla każdego przedmiotu, a te kończące się wkrótce na stronie głównej |
| Przypomnienie | Powiadomienie przed końcem gwarancji, nawet gdy aplikacja jest zamknięta |
| Naprawy | Osobna sprawa dla każdej usterki, z historią i dokumentami |
| Zgłoszenie usterki | Wiadomość do sklepu, zdjęcie i faktura w jednym PDF |
| Plik dla ubezpieczyciela | Jeden PDF z przedmiotami, cenami, zdjęciami, numerami seryjnymi i oryginalnymi fakturami. Hasło opcjonalne |
| Wydatki | Według miesięcy i kategorii, w porównaniu z poprzednim rokiem, z eksportem do CSV lub Excela |

| Aplikacja | |
|---|---|
| Bezpieczeństwo | Hasło, szyfrowanie, klucz odzyskiwania |
| Kopia zapasowa | Automatyczna przy każdym uruchomieniu, co tydzień na innym dysku albo pełna w jednym pliku |
| Wygląd | Jasny, ciemny lub jak w komputerze |
| Języki | 25, można je zmienić w każdej chwili |
| Aktualizacje | Aplikacja informuje o nich przy uruchomieniu |

## Instalacja

| Komputer | Plik | Wymagania |
|---|---|---|
| Windows | `PurchaseKeeper.exe` | Windows 10 lub 11 (64-bitowy) |
| Mac z układem Apple (M1 lub nowszy) | `PurchaseKeeper_v3.6.0_Mac_Apple.dmg` | macOS 15 lub nowszy |
| Mac z procesorem Intel | `PurchaseKeeper_v3.6.0_Mac_Intel.dmg` | macOS 15 lub nowszy |

Wszystkie pliki są na [stronie wydań](https://github.com/TGGSIO/PurchaseKeeper/releases/latest).

### Windows

1. Pobierz plik, umieść go w dowolnym folderze i otwórz. Nie trzeba nic instalować.
2. Wybierz hasło, a potem zapisz klucz odzyskiwania.

> **"System Windows ochronił ten komputer"?** To normalne: aplikacja nie jest podpisana, bo certyfikat kosztuje co roku. Kliknij "Więcej informacji", a potem "Uruchom mimo to".

### Mac

1. Sprawdź, jaki masz Mac: menu Apple, "Ten Mac".
2. Pobierz odpowiedni plik i otwórz go.
3. Przeciągnij PurchaseKeeper do folderu Aplikacje, a potem otwórz go stamtąd.
4. macOS zablokuje go za pierwszym razem, bo aplikacja nie jest podpisana przez Apple. Otwórz Ustawienia systemowe, "Prywatność i ochrona", przewiń w dół i kliknij "Otwórz mimo to".
5. Wybierz hasło, a potem zapisz klucz odzyskiwania.

> **Zachowaj klucz odzyskiwania.** Bez hasła i bez tego klucza nikt nie otworzy Twoich danych, nawet autor aplikacji.

Aplikacja uruchamia się w języku komputera. Aby go zmienić, kliknij dwie litery w lewym dolnym rogu i wybierz swój język.

### Sprawdzanie pobranego pliku

Odcisk SHA-256 każdego pliku jest na stronie jego wydania. Aby porównać go ze swoim:

```powershell
Get-FileHash .\PurchaseKeeper.exe
```

```bash
shasum -a 256 PurchaseKeeper_v3.6.0_Mac_Apple.dmg
```

### Aktualizacja

Aplikacja szuka nowej wersji przy każdym uruchomieniu. Jeśli klikniesz **Później**, przez tydzień nie wspomni o tej wersji. W Windows kliknij **Zainstaluj**: aplikacja zamknie się, zaktualizuje i otworzy ponownie. Na Macu otwiera stronę pobierania: przeciągnij nową aplikację do folderu Aplikacje. Twoje dane się nie zmieniają.

Wersje 3.1 i starsze oraz pierwsza 3.2.0 tego nie mają: raz zastąp plik nowym samodzielnie.

### Odinstalowanie

- **Windows**: usuń `PurchaseKeeper.exe`.
- **Mac**: przeciągnij PurchaseKeeper z folderu Aplikacje do Kosza.

Twoje dane zostają na komputerze: aby je skasować, usuń folder podany w części [Gdzie co jest zapisane](#gdzie-co-jest-zapisane).

## Poradnik

### Dodaj fakturę

1. Upuść jeden lub kilka plików na okno, wklej je (Ctrl+V lub Cmd+V na Macu) albo kliknij **Dodaj fakturę**.
2. **Wszystko się zgadza**: zakup zostaje utworzony. Możesz go otworzyć, poprawić lub cofnąć.
3. **Coś się nie zgadza**: faktura trafia do **Do sprawdzenia**, a jej strona pokazuje pola do sprawdzenia obok dokumentu.

<p align="center"><img src="images/pl/verification.webp" width="760" alt="Wątpliwa faktura: błędna suma ma pomarańczową ramkę, potem zostaje poprawiona i zapisana"></p>

### Znajdź zakup

**Zakupy** pokazuje wszystko. Szukaj po nazwie, sklepie lub numerze seryjnym, filtruj według kategorii, sklepu lub roku i wybierz listę albo karty. Kliknij zakup, aby go otworzyć: szczegóły, gwarancja i notatki, zdjęcia i faktury.

<p align="center"><img src="images/pl/recherche.webp" width="760" alt="Wyszukiwanie zakupu, potem przejście na karty"></p>

### Pilnuj gwarancji i napraw

**Gwarancje** pokazuje, jak długo każdy przedmiot jest jeszcze objęty ochroną: 2 lata dla nowego, 1 rok dla używanego, licząc od dostawy, albo dłużej, jeśli sklep daje więcej. Gdy coś się zepsuje, otwórz sprawę w **Naprawy**.

W części **Ustawienia** opcja **Uprzedź przed końcem** pokazuje powiadomienie 1 tydzień, 1 miesiąc lub 3 miesiące wcześniej, gdy logujesz się do komputera, nawet przy zamkniętej aplikacji. Jest wyłączona, dopóki nie wybierzesz terminu.

<p align="center"><img src="images/pl/garanties.webp" width="760" alt="Gwarancje według daty końca, potem naprawy"></p>

### Gdy się zepsuje

1. Otwórz zakup i kliknij **Gdy się zepsuje**.
2. Napisz, co się stało. Wiadomość do sklepu jest gotowa, z datami i numerami.
3. Kliknij **Kopiuj wiadomość** albo **Utwórz plik PDF…**, aby mieć wiadomość, zdjęcie i fakturę w jednym PDF.

<p align="center"><img src="images/pl/panne.webp" width="760" alt="Opis usterki, potem utworzenie PDF dla sklepu"></p>

### Przygotuj dokumenty dla ubezpieczyciela

W części **Zakupy** kliknij **Plik dla ubezpieczyciela**. Jeden PDF zawiera wszystko, co masz, z cenami, zdjęciami, numerami seryjnymi i oryginalnymi fakturami. Kliknij **Wybierz**, aby dodać tylko niektóre przedmioty, na przykład po kradzieży. Aplikacja pokazuje też, czego brakuje, i możesz dodać hasło.

Trzymaj jedną kopię poza domem.

<p align="center"><img src="images/pl/assurance.webp" width="760" alt="Tworzenie dokumentów dla ubezpieczyciela, potem otwiera się PDF"></p>

### Zobacz swoje wydatki

**Wydatki** pokazuje każdy miesiąc i każdą kategorię. **Eksportuj** tworzy plik CSV lub Excel.

<p align="center"><img src="images/pl/depenses.webp" width="760" alt="Wydatki według miesięcy i kategorii, potem menu eksportu"></p>

### Rób kopie zapasowe

W części **Ustawienia** opcja **Kopia na innym dysku** co tydzień robi pełną kopię w wybranym folderze, gdy aplikacja jest otwarta, a dysk podłączony. Zachowywanych jest 8 ostatnich. **Pełna kopia zapasowa** tworzy jeden plik ze wszystkim. **Przywróć kopię zapasową** przywraca dane: potrzebne jest hasło z chwili tworzenia kopii albo jej klucz odzyskiwania.

Kopię z Windows można przywrócić na Macu i odwrotnie.

### Lokalna AI (opcjonalnie)

Z [Ollama](https://ollama.com) na komputerze aplikacja może też zaproponować markę, model i kategorię przedmiotu. Zainstaluj ją, a potem uruchom `ollama pull gemma3:4b`. Propozycje mają oznaczenie "przypuszczenie", dopóki ich nie potwierdzisz. Bez Ollama cała reszta działa tak samo.

### Skróty

| Działanie | Jak |
|---|---|
| Dodaj faktury | Upuść pliki na okno albo Ctrl+V (Cmd+V na Macu) |
| Poruszanie się po liście lub menu | Strzałki w górę i w dół |
| Otwórz wybrany zakup lub potwierdź | Enter |
| Zamknij panel lub menu | Esc |
| Powiększ dokument | Ctrl (Cmd na Macu) z kółkiem myszy |

## Ustawienia

Przyciski motywu i języka są też w lewym dolnym rogu okna. Twoje zakupy nie są tłumaczone.

<p align="center"><img src="images/pl/reglages.webp" width="760" alt="Przycisk motywu, potem języka, w lewym dolnym rogu"></p>

| Ustawienie | Co robi | Na początku |
|---|---|---|
| **Motyw** | Jasny, ciemny lub jak w komputerze | Ciemny |
| **Język** | Aplikacja otwiera się ponownie w wybranym języku | Język komputera |
| **Uprzedź przed końcem** | Powiadomienie 1 tydzień, 1 miesiąc lub 3 miesiące przed końcem gwarancji | Nigdy |
| **Twórz zakupy automatycznie** | Po wyłączeniu każdą fakturę sprawdzasz samodzielnie | Włączone |
| **Domyślna metoda płatności** | Używana, gdy faktura nie mówi, jak zapłacono | Brak |
| **„Zestaw 4” na fakturze** | Jedna karta z ilością albo jedna karta na przedmiot | Jedna karta z ilością |
| **Blokuj automatycznie po** | Prosi ponownie o hasło, gdy Cię nie ma | 15 minut |
| **Klucz odzyskiwania** | Tworzy nowy klucz. Stary przestaje działać | |
| **Folder danych** | Przenosi dane do innego folderu | |
| **Kopia na innym dysku** | Pełna kopia co tydzień | Wyłączone |
| **Importuj zakupy** | Dodaje zakupy z pliku CSV | |
| **Sprawdzaj przy każdym uruchomieniu** | Szuka nowej wersji aplikacji | Włączone |

## Formaty

| Faktury | Warto wiedzieć |
|---|---|
| PDF | Najlepszy wybór: tekst jest odczytywany bezpośrednio |
| JPG, PNG, zeskanowany PDF | Odczyt przez rozpoznawanie tekstu. Obraz musi być ostry i prosty |

| Pliki tworzone przez aplikację | Formaty |
|---|---|
| Plik dla ubezpieczyciela | PDF, z hasłem lub bez |
| Zgłoszenie usterki | PDF |
| Wydatki | CSV lub Excel, z hasłem lub bez |
| Pełna kopia zapasowa | ZIP, zaszyfrowany |

## Rozwiązywanie problemów

| Problem | Rozwiązanie |
|---|---|
| Faktura jest źle odczytana | Popraw ją na jej stronie przed zatwierdzeniem. Wyraźny PDF ze sklepu działa lepiej niż zdjęcie |
| Aplikacja mówi, że faktura jest już zaimportowana | Nic nie powstało podwójnie: zakup jest już w aplikacji |
| Nie pamiętam hasła | Na ekranie blokady użyj klucza odzyskiwania |
| Cotygodniowa kopia się spóźnia | Podłącz wybrany dysk i zostaw aplikację na chwilę otwartą |
| Brak przypomnienia w Windows | Sprawdź, czy PurchaseKeeper jest dozwolony w Ustawieniach, "Aplikacje", "Autostart" |
| Brak przypomnienia na Macu | Sprawdź, czy PurchaseKeeper jest dozwolony w Ustawieniach systemowych, "Ogólne", "Rzeczy otwierane podczas logowania" |
| Aplikacja nie znajduje aktualizacji | Sprawdź połączenie z internetem albo zajrzyj na [stronę wydań](https://github.com/TGGSIO/PurchaseKeeper/releases/latest) |

Jeśli problem pozostaje, [zgłoś go](#zgłaszanie-problemu).

## Prywatność i bezpieczeństwo

PurchaseKeeper niczego nie zbiera: bez konta, bez statystyk, bez reklam. Twoje zakupy, faktury i zdjęcia nigdy nie są wysyłane. Aplikacja łączy się tylko z tymi usługami:

| Usługa | Po co | Kiedy |
|---|---|---|
| GitHub | Aby szukać aktualizacji. Jak każda strona, widzi Twój adres IP | Przy każdym otwarciu aplikacji, można wyłączyć |
| Ollama | Aby zaproponować markę lub kategorię, na Twoim własnym komputerze | Tylko jeśli ją zainstalujesz |

- Baza danych, faktury, zdjęcia i kopie są zaszyfrowane (AES-256-GCM). Klucz chroni Twoje hasło (Argon2id).
- Hasło nie jest nigdzie zapisane.
- Jeśli włączysz przypomnienie, daty końca gwarancji są przechowywane bez szyfrowania w `config.json`, bez nazw i cen: powiadomienie pojawia się, zanim wpiszesz hasło. PurchaseKeeper jest też dodawany do programów uruchamianych razem z komputerem.
- Dziennik błędów zawiera tylko rodzaj błędu i jego miejsce w programie, nigdy Twoje dane.
- Pliki PDF, CSV i Excel może przeczytać każdy, kto je ma, chyba że nadasz im hasło.

Szyfrowania nie sprawdził niezależny ekspert.

### Gdzie co jest zapisane

- **Windows**: `%LOCALAPPDATA%\PurchaseKeeper`. Jeśli była używana wersja 3.1 lub starsza, dane pozostają w `%LOCALAPPDATA%\InventaireDepenses`.
- **Mac**: `~/Library/Application Support/PurchaseKeeper`

Inny folder można wybrać w części **Ustawienia**.

| Element | Zawartość |
|---|---|
| `inventaire.db` | Zakupy, gwarancje, wydatki |
| `securite.json` | To, co potrzebne do otwarcia danych hasłem. Nie usuwaj |
| `factures`, `photos`, `pieces` | Twoje pliki, zaszyfrowane |
| `sauvegardes` | Baza danych z każdego z ostatnich 14 uruchomień |

## Pytania

<details>
<summary>Czy to naprawdę darmowe?</summary>

Tak. Nie ma reklam ani niczego do kupienia.

Datki są dobrowolne i niczego nie odblokowują.

</details>

<details>
<summary>Czy odczytuje faktury, które nie są po francusku?</summary>

Powstała dla faktur francuskich, w euro. Inne mogą być źle odczytane: sprawdź je przed zatwierdzeniem.

</details>

<details>
<summary>Dlaczego antywirus lub Windows pokazuje ostrzeżenie?</summary>

Bo aplikacja nie jest podpisana i na razie pobrało ją niewiele osób. Możesz przeczytać tu cały kod, zbudować aplikację samodzielnie albo porównać odcisk pliku z tym na stronie wydania.

</details>

<details>
<summary>Czy jest wersja na Androida, iPhone'a lub Linuksa?</summary>

Nie, tylko na Windows i Mac.

</details>

<details>
<summary>Czy mogę używać jej na dwóch komputerach?</summary>

Tak, ale nie dzielą one danych. Aby przenieść wszystko, zrób pełną kopię na jednym i przywróć ją na drugim.

</details>

<details>
<summary>Czy mogę później zmienić język?</summary>

Tak. Kliknij dwie litery w lewym dolnym rogu okna. Aplikacja otworzy się ponownie w nowym języku.

</details>

## Dla programistów

Aplikacja jest napisana w Pythonie. Jej okno powstało z [Qt for Python](https://www.qt.io/qt-for-python).

```mermaid
flowchart LR
  I["Faktura<br>PDF, JPG, PNG"] --> L["Odczyt tekstu"]
  L --> C["Kontrole"]
  C -->|"wszystko się zgadza"| A["Zakup i gwarancja"]
  C -->|"wątpliwość"| V["Do sprawdzenia"]
  V -->|"poprawiono"| A
  A --> D["Zaszyfrowana baza danych"]
```

### Uruchamianie ze źródeł

Potrzebny jest Python 3.14, wersja użyta do zbudowania aplikacji.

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

Aby wypróbować ją z przykładowymi danymi:

```powershell
# Windows
$env:INVENTAIRE_DOSSIER = "$env:TEMP\inventaire_essai"
.venv\Scripts\python main.py --demo
```

```bash
# Mac
INVENTAIRE_DOSSIER=/tmp/inventaire_essai .venv/bin/python main.py --demo
```

### Budowanie aplikacji

| Polecenie | Wynik |
|---|---|
| `.venv\Scripts\python construire.py` | Uruchamia testy, buduje `.exe`, próbuje go i umieszcza w `dist\` |
| `bash construire_mac.sh` | Aplikacja dla Maca i jej plik `.dmg`, na Macu |
| `.venv\Scripts\python outils\creer_factures_exemple.py` | Tworzy zmyślone faktury do prób |

### Testy

`lancer_tests.bat` uruchamia ponad 700 testów: odczyt faktur, gwarancje, szyfrowanie, kopie, pliki PDF, języki i interfejs. Używają folderów tymczasowych, więc Twoje dane pozostają nietknięte.

Wersja na Maca jest budowana i testowana na Macach GitHuba przez `.github/workflows/mac.yml`.

### Układ projektu

```
main.py                    punkt startowy
construire.py              buduje plik .exe
construire_mac.sh          buduje aplikację na Maca
inventaire/                baza danych, reguły, bezpieczeństwo, kopie
inventaire/factures/       odczyt i kontrola faktur
inventaire/langues/        tłumaczenia
inventaire/ia/             opcjonalna lokalna AI
inventaire/ui/             interfejs
inventaire/simulateurs/    fałszywe usługi i faktury do testów
ressources/                ikona, czcionka, obrazy, dane rozpoznawania tekstu
tests/                     testy automatyczne
```

Kod i komentarze są po francusku. Niektóre części, jak śledzenie paczek, nie są już widoczne w aplikacji.

### Dodawanie języka

1. Skopiuj `inventaire/langues/es.py` i przetłumacz teksty.
2. Dodaj język do `LANGUES`, `_WINDOWS` i `_embarquer` w `inventaire/langues/__init__.py`.
3. Uruchom `python -m pytest tests/test_langues.py`: wskaże brakujące teksty.

## Zgłaszanie problemu

Otwórz [zgłoszenie](https://github.com/TGGSIO/PurchaseKeeper/issues) i podaj:

- wersję PurchaseKeeper oraz Windows lub macOS;
- co zrobiono i co się stało.

Nigdy nie publikuj prawdziwej faktury, hasła ani klucza odzyskiwania.

Poprawki tłumaczeń też są mile widziane: nie sprawdzili ich jeszcze rodzimi użytkownicy języka.

## Wsparcie projektu

PurchaseKeeper jest darmowy, niezależnie od tego, czy wpłacisz datek. Jeśli Ci się przydaje, możesz wesprzeć jego rozwój:

- [GitHub Sponsors](https://github.com/sponsors/TGGSIO): z kontem GitHub
- [Ko-fi](https://ko-fi.com/tggsio): bez konta

## Podziękowania

| Projekt | Rola | Licencja |
|---|---|---|
| [Qt for Python](https://www.qt.io/qt-for-python) | Okno | LGPL |
| [PyMuPDF](https://github.com/pymupdf/PyMuPDF) | Odczyt plików PDF | AGPL |
| [Tesseract](https://github.com/tesseract-ocr/tesseract), [tesserocr](https://github.com/sirfz/tesserocr) | Rozpoznawanie tekstu | Apache 2.0, MIT |
| [cryptography](https://cryptography.io) | Szyfrowanie | Apache 2.0, BSD |
| [openpyxl](https://openpyxl.readthedocs.io) | Pliki Excel | MIT |
| [Inter](https://rsms.me/inter/) | Czcionka | OFL |

## Licencja i informacje prawne

Kod jest dostępny na [licencji MIT](../LICENSE). Aplikacja do pobrania zawiera też PyMuPDF na licencji AGPL: jeśli rozpowszechniasz aplikację lub jej zmienioną wersję, musisz też udostępnić jej pełny kod źródłowy.

Daty gwarancji są przypomnieniami, a nie poradą prawną. PurchaseKeeper nie jest powiązany z wymienionymi tu sklepami i markami. Zakupy i faktury widoczne na obrazach to zmyślone przykłady.
