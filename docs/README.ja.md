<p align="center"><img src="logo.png" width="120" alt=""></p>

<h1 align="center">PurchaseKeeper</h1>

<p align="center">請求書をドロップすると、購入内容、価格、保証をアプリが記録します。<br>Windows と Mac 用の無料アプリです。広告もアカウントもありません。</p>

<p align="center">
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="images/ja/button-windows.svg" height="46" alt="Windows 版をダウンロード"></a>
  &nbsp;
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="images/ja/button-mac.svg" height="46" alt="Mac 版をダウンロード"></a>
</p>

<p align="center"><a href="https://github.com/TGGSIO/PurchaseKeeper/releases/tag/v3.6.0-rust-beta">Windows 向け Rust 版（ベータ）</a></p>

<p align="center">
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="https://img.shields.io/github/v/release/TGGSIO/PurchaseKeeper?color=0071e3&amp;style=flat-square&amp;labelColor=3a3a3c&amp;label=version" alt="バージョン"></a>
  <a href="../LICENSE"><img src="https://img.shields.io/badge/_-MIT-0071e3?color=0071e3&amp;style=flat-square&amp;labelColor=3a3a3c&amp;label=license" alt="ライセンス MIT"></a>
</p>

<p align="center"><a href="../README.md">English</a> · <a href="README.fr.md">Français</a> · <a href="README.es.md">Español</a> · <a href="README.de.md">Deutsch</a> · <a href="README.it.md">Italiano</a> · <a href="README.pt.md">Português</a> · <a href="README.nl.md">Nederlands</a> · <a href="README.pl.md">Polski</a> · <a href="README.tr.md">Türkçe</a> · <a href="README.ru.md">Русский</a> · <a href="README.uk.md">Українська</a> · <a href="README.ar.md">العربية</a>‎ · <a href="README.fa.md">فارسی</a>‎ · <a href="README.ur.md">اردو</a>‎ · <a href="README.hi.md">हिन्दी</a> · <a href="README.bn.md">বাংলা</a> · <a href="README.ta.md">தமிழ்</a> · <a href="README.zh.md">简体中文</a> · <b>日本語</b> · <a href="README.ko.md">한국어</a> · <a href="README.vi.md">Tiếng Việt</a> · <a href="README.th.md">ไทย</a> · <a href="README.id.md">Bahasa Indonesia</a> · <a href="README.tl.md">Filipino</a> · <a href="README.sw.md">Kiswahili</a></p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/ja/demo-sombre.webp">
    <img src="images/ja/demo.webp" width="820" alt="ウィンドウに請求書をドロップすると、価格と保証付きで購入が登録される">
  </picture>
</p>

## 目次

