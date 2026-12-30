<p align="center"><img src="logo.png" width="120" alt=""></p>

<h1 align="center">PurchaseKeeper</h1>

<p align="center">Bir fatura bırakın; uygulama alışverişi, fiyatını ve garantisini kaydetsin.<br>Windows ve Mac için ücretsiz bir uygulama. Reklam yok, hesap yok.</p>

<p align="center">
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="images/tr/button-windows.svg" height="46" alt="Windows için indir"></a>
  &nbsp;
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="images/tr/button-mac.svg" height="46" alt="Mac için indir"></a>
</p>

<p align="center"><a href="https://github.com/TGGSIO/PurchaseKeeper/releases/tag/v3.6.0-rust-beta">Windows için Rust sürümü (beta)</a></p>

<p align="center">
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="https://img.shields.io/github/v/release/TGGSIO/PurchaseKeeper?color=0071e3&amp;style=flat-square&amp;labelColor=3a3a3c&amp;label=version" alt="sürüm"></a>
  <a href="../LICENSE"><img src="https://img.shields.io/badge/_-MIT-0071e3?color=0071e3&amp;style=flat-square&amp;labelColor=3a3a3c&amp;label=license" alt="lisans MIT"></a>
</p>

<p align="center"><a href="../README.md">English</a> · <a href="README.fr.md">Français</a> · <a href="README.es.md">Español</a> · <a href="README.de.md">Deutsch</a> · <a href="README.it.md">Italiano</a> · <a href="README.pt.md">Português</a> · <a href="README.nl.md">Nederlands</a> · <a href="README.pl.md">Polski</a> · <b>Türkçe</b> · <a href="README.ru.md">Русский</a> · <a href="README.uk.md">Українська</a> · <a href="README.ar.md">العربية</a>‎ · <a href="README.fa.md">فارسی</a>‎ · <a href="README.ur.md">اردو</a>‎ · <a href="README.hi.md">हिन्दी</a> · <a href="README.bn.md">বাংলা</a> · <a href="README.ta.md">தமிழ்</a> · <a href="README.zh.md">简体中文</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.vi.md">Tiếng Việt</a> · <a href="README.th.md">ไทย</a> · <a href="README.id.md">Bahasa Indonesia</a> · <a href="README.tl.md">Filipino</a> · <a href="README.sw.md">Kiswahili</a></p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/tr/demo-sombre.webp">
    <img src="images/tr/demo.webp" width="820" alt="Pencereye bir fatura bırakmak: alışveriş, fiyatı ve garantisiyle oluşturulur">
  </picture>
</p>

## İçindekiler

