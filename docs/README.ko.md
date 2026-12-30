<p align="center"><img src="logo.png" width="120" alt=""></p>

<h1 align="center">PurchaseKeeper</h1>

<p align="center">청구서를 끌어다 놓으면 앱이 구매 내역, 가격, 보증을 정리합니다.<br>Windows와 Mac용 무료 앱입니다. 광고도 계정도 없습니다.</p>

<p align="center">
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="images/ko/button-windows.svg" height="46" alt="Windows용 다운로드"></a>
  &nbsp;
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="images/ko/button-mac.svg" height="46" alt="Mac용 다운로드"></a>
</p>

<p align="center"><a href="https://github.com/TGGSIO/PurchaseKeeper/releases/tag/v3.6.0-rust-beta">Windows용 Rust 버전(베타)</a></p>

<p align="center">
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="https://img.shields.io/github/v/release/TGGSIO/PurchaseKeeper?color=0071e3&amp;style=flat-square&amp;labelColor=3a3a3c&amp;label=version" alt="버전"></a>
  <a href="../LICENSE"><img src="https://img.shields.io/badge/_-MIT-0071e3?color=0071e3&amp;style=flat-square&amp;labelColor=3a3a3c&amp;label=license" alt="라이선스 MIT"></a>
</p>

<p align="center"><a href="../README.md">English</a> · <a href="README.fr.md">Français</a> · <a href="README.es.md">Español</a> · <a href="README.de.md">Deutsch</a> · <a href="README.it.md">Italiano</a> · <a href="README.pt.md">Português</a> · <a href="README.nl.md">Nederlands</a> · <a href="README.pl.md">Polski</a> · <a href="README.tr.md">Türkçe</a> · <a href="README.ru.md">Русский</a> · <a href="README.uk.md">Українська</a> · <a href="README.ar.md">العربية</a>‎ · <a href="README.fa.md">فارسی</a>‎ · <a href="README.ur.md">اردو</a>‎ · <a href="README.hi.md">हिन्दी</a> · <a href="README.bn.md">বাংলা</a> · <a href="README.ta.md">தமிழ்</a> · <a href="README.zh.md">简体中文</a> · <a href="README.ja.md">日本語</a> · <b>한국어</b> · <a href="README.vi.md">Tiếng Việt</a> · <a href="README.th.md">ไทย</a> · <a href="README.id.md">Bahasa Indonesia</a> · <a href="README.tl.md">Filipino</a> · <a href="README.sw.md">Kiswahili</a></p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/ko/demo-sombre.webp">
    <img src="images/ko/demo.webp" width="820" alt="창에 청구서를 끌어다 놓으면 가격과 보증이 담긴 구매가 만들어집니다">
  </picture>
</p>

## 목차