- [概要](#概要)
- [機能](#機能)
- [インストール](#インストール)
- [使い方](#使い方)
- [設定](#設定)
- [形式](#形式)
- [困ったときは](#困ったときは)
- [プライバシーとセキュリティ](#プライバシーとセキュリティ)
- [よくある質問](#よくある質問)
- [開発者向け](#開発者向け)
- [問題を報告する](#問題を報告する)
- [プロジェクトを支援する](#プロジェクトを支援する)
- [クレジット](#クレジット)
- [ライセンスと法的情報](#ライセンスと法的情報)

## 概要

PurchaseKeeper は、買った物を記録します。品物、請求書、写真、保証、価格をまとめて残せます。ウィンドウに請求書をドロップすると、アプリが読み取って購入を登録します。すべてひとつのウィンドウで行い、ほかにインストールするものはありません。

- **自動**：店、日付、品目、価格、注文番号を請求書から読み取り、1 セントまで照合します。
- **慎重**：何かが合わなければ、何も保存しません。確認すべき点をアプリが示します。
- **プライベート**：すべてパソコンの中に残り、あなたのパスワードで暗号化されます。
- **無料でオープン**：広告なし、アカウント不要、有料版なし。コードはすべてここにあります。
- **25 言語**：日本語や英語からアラビア語、ヒンディー語、中国語、スペイン語まで。全リストはこのページの上にあります。

### バージョン 3.6 の新機能

- **25 言語**で使えます。
- アラビア語、ペルシア語、ウルドゥー語では、ウィンドウ全体が右から左に表示されます。
- PDF ファイルの見出しと金額が見やすくなりました。

各バージョンの変更点は[リリースページ](https://github.com/TGGSIO/PurchaseKeeper/releases/latest)にあります。

## 機能

| 請求書一覧 | |
|---|---|
| ファイル | PDF、JPG、PNG。写真やスクリーンショットも可（文字認識はオフラインで動作） |
| 複数の品目 | 品目ごとに 1 件の購入。送料と割引は振り分けます |
| 複数の請求書 | 1 つのファイルに複数ある場合は分割します |
| 照合 | 合計、日付、重複。疑わしい値はオレンジの枠で示します |
| ネット通販の注文 | 正式な請求書がなければ、AliExpress の注文画面のスクリーンショットが使えます |

| 購入と保証 | |
|---|---|
| 購入一覧 | 検索、絞り込み、リストまたはカード、写真、シリアル番号 |
| 保証一覧 | 品物ごとの終了日。まもなく終わるものはホームに表示 |
| リマインダー | アプリを閉じていても、保証が終わる前に通知 |
| 修理 | 故障ごとの記録。履歴と書類付き |
| 故障の資料 | 店へのメッセージ、写真、請求書を 1 つの PDF に |
| 保険用資料 | 品物、価格、写真、シリアル番号、請求書の原本を 1 つの PDF に。パスワードは任意 |
| 支出 | 月別と分類別。前年と比較でき、CSV や Excel に書き出せます |

| アプリ | |
|---|---|
| セキュリティ | パスワード、暗号化、回復キー |
| バックアップ | 起動のたびに自動、毎週別のドライブへ、または 1 つのファイルに丸ごと |
| 外観 | ライト、ダーク、またはパソコンに合わせる |
| 言語 | 25 言語。いつでも変更できます |
| アップデート | アプリの起動時にお知らせ |

## インストール

| パソコン | ファイル | 必要なもの |
|---|---|---|
| Windows | `PurchaseKeeper.exe` | Windows 10 または 11（64 ビット） |
| Apple チップの Mac（M1 以降） | `PurchaseKeeper_v3.6.0_Mac_Apple.dmg` | macOS 15 以降 |
| Intel プロセッサの Mac | `PurchaseKeeper_v3.6.0_Mac_Intel.dmg` | macOS 15 以降 |

すべてのファイルは[リリースページ](https://github.com/TGGSIO/PurchaseKeeper/releases/latest)にあります。

### Windows

1. ファイルをダウンロードし、好きなフォルダーに置いて開きます。インストールは不要です。
2. パスワードを決め、回復キーを書き留めます。

> **「Windows によって PC が保護されました」と表示されたら？** 問題ありません。証明書には毎年費用がかかるため、アプリに署名がないだけです。「詳細情報」、「実行」の順にクリックします。

### Mac

1. Mac の種類を確認します。Apple メニューの「この Mac について」を開きます。
2. 対応するファイルをダウンロードして開きます。
3. PurchaseKeeper を「アプリケーション」にドラッグし、そこから開きます。
4. アプリに Apple の署名がないため、初回は macOS にブロックされます。「システム設定」の「プライバシーとセキュリティ」を開き、下にスクロールして「このまま開く」をクリックします。
5. パスワードを決め、回復キーを書き留めます。

> **回復キーは大切に保管してください。** パスワードもこのキーもなければ、アプリの作者を含め、誰もデータを開けません。

アプリはパソコンの言語で起動します。変更するには、左下の 2 文字をクリックして言語を選びます。

### ダウンロードしたファイルの確認

各ファイルの SHA-256 値はリリースページにあります。手元のファイルと比べるには：

```powershell
Get-FileHash .\PurchaseKeeper.exe
```

```bash
shasum -a 256 PurchaseKeeper_v3.6.0_Mac_Apple.dmg
```

### 更新

アプリは起動のたびに新しいバージョンを確認します。**後で** をクリックすると、そのバージョンについて 1 週間は表示しません。Windows では **インストール** をクリックすると、アプリが終了し、更新されてまた開きます。Mac ではダウンロードページが開くので、新しいアプリを「アプリケーション」にドラッグします。データは変わりません。

バージョン 3.1 以前と最初の 3.2.0 にはこの機能がありません。一度だけ、ご自分で新しいファイルに置き換えてください。

### アンインストール

- **Windows**：`PurchaseKeeper.exe` を削除します。
- **Mac**：PurchaseKeeper を「アプリケーション」からゴミ箱にドラッグします。

データはパソコンに残ります。消すには、[保存場所](#保存場所)にあるフォルダーを削除します。

## 使い方

### 請求書を追加

1. ウィンドウにファイルをドロップするか、貼り付けるか（Ctrl+V、Mac は Cmd+V）、**請求書を追加** をクリックします。複数でもかまいません。
2. **すべて一致**：購入が登録されます。開く、直す、取り消すことができます。
3. **何かがおかしい**：請求書は **要確認** に入り、確認する欄が書類の横に表示されます。

<p align="center"><img src="images/ja/verification.webp" width="760" alt="疑わしい請求書。誤った合計がオレンジの枠で示され、直して保存される"></p>

### 購入を探す

**購入一覧** にはすべてが表示されます。名前、店、シリアル番号で検索し、分類、店、年で絞り込み、リストかカードを選びます。購入をクリックすると、詳細、保証とメモ、写真と請求書が開きます。

<p align="center"><img src="images/ja/recherche.webp" width="760" alt="購入を検索し、カード表示に切り替える"></p>

### 保証と修理を管理する

**保証一覧** では、各品物の保証があとどれだけ続くかがわかります。受け取りから新品は 2 年、中古は 1 年、店の保証が長ければその期間です。故障したら **修理** で記録を作ります。

**設定** の **終了前に知らせる** は、アプリを閉じていても、パソコンにサインインしたときに 1 週間前、1 か月前、3 か月前のいずれかで通知します。時期を選ぶまではオフです。

<p align="center"><img src="images/ja/garanties.webp" width="760" alt="終了日順の保証、続いて修理"></p>

### 故障したとき

1. 購入を開き、**故障したとき** をクリックします。
2. 何が起きたかを書きます。店へのメッセージは、日付と番号が入った状態で用意されています。
3. **文面をコピー** をクリックします。**PDF 資料を作成…** なら、メッセージ、写真、請求書が 1 つの PDF になります。

<p align="center"><img src="images/ja/panne.webp" width="760" alt="故障の内容を書き、店に渡す PDF を作る"></p>

### 保険用の資料を用意する

**購入一覧** で **保険用資料** をクリックします。持ち物すべてが、価格、写真、シリアル番号、請求書の原本とともに 1 つの PDF になります。盗難のあとなど、一部だけにするには **選択** をクリックします。足りないものも表示され、パスワードも付けられます。

自宅以外の場所にも 1 部保管してください。

<p align="center"><img src="images/ja/assurance.webp" width="760" alt="保険用の資料を作ると PDF が開く"></p>

### 支出を見る

**支出** には月別と分類別の支出が表示されます。**書き出し** で CSV または Excel ファイルを作れます。

<p align="center"><img src="images/ja/depenses.webp" width="760" alt="月別と分類別の支出、続いて書き出しメニュー"></p>

### バックアップする

**設定** の **別のディスクへのコピー** は、アプリが開いていてドライブがつながっているとき、選んだフォルダーに毎週完全なバックアップを作ります。最新の 8 件が残ります。**完全バックアップ** はすべてを 1 つのファイルにします。**バックアップを復元** で元に戻せます。バックアップしたときのパスワードか、その回復キーが必要です。

Windows で作ったバックアップは Mac で復元でき、逆もできます。

### ローカル AI（任意）

パソコンに [Ollama](https://ollama.com) があれば、品物のブランド、型番、分類も提案できます。インストールして `ollama pull gemma3:4b` を実行してください。確認するまで、提案には「推定」と表示されます。Ollama がなくても、ほかの機能はすべて同じように使えます。

### ショートカット

| 操作 | 方法 |
|---|---|
| 請求書を追加する | ウィンドウにファイルをドロップ、または Ctrl+V（Mac は Cmd+V） |
| リストやメニューの中を移動する | 上下の矢印キー |
| 選んだ購入を開く、または確定する | Enter |
| パネルやメニューを閉じる | Esc |
| 書類を拡大する | Ctrl（Mac は Cmd）を押しながらマウスホイール |

## 設定

テーマと言語のボタンはウィンドウの左下にもあります。購入の内容は翻訳されません。

<p align="center"><img src="images/ja/reglages.webp" width="760" alt="左下のテーマボタン、続いて言語ボタン"></p>

| 項目 | 内容 | 初期値 |
|---|---|---|
| **テーマ** | ライト、ダーク、またはパソコンに合わせる | ダーク |
| **言語** | 選んだ言語でアプリが開き直します | パソコンの言語 |
| **終了前に知らせる** | 保証が終わる 1 週間前、1 か月前、3 か月前のいずれかに通知 | しない |
| **購入を自動で作成** | オフにすると、すべての請求書を自分で確認します | オン |
| **既定の支払い方法** | 請求書に支払い方法が書かれていないときに使います | なし |
| **請求書の「4 個セット」** | 数量付きで 1 件、または品物ごとに 1 件 | 数量付きのカード 1 枚 |
| **自動ロックまでの時間** | 席を離れると、もう一度パスワードを求めます | 15 分 |
| **回復キー** | 新しいキーを作ります。古いキーは使えなくなります | |
| **データフォルダー** | データを別のフォルダーに移します | |
| **別のディスクへのコピー** | 毎週の完全なバックアップ | オフ |
| **購入を読み込む** | CSV ファイルから購入を追加します | |
| **起動のたびに確認する** | アプリの新しいバージョンを探します | オン |

## 形式

| 請求書一覧 | 知っておきたいこと |
|---|---|
| PDF | いちばんのおすすめ。文字を直接読み取ります |
| JPG、PNG、スキャンした PDF | 文字認識で読み取ります。画像は鮮明でまっすぐな必要があります |

| アプリが作るファイル | 形式 |
|---|---|
| 保険用資料 | PDF（パスワードの有無を選択） |
| 故障の資料 | PDF |
| 支出 | CSV または Excel（パスワードの有無を選択） |
| 完全バックアップ | ZIP（暗号化） |

## 困ったときは

| 問題 | 解決方法 |
|---|---|
| 請求書が正しく読み取られない | 確定する前にそのページで直してください。写真より、店が発行した鮮明な PDF のほうが確実です |
| 請求書はすでに取り込み済みと表示される | 二重には登録されていません。その購入はすでにアプリにあります |
| パスワードを忘れた | ロック画面で回復キーを使ってください |
| 毎週のバックアップが遅れている | 選んだドライブをつなぎ、アプリをしばらく開いておいてください |
| Windows でリマインダーが出ない | 「設定」の「アプリ」、「スタートアップ」で PurchaseKeeper が許可されているか確認してください |
| Mac でリマインダーが出ない | 「システム設定」の「一般」、「ログイン項目」で PurchaseKeeper が許可されているか確認してください |
| アップデートが見つからない | インターネット接続を確認するか、[リリースページ](https://github.com/TGGSIO/PurchaseKeeper/releases/latest)をご覧ください |

それでも直らない場合は、[ご報告ください](#問題を報告する)。

## プライバシーとセキュリティ

PurchaseKeeper は何も収集しません。アカウントも統計も広告もありません。購入、請求書、写真がどこかに送られることはありません。接続するのは次のサービスだけです。

| サービス | 目的 | タイミング |
|---|---|---|
| GitHub | 更新を探すため。ほかのサイトと同じく、IP アドレスが見えます | アプリを起動するたび。オフにできます |
| Ollama | 自分のパソコン上でブランドや分類を提案するため | インストールしている場合のみ |

- データベース、請求書、写真、バックアップは暗号化されています（AES-256-GCM）。キーはパスワードで保護されます（Argon2id）。
- パスワードはどこにも書き込まれません。
- リマインダーをオンにすると、保証の終了日だけが、名前や価格なしで暗号化されずに `config.json` に保存されます。パスワードを入力する前に通知を出すためです。PurchaseKeeper はパソコンと同時に起動するプログラムにも追加されます。
- エラーログには、エラーの種類とプログラム内の場所だけが記録され、データは含まれません。
- PDF、CSV、Excel ファイルは、パスワードを付けない限り、手に入れた人なら誰でも読めます。

暗号化は、第三者の専門家による検証を受けていません。

### 保存場所

- **Windows**：`%LOCALAPPDATA%\PurchaseKeeper`。バージョン 3.1 以前を使っていた場合、データは `%LOCALAPPDATA%\InventaireDepenses` に残ります。
- **Mac**: `~/Library/Application Support/PurchaseKeeper`

**設定** で別のフォルダーを選べます。

| 項目 | 内容 |
|---|---|
| `inventaire.db` | 購入、保証、支出 |
| `securite.json` | パスワードでデータを開くために必要なもの。削除しないでください |
| `factures`, `photos`, `pieces` | あなたのファイル（暗号化） |
| `sauvegardes` | 直近 14 回の起動時のデータベース |

## よくある質問

<details>
<summary>本当に無料ですか？</summary>

はい。広告も、買うものもありません。

寄付は任意で、寄付によって使える機能が増えることはありません。

</details>

<details>
<summary>フランス語以外の請求書も読み取れますか？</summary>

ユーロ建てのフランスの請求書向けに作られています。ほかの請求書は正しく読めないことがあるので、確定する前に確認してください。

</details>

<details>
<summary>ウイルス対策ソフトや Windows が警告を出すのはなぜですか？</summary>

アプリに署名がなく、まだダウンロードした人が少ないためです。ここですべてのコードを読むことも、自分でビルドすることも、ファイルの SHA-256 値をリリースページと比べることもできます。

</details>

<details>
<summary>Android、iPhone、Linux 版はありますか？</summary>

いいえ、Windows と Mac だけです。

</details>

<details>
<summary>2 台のパソコンで使えますか？</summary>

はい。ただし、データは共有されません。すべて移すには、1 台で完全バックアップを作り、もう 1 台で復元します。

</details>

<details>
<summary>あとから言語を変更できますか？</summary>

はい。ウィンドウの左下の 2 文字をクリックしてください。新しい言語でアプリが開き直します。

</details>

## 開発者向け

アプリは Python で書かれています。ウィンドウは [Qt for Python](https://www.qt.io/qt-for-python) で作られています。

```mermaid
flowchart LR
  I["請求書<br>PDF, JPG, PNG"] --> L["文字の読み取り"]
  L --> C["照合"]
  C -->|"すべて一致"| A["購入と保証"]
  C -->|"疑わしい点あり"| V["要確認"]
  V -->|"修正済み"| A
  A --> D["暗号化されたデータベース"]
```

### ソースから実行する

アプリのビルドに使った Python 3.14 が必要です。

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

サンプルデータで試すには：

```powershell
# Windows
$env:INVENTAIRE_DOSSIER = "$env:TEMP\inventaire_essai"
.venv\Scripts\python main.py --demo
```

```bash
# Mac
INVENTAIRE_DOSSIER=/tmp/inventaire_essai .venv/bin/python main.py --demo
```

### アプリをビルドする

| コマンド | 結果 |
|---|---|
| `.venv\Scripts\python construire.py` | テストを実行し、`.exe` を作り、動作を確かめてから `dist\` に置きます |
| `bash construire_mac.sh` | Mac アプリと `.dmg` ファイル。Mac で実行 |
| `.venv\Scripts\python outils\creer_factures_exemple.py` | 試用のための架空の請求書を作ります |

### テスト

`lancer_tests.bat` は 700 以上のテストを実行します。請求書の読み取り、保証、暗号化、バックアップ、PDF ファイル、言語、画面が対象です。一時フォルダーを使うので、あなたのデータには触れません。

Mac 版は `.github/workflows/mac.yml` により GitHub の Mac でビルドとテストが行われます。

### プロジェクトの構成

```
main.py                    起動ファイル
construire.py              .exe を作る
construire_mac.sh          Mac 用アプリを作る
inventaire/                データベース、規則、セキュリティ、バックアップ
inventaire/factures/       請求書の読み取りと照合
inventaire/langues/        翻訳
inventaire/ia/             任意のローカル AI
inventaire/ui/             画面
inventaire/simulateurs/    テスト用の模擬サービスと請求書
ressources/                アイコン、フォント、画像、文字認識データ
tests/                     自動テスト
```

コードとコメントはフランス語です。荷物の追跡など、一部の機能は現在アプリに表示されません。

### 言語を追加する

1. `inventaire/langues/es.py` をコピーし、文を翻訳します。
2. `inventaire/langues/__init__.py` の `LANGUES`、`_WINDOWS`、`_embarquer` に言語を追加します。
3. `python -m pytest tests/test_langues.py` を実行すると、足りない文がわかります。

## 問題を報告する

[issue](https://github.com/TGGSIO/PurchaseKeeper/issues) を作成し、次の内容を書いてください：

- PurchaseKeeper と、Windows または macOS のバージョン
- 何をして、何が起きたか

本物の請求書、パスワード、回復キーは絶対に投稿しないでください。

翻訳の修正も歓迎します。まだネイティブの方の確認を受けていません。

## プロジェクトを支援する

寄付をしてもしなくても、PurchaseKeeper は無料です。役に立ったら、開発を支援できます。

- [GitHub Sponsors](https://github.com/sponsors/TGGSIO)：GitHub アカウントが必要
- [Ko-fi](https://ko-fi.com/tggsio)：アカウント不要

## クレジット

| プロジェクト | 役割 | ライセンス |
|---|---|---|
| [Qt for Python](https://www.qt.io/qt-for-python) | ウィンドウ | LGPL |
| [PyMuPDF](https://github.com/pymupdf/PyMuPDF) | PDF ファイルの読み取り | AGPL |
| [Tesseract](https://github.com/tesseract-ocr/tesseract), [tesserocr](https://github.com/sirfz/tesserocr) | 文字認識 | Apache 2.0, MIT |
| [cryptography](https://cryptography.io) | 暗号化 | Apache 2.0, BSD |
| [openpyxl](https://openpyxl.readthedocs.io) | Excel ファイル | MIT |
| [Inter](https://rsms.me/inter/) | フォント | OFL |

## ライセンスと法的情報

コードは [MIT ライセンス](../LICENSE)で公開しています。ダウンロード版には AGPL の PyMuPDF も含まれるため、アプリやその改変版を配布する場合は、ソースコード全体も公開する必要があります。

保証の日付は目安であり、法的な助言ではありません。PurchaseKeeper は、ここに挙げた店やブランドとは関係ありません。画像の購入と請求書は架空の例です。