- [Genel bakış](#genel-bakış)
- [Özellikler](#özellikler)
- [Kurulum](#kurulum)
- [Kullanım kılavuzu](#kullanım-kılavuzu)
- [Ayarlar](#ayarlar)
- [Biçimler](#biçimler)
- [Sorun giderme](#sorun-giderme)
- [Gizlilik ve güvenlik](#gizlilik-ve-güvenlik)
- [Sorular](#sorular)
- [Geliştiriciler için](#geliştiriciler-için)
- [Sorun bildirme](#sorun-bildirme)
- [Projeyi destekleme](#projeyi-destekleme)
- [Teşekkürler](#teşekkürler)
- [Lisans ve yasal bilgi](#lisans-ve-yasal-bilgi)

## Genel bakış

PurchaseKeeper satın aldıklarınızı takip eder: eşyayı, faturasını, fotoğraflarını, garantisini ve fiyatını. Pencereye bir fatura bırakırsınız, uygulama onu okur ve alışverişi oluşturur. Her şey tek bir pencerede olur ve kurulacak başka bir şey yoktur.

- **Otomatik**: mağaza, tarih, ürünler, fiyatlar ve sipariş numarası faturadan okunur, sonra kuruşuna kadar kontrol edilir.
- **Dikkatli**: bir şey tutmazsa hiçbir şey kaydedilmez. Uygulama neyi kontrol edeceğinizi gösterir.
- **Gizli**: her şey bilgisayarınızda, parolanızla şifrelenmiş olarak kalır.
- **Ücretsiz ve açık**: reklam yok, hesap yok, ücretli sürüm yok. Kodun tamamı burada.
- **25 dil**: Türkçe ve İngilizceden Arapça, Hintçe, Çince ve Japoncaya. Tam liste bu sayfanın başındadır.

### 3.6 sürümündeki yenilikler

- Uygulama **25 dilde** kullanılabiliyor.
- Arapça, Farsça ve Urducada pencerenin tamamı sağdan sola okunur.
- PDF dosyalarında başlıklar ve tutarlar daha iyi öne çıkıyor.

Her sürümdeki değişikliklerin listesi [sürümler sayfasında](https://github.com/TGGSIO/PurchaseKeeper/releases/latest).

## Özellikler

| Faturalar | |
|---|---|
| Dosyalar | PDF, JPG ve PNG; fotoğraflar ve ekran görüntüleri dahil (metin tanıma internetsiz çalışır) |
| Birden çok ürün | Her ürün için bir alışveriş; kargo ve indirimler aralarında bölüşülür |
| Birden çok fatura | Birden fazla fatura içeren dosya bölünür |
| Kontroller | Toplam, tarihler, tekrarlar. Şüpheli bir değer turuncu çerçeveyle gösterilir |
| Pazar yeri siparişleri | Gerçek fatura yoksa AliExpress sipariş ekranının görüntüsü işe yarar |

| Alışverişler ve garantiler | |
|---|---|
| Alışverişler | Arama, filtreler, liste veya kartlar, fotoğraflar, seri numaraları |
| Garantiler | Her eşyanın bitiş tarihi; yakında bitenler ana sayfada |
| Hatırlatma | Uygulama kapalıyken bile garanti bitmeden önce bildirim |
| Onarımlar | Her arıza için geçmişi ve belgeleriyle bir dosya |
| Arıza dosyası | Mağazaya mesaj, fotoğraf ve fatura tek bir PDF'te |
| Sigorta dosyası | Eşyalarınız, fiyatlar, fotoğraflar, seri numaraları ve asıl faturalarla tek PDF. İsteğe bağlı parola |
| Harcamalar | Aya ve kategoriye göre, önceki yılla karşılaştırmalı, CSV veya Excel'e aktarılabilir |

| Uygulama | |
|---|---|
| Güvenlik | Parola, şifreleme, kurtarma anahtarı |
| Yedekleme | Her açılışta otomatik, her hafta başka bir diske veya tek dosyada tam |
| Görünüm | Açık, koyu veya bilgisayarınız gibi |
| Diller | 25 dil; istediğiniz zaman değiştirebilirsiniz |
| Güncellemeler | Uygulama açılırken bildirilir |

## Kurulum

| Bilgisayar | Dosya | Gerekenler |
|---|---|---|
| Windows | `PurchaseKeeper.exe` | Windows 10 veya 11 (64 bit) |
| Apple çipli Mac (M1 veya sonrası) | `PurchaseKeeper_v3.6.0_Mac_Apple.dmg` | macOS 15 veya üstü |
| Intel işlemcili Mac | `PurchaseKeeper_v3.6.0_Mac_Intel.dmg` | macOS 15 veya üstü |

Bütün dosyalar [sürümler sayfasında](https://github.com/TGGSIO/PurchaseKeeper/releases/latest).

### Windows

1. Dosyayı indirin, istediğiniz klasöre koyun ve açın. Kurulacak bir şey yok.
2. Bir parola seçin, ardından kurtarma anahtarını yazın.

> **"Windows bilgisayarınızı korudu" mu?** Bu normaldir: sertifika her yıl para gerektirdiği için uygulama imzalı değildir. "Ek bilgi"ye, ardından "Yine de çalıştır"a tıklayın.

### Mac

1. Hangi Mac'e sahip olduğunuza bakın: Apple menüsü, "Bu Mac Hakkında".
2. Uygun dosyayı indirip açın.
3. PurchaseKeeper'ı Uygulamalar'a sürükleyin, ardından oradan açın.
4. Uygulama Apple tarafından imzalanmadığı için macOS ilk seferde engeller. Sistem Ayarları'nı, "Gizlilik ve Güvenlik"i açın, aşağı kaydırın ve "Yine de Aç"a tıklayın.
5. Bir parola seçin, ardından kurtarma anahtarını yazın.

> **Kurtarma anahtarınızı saklayın.** Parola ve bu anahtar olmadan verilerinizi kimse açamaz, uygulamanın yazarı bile.

Uygulama bilgisayarınızın dilinde başlar. Değiştirmek için sol alttaki iki harfe tıklayın ve dilinizi seçin.

### İndirdiğiniz dosyayı doğrulama

Her dosyanın SHA-256 parmak izi sürüm sayfasındadır. Sizinkiyle karşılaştırmak için:

```powershell
Get-FileHash .\PurchaseKeeper.exe
```

```bash
shasum -a 256 PurchaseKeeper_v3.6.0_Mac_Apple.dmg
```

### Güncelleme

Uygulama her açılışta yeni sürüm arar. **Sonra** düğmesine tıklarsanız bir hafta boyunca o sürümden söz etmez. Windows'ta **Yükle** düğmesine tıklayın: uygulama kapanır, güncellenir ve yeniden açılır. Mac'te indirme sayfasını açar: yeni uygulamayı Uygulamalar'a sürükleyin. Verileriniz değişmez.

3.1 ve önceki sürümlerde ve ilk 3.2.0 sürümünde bu yoktur: dosyayı bir kez kendiniz yenisiyle değiştirin.

### Kaldırma

- **Windows**: `PurchaseKeeper.exe` dosyasını silin.
- **Mac**: PurchaseKeeper'ı Uygulamalar'dan Çöp Sepeti'ne sürükleyin.

Verileriniz bilgisayarınızda kalır: silmek için [Kayıt yerleri](#kayıt-yerleri) bölümünde yazan klasörü silin.

## Kullanım kılavuzu

### Fatura ekle

1. Pencereye bir veya birkaç dosya bırakın, yapıştırın (Ctrl+V, Mac'te Cmd+V) veya **Fatura ekle** düğmesine tıklayın.
2. **Her şey tutuyor**: alışveriş oluşturulur. Açabilir, düzeltebilir veya geri alabilirsiniz.
3. **Bir şey yanlış**: fatura **Kontrol edilecek** bölümüne gider; sayfası, kontrol edilecek alanları belgenin yanında gösterir.

<p align="center"><img src="images/tr/verification.webp" width="760" alt="Şüpheli bir fatura: yanlış toplam turuncu çerçeveyle gösterilir, sonra düzeltilip kaydedilir"></p>

### Bir alışverişi bulma

**Alışverişler** her şeyi gösterir. Ada, mağazaya veya seri numarasına göre arayın; kategoriye, mağazaya veya yıla göre süzün; listeyi veya kartları seçin. Açmak için bir alışverişe tıklayın: ayrıntılar, garanti ve notlar, fotoğraflar ve faturalar.

<p align="center"><img src="images/tr/recherche.webp" width="760" alt="Bir alışverişi arama, ardından kartlara geçme"></p>

### Garantileri ve onarımları takip etme

**Garantiler**, her eşyanın daha ne kadar güvencede olduğunu gösterir: teslimattan itibaren yeni için 2 yıl, ikinci el için 1 yıl veya mağaza daha fazlasını veriyorsa daha uzun. Bir şey bozulursa **Onarımlar** bölümünde bir dosya açın.

**Ayarlar** bölümünde **Bitmeden haber ver**, uygulama kapalı olsa bile bilgisayarınızda oturum açtığınızda 1 hafta, 1 ay veya 3 ay önceden bildirim gösterir. Siz bir süre seçene kadar kapalıdır.

<p align="center"><img src="images/tr/garanties.webp" width="760" alt="Bitiş tarihine göre garantiler, ardından onarımlar"></p>

### Bozulursa

1. Alışverişi açın ve **Bozulursa** düğmesine tıklayın.
2. Sorunun ne olduğunu yazın. Mağazaya gidecek mesaj, tarihler ve numaralarla hazırdır.
3. **Mesajı kopyala** düğmesine veya mesajı, fotoğrafı ve faturayı tek PDF'te almak için **PDF dosyası oluştur…** düğmesine tıklayın.

<p align="center"><img src="images/tr/panne.webp" width="760" alt="Sorunu yazma, ardından mağaza için PDF oluşturma"></p>

### Sigorta dosyası hazırlama

**Alışverişler** bölümünde **Sigorta dosyası** düğmesine tıklayın. Tek bir PDF; fiyatlar, fotoğraflar, seri numaraları ve asıl faturalarla sahip olduğunuz her şeyi toplar. Örneğin bir hırsızlıktan sonra yalnızca bazı eşyaları almak için **Seç** düğmesine tıklayın. Uygulama eksikleri de gösterir ve bir parola ekleyebilirsiniz.

Bir kopyasını evinizin dışında saklayın.

<p align="center"><img src="images/tr/assurance.webp" width="760" alt="Sigorta dosyasını oluşturma, ardından PDF açılır"></p>

### Harcamalarınızı görme

**Harcamalar** her ayı ve her kategoriyi gösterir. **Dışa aktar** bir CSV veya Excel dosyası oluşturur.

<p align="center"><img src="images/tr/depenses.webp" width="760" alt="Aya ve kategoriye göre harcamalar, ardından dışa aktarma menüsü"></p>

### Yedekleme yapma

**Ayarlar** bölümünde **Başka bir diske kopya**, uygulama açıkken ve disk takılıyken seçtiğiniz klasöre her hafta tam yedek alır. Son 8 yedek saklanır. **Tam yedek** her şeyi içeren tek bir dosya oluşturur. **Yedeği geri yükle** onu geri yükler: yedeği aldığınız zamanki parola veya onun kurtarma anahtarı gerekir.

Windows'ta alınan bir yedek Mac'te geri yüklenebilir, tersi de geçerlidir.

### Yerel yapay zekâ (isteğe bağlı)

Bilgisayarınızda [Ollama](https://ollama.com) varsa uygulama bir eşyanın markasını, modelini ve kategorisini de önerebilir. Kurun, ardından `ollama pull gemma3:4b` komutunu çalıştırın. Öneriler, siz onaylayana kadar "tahmin" olarak işaretlenir. Ollama olmadan da diğer her şey aynı şekilde çalışır.

### Kısayollar

| İşlem | Nasıl |
|---|---|
| Fatura ekleme | Dosyaları pencereye bırakın veya Ctrl+V (Mac'te Cmd+V) |
| Liste veya menüde gezinme | Yukarı ve aşağı oklar |
| Seçili alışverişi açma veya onaylama | Enter |
| Paneli veya menüyü kapatma | Esc |
| Belgeyi yakınlaştırma | Fare tekerleğiyle Ctrl (Mac'te Cmd) |

## Ayarlar

Tema ve dil düğmeleri pencerenin sol altında da bulunur. Alışverişleriniz çevrilmez.

<p align="center"><img src="images/tr/reglages.webp" width="760" alt="Sol altta önce tema, sonra dil düğmesi"></p>

| Ayar | Ne yapar | Başlangıçta |
|---|---|---|
| **Tema** | Açık, koyu veya bilgisayarınız gibi | Koyu |
| **Dil** | Uygulama seçtiğiniz dilde yeniden açılır | Bilgisayarınızınki |
| **Bitmeden haber ver** | Garanti bitmeden 1 hafta, 1 ay veya 3 ay önce bildirim | Hiçbir zaman |
| **Alışverişleri otomatik oluştur** | Kapatırsanız her faturayı kendiniz kontrol edersiniz | Açık |
| **Varsayılan ödeme yöntemi** | Fatura nasıl ödediğinizi söylemiyorsa kullanılır | Hiçbiri |
| **Faturada “4’lü paket”** | Adediyle tek kayıt veya her eşya için ayrı kayıt | Adetli tek kayıt |
| **Otomatik kilitleme süresi** | Siz uzaktayken parolayı yeniden ister | 15 dakika |
| **Kurtarma anahtarı** | Yeni bir anahtar oluşturur. Eskisi artık çalışmaz | |
| **Veri klasörü** | Verilerinizi başka bir klasöre taşır | |
| **Başka bir diske kopya** | Her hafta tam yedek | Kapalı |
| **Alışverişleri içe aktar** | CSV dosyasından alışveriş ekler | |
| **Her açılışta ara** | Uygulamanın yeni sürümünü arar | Açık |

## Biçimler

| Faturalar | Bilmekte fayda var |
|---|---|
| PDF | En iyi seçim: metin doğrudan okunur |
| JPG, PNG, taranmış PDF | Metin tanımayla okunur. Görüntü net ve düz olmalıdır |

| Uygulamanın oluşturduğu dosyalar | Biçimler |
|---|---|
| Sigorta dosyası | PDF, parolalı veya parolasız |
| Arıza dosyası | PDF |
| Harcamalar | CSV veya Excel, parolalı veya parolasız |
| Tam yedek | ZIP, şifreli |

## Sorun giderme

| Sorun | Çözüm |
|---|---|
| Bir fatura yanlış okundu | Onaylamadan önce sayfasında düzeltin. Mağazanın net bir PDF'i fotoğraftan daha iyi sonuç verir |
| Uygulama bir faturanın zaten içe aktarıldığını söylüyor | Hiçbir şey iki kez oluşturulmadı: alışveriş zaten uygulamada |
| Parolamı unuttum | Kilit ekranında kurtarma anahtarınızı kullanın |
| Haftalık yedek gecikti | Seçtiğiniz diski takın ve uygulamayı bir süre açık bırakın |
| Windows'ta hatırlatma gelmiyor | Ayarlar, "Uygulamalar", "Başlangıç" bölümünde PurchaseKeeper'a izin verildiğini kontrol edin |
| Mac'te hatırlatma gelmiyor | Sistem Ayarları, "Genel", "Giriş Öğeleri" bölümünde PurchaseKeeper'a izin verildiğini kontrol edin |
| Uygulama güncelleme bulamıyor | İnternet bağlantınızı kontrol edin veya [sürümler sayfasına](https://github.com/TGGSIO/PurchaseKeeper/releases/latest) bakın |

Sorun sürerse [bildirin](#sorun-bildirme).

## Gizlilik ve güvenlik

PurchaseKeeper hiçbir şey toplamaz: hesap yok, istatistik yok, reklam yok. Alışverişleriniz, faturalarınız ve fotoğraflarınız asla bir yere gönderilmez. Yalnızca şu hizmetlere bağlanır:

| Hizmet | Neden | Ne zaman |
|---|---|---|
| GitHub | Güncelleme aramak için. Her web sitesi gibi IP adresinizi görür | Uygulama her açıldığında, kapatılabilir |
| Ollama | Kendi bilgisayarınızda marka veya kategori önermek için | Yalnızca kurduysanız |

- Veritabanı, faturalar, fotoğraflar ve yedekler şifrelidir (AES-256-GCM). Anahtar parolanızla korunur (Argon2id).
- Parola hiçbir yere yazılmaz.
- Hatırlatmayı açarsanız garantilerinizin bitiş tarihleri `config.json` içinde, ad ve fiyat olmadan, şifresiz saklanır: bildirim siz parolanızı yazmadan önce gösterilir. PurchaseKeeper ayrıca bilgisayarınızla başlayan programlara eklenir.
- Hata günlüğü yalnızca hatanın türünü ve programdaki yerini tutar, verilerinizi asla tutmaz.
- PDF, CSV ve Excel dosyalarını, parola koymadığınız sürece, elinde bulunduran herkes okuyabilir.

Şifreleme bağımsız bir uzman tarafından incelenmemiştir.

### Kayıt yerleri

- **Windows**: `%LOCALAPPDATA%\PurchaseKeeper`. 3.1 veya önceki bir sürümü kullandıysanız verileriniz `%LOCALAPPDATA%\InventaireDepenses` içinde kalır.
- **Mac**: `~/Library/Application Support/PurchaseKeeper`

**Ayarlar** bölümünde başka bir klasör seçebilirsiniz.

| Öğe | İçerik |
|---|---|
| `inventaire.db` | Alışverişler, garantiler, harcamalar |
| `securite.json` | Verilerinizi parolanızla açmak için gerekenler. Silmeyin |
| `factures`, `photos`, `pieces` | Dosyalarınız, şifreli |
| `sauvegardes` | Son 14 açılışın her birindeki veritabanı |

## Sorular

<details>
<summary>Gerçekten ücretsiz mi?</summary>

Evet. Reklam ve satın alınacak bir şey yok.

Bağışlar isteğe bağlıdır ve hiçbir özelliğin kilidini açmaz.

</details>

<details>
<summary>Fransızca olmayan faturaları okuyabilir mi?</summary>

Avro cinsinden Fransız faturaları için yapılmıştır. Diğerleri yanlış okunabilir: onaylamadan önce kontrol edin.

</details>

<details>
<summary>Antivirüsüm veya Windows neden uyarı gösteriyor?</summary>

Çünkü uygulama imzalı değil ve henüz az kişi indirdi. Kodun tamamını burada okuyabilir, uygulamayı kendiniz derleyebilir veya dosyanızın parmak izini sürüm sayfasındakiyle karşılaştırabilirsiniz.

</details>

<details>
<summary>Android, iPhone veya Linux sürümü var mı?</summary>

Hayır, yalnızca Windows ve Mac için.

</details>

<details>
<summary>İki bilgisayarda kullanabilir miyim?</summary>

Evet, ancak verilerini paylaşmazlar. Her şeyi taşımak için birinde tam yedek alın ve diğerinde geri yükleyin.

</details>

<details>
<summary>Dili sonradan değiştirebilir miyim?</summary>

Evet. Pencerenin sol altındaki iki harfe tıklayın. Uygulama yeni dilde yeniden açılır.

</details>

## Geliştiriciler için

Uygulama Python ile yazılmıştır. Penceresi [Qt for Python](https://www.qt.io/qt-for-python) ile yapılmıştır.

```mermaid
flowchart LR
  I["Fatura<br>PDF, JPG, PNG"] --> L["Metnin okunması"]
  L --> C["Kontroller"]
  C -->|"her şey tutuyor"| A["Alışveriş ve garanti"]
  C -->|"şüphe var"| V["Kontrol edilecek"]
  V -->|"düzeltildi"| A
  A --> D["Şifreli veritabanı"]
```

### Kaynak koddan çalıştırma

Uygulamanın derlendiği sürüm olan Python 3.14 gerekir.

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

Örnek verilerle denemek için:

```powershell
# Windows
$env:INVENTAIRE_DOSSIER = "$env:TEMP\inventaire_essai"
.venv\Scripts\python main.py --demo
```

```bash
# Mac
INVENTAIRE_DOSSIER=/tmp/inventaire_essai .venv/bin/python main.py --demo
```

### Uygulamayı derleme

| Komut | Sonuç |
|---|---|
| `.venv\Scripts\python construire.py` | Testleri çalıştırır, `.exe` dosyasını derler, dener ve `dist\` içine koyar |
| `bash construire_mac.sh` | Mac uygulaması ve `.dmg` dosyası, bir Mac'te |
| `.venv\Scripts\python outils\creer_factures_exemple.py` | Denemek için uydurma faturalar oluşturur |

### Testler

`lancer_tests.bat` 700'den fazla test çalıştırır: fatura okuma, garantiler, şifreleme, yedekler, PDF dosyaları, diller ve arayüz. Geçici klasörler kullanırlar, kendi verilerinize dokunulmaz.

Mac sürümü GitHub'ın Mac'lerinde `.github/workflows/mac.yml` ile derlenir ve test edilir.

### Proje yapısı

```
main.py                    giriş noktası
construire.py              .exe dosyasını derler
construire_mac.sh          Mac uygulamasını derler
inventaire/                veritabanı, kurallar, güvenlik, yedekler
inventaire/factures/       faturaların okunması ve kontrolü
inventaire/langues/        çeviriler
inventaire/ia/             isteğe bağlı yerel yapay zekâ
inventaire/ui/             arayüz
inventaire/simulateurs/    testler için sahte hizmetler ve faturalar
ressources/                simge, yazı tipi, resimler, metin tanıma verileri
tests/                     otomatik testler
```

Kod ve yorumları Fransızcadır. Kargo takibi gibi birkaç bölüm artık uygulamada gösterilmez.

### Dil ekleme

1. `inventaire/langues/es.py` dosyasını kopyalayın ve metinlerini çevirin.
2. Dili `inventaire/langues/__init__.py` içindeki `LANGUES`, `_WINDOWS` ve `_embarquer` bölümlerine ekleyin.
3. `python -m pytest tests/test_langues.py` komutunu çalıştırın: eksik metinleri gösterir.

## Sorun bildirme

Bir [sorun kaydı](https://github.com/TGGSIO/PurchaseKeeper/issues) açın ve şunları yazın:

- PurchaseKeeper sürümünüz ve Windows veya macOS sürümünüz;
- ne yaptığınızı ve ne olduğunu.

Gerçek bir faturayı, parolanızı veya kurtarma anahtarınızı asla yayımlamayın.

Çeviri düzeltmeleri de memnuniyetle karşılanır: ana dili konuşanlar henüz gözden geçirmedi.

## Projeyi destekleme

Bağış yapsanız da yapmasanız da PurchaseKeeper ücretsizdir. İşinize yarıyorsa geliştirilmesine destek olabilirsiniz:

- [GitHub Sponsors](https://github.com/sponsors/TGGSIO): GitHub hesabıyla
- [Ko-fi](https://ko-fi.com/tggsio): hesap gerekmez

## Teşekkürler

| Proje | Rolü | Lisans |
|---|---|---|
| [Qt for Python](https://www.qt.io/qt-for-python) | Pencere | LGPL |
| [PyMuPDF](https://github.com/pymupdf/PyMuPDF) | PDF dosyalarını okuma | AGPL |
| [Tesseract](https://github.com/tesseract-ocr/tesseract), [tesserocr](https://github.com/sirfz/tesserocr) | Metin tanıma | Apache 2.0, MIT |
| [cryptography](https://cryptography.io) | Şifreleme | Apache 2.0, BSD |
| [openpyxl](https://openpyxl.readthedocs.io) | Excel dosyaları | MIT |
| [Inter](https://rsms.me/inter/) | Yazı tipi | OFL |

## Lisans ve yasal bilgi

Kod [MIT lisansı](../LICENSE) ile yayımlanır. İndirilen uygulama, AGPL lisanslı PyMuPDF'i de içerir: uygulamayı veya değiştirilmiş bir sürümünü dağıtırsanız tüm kaynak kodunu da erişilebilir yapmanız gerekir.

Garanti tarihleri hatırlatmadır, hukuki tavsiye değildir. PurchaseKeeper burada adı geçen mağaza ve markalarla bağlantılı değildir. Görsellerdeki alışverişler ve faturalar uydurma örneklerdir.