- [개요](#개요)
- [기능](#기능)
- [설치](#설치)
- [사용 설명서](#사용-설명서)
- [설정](#설정)
- [형식](#형식)
- [문제 해결](#문제-해결)
- [개인정보와 보안](#개인정보와-보안)
- [질문](#질문)
- [개발자 안내](#개발자-안내)
- [문제 신고](#문제-신고)
- [프로젝트 후원](#프로젝트-후원)
- [감사의 말](#감사의-말)
- [라이선스와 법적 고지](#라이선스와-법적-고지)

## 개요

PurchaseKeeper는 구매한 물건, 청구서, 사진, 보증, 가격을 기록합니다. 창에 청구서를 끌어다 놓으면 앱이 읽어 구매를 만듭니다. 모든 일이 한 창에서 이루어지며, 따로 설치할 것이 없습니다.

- **자동**: 상점, 날짜, 품목, 가격, 주문 번호를 청구서에서 읽고 센트 단위까지 확인합니다.
- **신중함**: 맞지 않는 것이 있으면 아무것도 저장하지 않습니다. 확인할 내용을 앱이 보여 줍니다.
- **비공개**: 모든 것이 비밀번호로 암호화되어 내 컴퓨터에만 남습니다.
- **무료 공개**: 광고도, 계정도, 유료 버전도 없습니다. 모든 코드가 여기에 있습니다.
- **25개 언어**: 한국어와 영어부터 아랍어, 힌디어, 중국어, 일본어까지. 전체 목록은 이 페이지 맨 위에 있습니다.

### 버전 3.6의 새로운 점

- 앱을 **25개 언어**로 사용할 수 있습니다.
- 아랍어, 페르시아어, 우르두어에서는 창 전체가 오른쪽에서 왼쪽으로 표시됩니다.
- PDF 파일에서 제목과 금액이 더 잘 보입니다.

버전별 변경 내용은 [릴리스 페이지](https://github.com/TGGSIO/PurchaseKeeper/releases/latest)에 있습니다.

## 기능

| 청구서 목록 | |
|---|---|
| 파일 | PDF, JPG, PNG. 사진과 스크린샷도 가능(글자 인식은 인터넷 없이 작동) |
| 여러 품목 | 품목마다 구매 하나, 배송비와 할인은 나누어 반영 |
| 여러 청구서 | 파일 하나에 여러 장이 있으면 나눕니다 |
| 확인 | 합계, 날짜, 중복. 의심스러운 값은 주황색 테두리로 표시 |
| 온라인 마켓 주문 | 정식 청구서가 없으면 AliExpress 주문 스크린샷을 쓸 수 있습니다 |

| 구매와 보증 | |
|---|---|
| 구매 목록 | 검색, 필터, 목록 또는 카드, 사진, 일련번호 |
| 보증 목록 | 물건별 종료일, 곧 끝나는 보증은 홈에 표시 |
| 미리 알림 | 앱이 닫혀 있어도 보증이 끝나기 전에 알림 |
| 수리 | 고장마다 기록과 문서가 담긴 파일 하나 |
| 고장 문서 | 상점에 보낼 메시지, 사진, 청구서를 PDF 하나로 |
| 보험 문서 | 물건, 가격, 사진, 일련번호, 원본 청구서를 PDF 하나로. 비밀번호는 선택 |
| 지출 | 월별과 분류별, 전년과 비교, CSV 또는 Excel로 내보내기 |

| 앱 | |
|---|---|
| 보안 | 비밀번호, 암호화, 복구 키 |
| 백업 | 시작할 때마다 자동, 매주 다른 드라이브에, 또는 파일 하나로 전체 |
| 모양 | 밝게, 어둡게 또는 컴퓨터 설정대로 |
| 언어 | 25개, 언제든지 바꿀 수 있습니다 |
| 업데이트 | 앱을 시작할 때 알려 줍니다 |

## 설치

| 컴퓨터 | 파일 | 필요한 것 |
|---|---|---|
| Windows | `PurchaseKeeper.exe` | Windows 10 또는 11(64비트) |
| Apple 칩이 있는 Mac(M1 이상) | `PurchaseKeeper_v3.6.0_Mac_Apple.dmg` | macOS 15 이상 |
| Intel 프로세서가 있는 Mac | `PurchaseKeeper_v3.6.0_Mac_Intel.dmg` | macOS 15 이상 |

모든 파일은 [릴리스 페이지](https://github.com/TGGSIO/PurchaseKeeper/releases/latest)에 있습니다.

### Windows

1. 파일을 다운로드해 원하는 폴더에 넣고 엽니다. 설치할 것은 없습니다.
2. 비밀번호를 정한 다음 복구 키를 적어 둡니다.

> **"Windows의 PC 보호"가 나타났나요?** 정상입니다. 인증서에 매년 비용이 들어 앱에 서명이 없을 뿐입니다. "추가 정보"를 누른 다음 "실행"을 누르세요.

### Mac

1. 어떤 Mac인지 확인합니다. Apple 메뉴, "이 Mac에 관하여".
2. 맞는 파일을 다운로드해 엽니다.
3. PurchaseKeeper를 응용 프로그램으로 끌어다 놓은 뒤 거기서 엽니다.
4. 앱에 Apple 서명이 없어 처음에는 macOS가 차단합니다. 시스템 설정, "개인정보 보호 및 보안"을 열고 아래로 내려 "그래도 열기"를 누르세요.
5. 비밀번호를 정한 다음 복구 키를 적어 둡니다.

> **복구 키를 잘 보관하세요.** 비밀번호와 이 키가 없으면 앱을 만든 사람을 포함해 누구도 데이터를 열 수 없습니다.

앱은 컴퓨터의 언어로 시작합니다. 바꾸려면 왼쪽 아래의 두 글자를 누르고 언어를 고르세요.

### 다운로드한 파일 확인

각 파일의 SHA-256 값은 릴리스 페이지에 있습니다. 내 파일과 비교하려면:

```powershell
Get-FileHash .\PurchaseKeeper.exe
```

```bash
shasum -a 256 PurchaseKeeper_v3.6.0_Mac_Apple.dmg
```

### 업데이트

앱은 시작할 때마다 새 버전을 찾습니다. **나중에** 버튼을 누르면 일주일 동안 그 버전을 다시 알리지 않습니다. Windows에서는 **설치** 버튼을 누르면 앱이 닫히고 업데이트된 뒤 다시 열립니다. Mac에서는 다운로드 페이지가 열리니 새 앱을 응용 프로그램으로 끌어다 놓으세요. 데이터는 그대로입니다.

3.1 이하 버전과 맨 처음의 3.2.0에는 이 기능이 없습니다. 한 번만 직접 새 파일로 바꾸세요.

### 제거

- **Windows**: `PurchaseKeeper.exe`를 삭제합니다.
- **Mac**: PurchaseKeeper를 응용 프로그램에서 휴지통으로 끌어다 놓습니다.

데이터는 컴퓨터에 남습니다. 지우려면 [저장 위치](#저장-위치)에 나온 폴더를 삭제하세요.

## 사용 설명서

### 청구서 추가

1. 창에 파일을 하나 이상 끌어다 놓거나, 붙여 넣거나(Ctrl+V, Mac은 Cmd+V), **청구서 추가** 버튼을 누릅니다.
2. **모두 일치**: 구매가 만들어집니다. 열거나 고치거나 취소할 수 있습니다.
3. **잘못된 점이 있음**: 청구서가 **확인 필요** 화면으로 가고, 확인할 항목이 문서 옆에 표시됩니다.

<p align="center"><img src="images/ko/verification.webp" width="760" alt="의심스러운 청구서: 잘못된 합계가 주황색 테두리로 표시되고, 고친 뒤 저장됩니다"></p>

### 구매 찾기

**구매 목록**에는 모든 구매가 나옵니다. 이름, 상점, 일련번호로 검색하고 분류, 상점, 연도로 거른 다음 목록이나 카드를 고르세요. 구매를 누르면 세부 정보, 보증과 메모, 사진과 청구서가 열립니다.

<p align="center"><img src="images/ko/recherche.webp" width="760" alt="구매를 검색한 다음 카드로 전환"></p>

### 보증과 수리 관리

**보증 목록**에서 물건마다 보증이 얼마나 남았는지 볼 수 있습니다. 받은 날부터 새 제품은 2년, 중고는 1년이며, 상점이 더 길게 주면 그만큼입니다. 고장 나면 **수리**에서 파일을 만드세요.

**설정**의 **종료 전에 알림**은 앱이 닫혀 있어도 컴퓨터에 로그인할 때 1주, 1개월 또는 3개월 전에 알려 줍니다. 기간을 고르기 전까지는 꺼져 있습니다.

<p align="center"><img src="images/ko/garanties.webp" width="760" alt="종료일 순서의 보증, 이어서 수리"></p>

### 고장 났을 때

1. 구매를 열고 **고장 났을 때** 버튼을 누릅니다.
2. 무엇이 문제인지 적습니다. 상점에 보낼 메시지는 날짜와 번호가 채워진 채 준비되어 있습니다.
3. **메시지 복사** 버튼을 누르거나, 메시지, 사진, 청구서를 PDF 하나로 받으려면 **PDF 문서 만들기…** 버튼을 누릅니다.

<p align="center"><img src="images/ko/panne.webp" width="760" alt="문제를 적은 다음 상점용 PDF 만들기"></p>

### 보험 문서 준비하기

**구매 목록**에서 **보험 문서** 버튼을 누르세요. 가진 물건이 가격, 사진, 일련번호, 원본 청구서와 함께 PDF 하나에 모입니다. 도난을 당한 뒤처럼 일부만 담으려면 **선택** 버튼을 누르세요. 빠진 것도 보여 주며, 비밀번호를 넣을 수 있습니다.

집이 아닌 곳에도 사본을 하나 두세요.

<p align="center"><img src="images/ko/assurance.webp" width="760" alt="보험 문서를 만들면 PDF가 열립니다"></p>

### 지출 보기

**지출**에는 월별, 분류별 지출이 나옵니다. **내보내기** 버튼은 CSV나 Excel 파일을 만듭니다.

<p align="center"><img src="images/ko/depenses.webp" width="760" alt="월별과 분류별 지출, 이어서 내보내기 메뉴"></p>

### 백업하기

**설정**의 **다른 디스크에 복사** 기능은 앱이 열려 있고 드라이브가 연결되어 있으면 고른 폴더에 매주 전체 백업을 만듭니다. 최근 8개를 보관합니다. **전체 백업** 기능은 모든 것을 파일 하나로 만듭니다. **백업 복원** 기능으로 되돌리며, 백업할 때의 비밀번호나 그 백업의 복구 키가 필요합니다.

Windows에서 만든 백업을 Mac에서 복원할 수 있고, 반대도 됩니다.

### 로컬 AI(선택)

컴퓨터에 [Ollama](https://ollama.com)가 있으면 앱이 물건의 브랜드, 모델, 분류도 제안합니다. 설치한 다음 `ollama pull gemma3:4b`를 실행하세요. 확인하기 전까지 제안에는 "추정" 표시가 붙습니다. Ollama가 없어도 나머지는 똑같이 작동합니다.

### 단축키

| 동작 | 방법 |
|---|---|
| 청구서 추가 | 창에 파일 놓기 또는 Ctrl+V(Mac은 Cmd+V) |
| 목록이나 메뉴에서 이동 | 위아래 화살표 |
| 고른 구매 열기 또는 확인 | Enter |
| 패널이나 메뉴 닫기 | Esc |
| 문서 확대 | Ctrl(Mac은 Cmd)을 누른 채 마우스 휠 |

## 설정

테마와 언어 버튼은 창 왼쪽 아래에도 있습니다. 구매 내용은 번역되지 않습니다.

<p align="center"><img src="images/ko/reglages.webp" width="760" alt="왼쪽 아래의 테마 버튼, 이어서 언어 버튼"></p>

| 항목 | 하는 일 | 처음 값 |
|---|---|---|
| **테마** | 밝게, 어둡게 또는 컴퓨터 설정대로 | 어둡게 |
| **언어** | 고른 언어로 앱이 다시 열립니다 | 컴퓨터의 언어 |
| **종료 전에 알림** | 보증이 끝나기 1주, 1개월 또는 3개월 전에 알림 | 안 함 |
| **구매 자동 생성** | 끄면 모든 청구서를 직접 확인합니다 | 켜짐 |
| **기본 결제 수단** | 청구서에 결제 방법이 없을 때 사용 | 없음 |
| **청구서의 “4개 세트”** | 수량이 있는 항목 하나 또는 물건마다 하나씩 | 수량이 있는 카드 하나 |
| **자동 잠금 시간** | 자리를 비우면 비밀번호를 다시 묻습니다 | 15분 |
| **복구 키** | 새 키를 만듭니다. 이전 키는 더 이상 쓸 수 없습니다 | |
| **데이터 폴더** | 데이터를 다른 폴더로 옮깁니다 | |
| **다른 디스크에 복사** | 매주 전체 백업 | 꺼짐 |
| **구매 가져오기** | CSV 파일에서 구매를 추가합니다 | |
| **열 때마다 확인** | 앱의 새 버전을 찾습니다 | 켜짐 |

## 형식

| 청구서 목록 | 알아 두면 좋은 점 |
|---|---|
| PDF | 가장 좋은 선택: 글자를 바로 읽습니다 |
| JPG, PNG, 스캔한 PDF | 글자 인식으로 읽습니다. 이미지가 선명하고 반듯해야 합니다 |

| 앱이 만드는 파일 | 형식 |
|---|---|
| 보험 문서 | PDF, 비밀번호 선택 가능 |
| 고장 문서 | PDF |
| 지출 | CSV 또는 Excel, 비밀번호 선택 가능 |
| 전체 백업 | ZIP, 암호화됨 |

## 문제 해결

| 문제 | 해결 방법 |
|---|---|
| 청구서를 잘못 읽었습니다 | 확정하기 전에 해당 페이지에서 고치세요. 사진보다 상점의 선명한 PDF가 더 잘 됩니다 |
| 청구서를 이미 가져왔다고 나옵니다 | 두 번 만들어지지 않았습니다. 그 구매는 이미 앱에 있습니다 |
| 비밀번호를 잊었습니다 | 잠금 화면에서 복구 키를 사용하세요 |
| 매주 백업이 늦어지고 있습니다 | 고른 드라이브를 연결하고 앱을 잠시 열어 두세요 |
| Windows에서 알림이 오지 않습니다 | 설정의 "앱", "시작 프로그램"에서 PurchaseKeeper가 허용되어 있는지 확인하세요 |
| Mac에서 알림이 오지 않습니다 | 시스템 설정의 "일반", "로그인 항목"에서 PurchaseKeeper가 허용되어 있는지 확인하세요 |
| 앱이 업데이트를 찾지 못합니다 | 인터넷 연결을 확인하거나 [릴리스 페이지](https://github.com/TGGSIO/PurchaseKeeper/releases/latest)를 보세요 |

문제가 계속되면 [알려 주세요](#문제-신고).

## 개인정보와 보안

PurchaseKeeper는 아무것도 수집하지 않습니다. 계정도 통계도 광고도 없습니다. 구매, 청구서, 사진은 어디로도 보내지 않습니다. 다음 서비스에만 연결합니다.

| 서비스 | 이유 | 시점 |
|---|---|---|
| GitHub | 업데이트를 찾기 위해. 다른 웹사이트처럼 IP 주소를 보게 됩니다 | 앱을 열 때마다, 끌 수 있음 |
| Ollama | 내 컴퓨터에서 브랜드나 분류를 제안하기 위해 | 설치한 경우에만 |

- 데이터베이스, 청구서, 사진, 백업은 암호화됩니다(AES-256-GCM). 키는 비밀번호로 보호됩니다(Argon2id).
- 비밀번호는 어디에도 기록되지 않습니다.
- 알림을 켜면 보증 종료일이 이름과 가격 없이 암호화되지 않은 채 `config.json`에 보관됩니다. 비밀번호를 입력하기 전에 알림을 보여 주기 위해서입니다. PurchaseKeeper는 컴퓨터와 함께 시작되는 프로그램에도 추가됩니다.
- 오류 기록에는 오류의 종류와 프로그램 안의 위치만 있으며, 데이터는 절대 들어가지 않습니다.
- PDF, CSV, Excel 파일은 비밀번호를 넣지 않으면 파일을 가진 누구나 읽을 수 있습니다.

암호화는 독립된 전문가의 검토를 받지 않았습니다.

### 저장 위치

- **Windows**: `%LOCALAPPDATA%\PurchaseKeeper`. 3.1 이하 버전을 썼다면 데이터는 `%LOCALAPPDATA%\InventaireDepenses`에 남습니다.
- **Mac**: `~/Library/Application Support/PurchaseKeeper`

**설정**에서 다른 폴더를 고를 수 있습니다.

| 항목 | 내용 |
|---|---|
| `inventaire.db` | 구매, 보증, 지출 |
| `securite.json` | 비밀번호로 데이터를 여는 데 필요한 것. 삭제하지 마세요 |
| `factures`, `photos`, `pieces` | 내 파일, 암호화됨 |
| `sauvegardes` | 최근 14번 시작할 때마다의 데이터베이스 |

## 질문

<details>
<summary>정말 무료인가요?</summary>

네. 광고도 없고 살 것도 없습니다.

후원은 선택 사항이며, 후원해도 추가로 열리는 기능은 없습니다.

</details>

<details>
<summary>프랑스어가 아닌 청구서도 읽을 수 있나요?</summary>

유로로 된 프랑스 청구서를 위해 만들었습니다. 다른 청구서는 잘못 읽을 수 있으니 확정하기 전에 확인하세요.

</details>

<details>
<summary>백신이나 Windows가 왜 경고를 표시하나요?</summary>

앱에 서명이 없고 아직 다운로드한 사람이 적기 때문입니다. 여기서 모든 코드를 읽거나, 직접 앱을 빌드하거나, 파일의 SHA-256 값을 릴리스 페이지의 값과 비교할 수 있습니다.

</details>

<details>
<summary>Android, iPhone, Linux 버전이 있나요?</summary>

아니요, Windows와 Mac만 지원합니다.

</details>

<details>
<summary>컴퓨터 두 대에서 쓸 수 있나요?</summary>

네, 하지만 데이터를 공유하지는 않습니다. 모두 옮기려면 한쪽에서 전체 백업을 만들고 다른 쪽에서 복원하세요.

</details>

<details>
<summary>나중에 언어를 바꿀 수 있나요?</summary>

네. 창 왼쪽 아래의 두 글자를 누르세요. 앱이 새 언어로 다시 열립니다.

</details>

## 개발자 안내

앱은 Python으로 작성되었습니다. 창은 [Qt for Python](https://www.qt.io/qt-for-python)으로 만들었습니다.

```mermaid
flowchart LR
  I["청구서<br>PDF, JPG, PNG"] --> L["글자 읽기"]
  L --> C["확인"]
  C -->|"모두 일치"| A["구매와 보증"]
  C -->|"의심스러움"| V["확인 필요"]
  V -->|"수정됨"| A
  A --> D["암호화된 데이터베이스"]
```

### 소스에서 실행

앱을 빌드할 때 쓴 Python 3.14가 필요합니다.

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

예제 데이터로 써 보려면:

```powershell
# Windows
$env:INVENTAIRE_DOSSIER = "$env:TEMP\inventaire_essai"
.venv\Scripts\python main.py --demo
```

```bash
# Mac
INVENTAIRE_DOSSIER=/tmp/inventaire_essai .venv/bin/python main.py --demo
```

### 앱 빌드하기

| 명령 | 결과 |
|---|---|
| `.venv\Scripts\python construire.py` | 테스트를 실행하고 `.exe`를 빌드해 시험한 다음 `dist\`에 넣습니다 |
| `bash construire_mac.sh` | Mac 앱과 `.dmg` 파일, Mac에서 실행 |
| `.venv\Scripts\python outils\creer_factures_exemple.py` | 시험용 가상 청구서를 만듭니다 |

### 테스트

`lancer_tests.bat`는 700개가 넘는 테스트를 실행합니다. 청구서 읽기, 보증, 암호화, 백업, PDF 파일, 언어, 화면을 다룹니다. 임시 폴더를 쓰므로 내 데이터는 건드리지 않습니다.

Mac 버전은 `.github/workflows/mac.yml` 파일을 통해 GitHub의 Mac에서 빌드되고 테스트됩니다.

### 프로젝트 구성

```
main.py                    시작 파일
construire.py              .exe 빌드
construire_mac.sh          Mac 앱 빌드
inventaire/                데이터베이스, 규칙, 보안, 백업
inventaire/factures/       청구서 읽기와 확인
inventaire/langues/        번역
inventaire/ia/             선택 사항인 로컬 AI
inventaire/ui/             화면
inventaire/simulateurs/    테스트용 가짜 서비스와 청구서
ressources/                아이콘, 글꼴, 그림, 글자 인식 데이터
tests/                     자동 테스트
```

코드와 주석은 프랑스어입니다. 택배 추적 같은 일부 기능은 더 이상 앱에 표시되지 않습니다.

### 언어 추가

1. `inventaire/langues/es.py`를 복사해 글을 번역합니다.
2. `inventaire/langues/__init__.py`의 `LANGUES`, `_WINDOWS`, `_embarquer`에 언어를 추가합니다.
3. `python -m pytest tests/test_langues.py`를 실행하면 빠진 글을 알려 줍니다.

## 문제 신고

[이슈](https://github.com/TGGSIO/PurchaseKeeper/issues)를 열고 다음을 적어 주세요:

- PurchaseKeeper 버전과 Windows 또는 macOS 버전;
- 무엇을 했고 무슨 일이 있었는지.

실제 청구서, 비밀번호, 복구 키는 절대 올리지 마세요.

번역 수정도 환영합니다. 아직 원어민의 검토를 받지 않았습니다.

## 프로젝트 후원

후원 여부와 관계없이 PurchaseKeeper는 무료입니다. 도움이 되었다면 개발을 후원할 수 있습니다.

- [GitHub Sponsors](https://github.com/sponsors/TGGSIO): GitHub 계정 필요
- [Ko-fi](https://ko-fi.com/tggsio): 계정 불필요

## 감사의 말

| 프로젝트 | 역할 | 라이선스 |
|---|---|---|
| [Qt for Python](https://www.qt.io/qt-for-python) | 창 | LGPL |
| [PyMuPDF](https://github.com/pymupdf/PyMuPDF) | PDF 파일 읽기 | AGPL |
| [Tesseract](https://github.com/tesseract-ocr/tesseract), [tesserocr](https://github.com/sirfz/tesserocr) | 글자 인식 | Apache 2.0, MIT |
| [cryptography](https://cryptography.io) | 암호화 | Apache 2.0, BSD |
| [openpyxl](https://openpyxl.readthedocs.io) | Excel 파일 | MIT |
| [Inter](https://rsms.me/inter/) | 글꼴 | OFL |

## 라이선스와 법적 고지

코드는 [MIT 라이선스](../LICENSE)로 공개됩니다. 다운로드용 앱에는 AGPL인 PyMuPDF도 들어 있어, 앱이나 수정한 버전을 배포하면 전체 소스 코드도 공개해야 합니다.

보증 날짜는 알림일 뿐 법률 조언이 아닙니다. PurchaseKeeper는 여기에 나온 상점이나 브랜드와 관련이 없습니다. 이미지 속 구매와 청구서는 지어낸 예입니다.
