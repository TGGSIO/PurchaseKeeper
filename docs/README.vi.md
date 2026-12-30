<p align="center"><img src="logo.png" width="120" alt=""></p>

<h1 align="center">PurchaseKeeper</h1>

<p align="center">Thả một hóa đơn, ứng dụng sẽ lưu lần mua, giá và bảo hành.<br>Ứng dụng miễn phí cho Windows và Mac. Không quảng cáo, không tài khoản.</p>

<p align="center">
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="images/vi/button-windows.svg" height="46" alt="Tải cho Windows"></a>
  &nbsp;
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="images/vi/button-mac.svg" height="46" alt="Tải cho Mac"></a>
</p>

<p align="center"><a href="https://github.com/TGGSIO/PurchaseKeeper/releases/tag/v3.6.0-rust-beta">Phiên bản Rust cho Windows (beta)</a></p>

<p align="center">
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="https://img.shields.io/github/v/release/TGGSIO/PurchaseKeeper?color=0071e3&amp;style=flat-square&amp;labelColor=3a3a3c&amp;label=version" alt="phiên bản"></a>
  <a href="../LICENSE"><img src="https://img.shields.io/badge/_-MIT-0071e3?color=0071e3&amp;style=flat-square&amp;labelColor=3a3a3c&amp;label=license" alt="giấy phép MIT"></a>
</p>

<p align="center"><a href="../README.md">English</a> · <a href="README.fr.md">Français</a> · <a href="README.es.md">Español</a> · <a href="README.de.md">Deutsch</a> · <a href="README.it.md">Italiano</a> · <a href="README.pt.md">Português</a> · <a href="README.nl.md">Nederlands</a> · <a href="README.pl.md">Polski</a> · <a href="README.tr.md">Türkçe</a> · <a href="README.ru.md">Русский</a> · <a href="README.uk.md">Українська</a> · <a href="README.ar.md">العربية</a>‎ · <a href="README.fa.md">فارسی</a>‎ · <a href="README.ur.md">اردو</a>‎ · <a href="README.hi.md">हिन्दी</a> · <a href="README.bn.md">বাংলা</a> · <a href="README.ta.md">தமிழ்</a> · <a href="README.zh.md">简体中文</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <b>Tiếng Việt</b> · <a href="README.th.md">ไทย</a> · <a href="README.id.md">Bahasa Indonesia</a> · <a href="README.tl.md">Filipino</a> · <a href="README.sw.md">Kiswahili</a></p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/vi/demo-sombre.webp">
    <img src="images/vi/demo.webp" width="820" alt="Thả hóa đơn vào cửa sổ: lần mua được tạo kèm giá và bảo hành">
  </picture>
</p>

## Mục lục

- [Giới thiệu](#giới-thiệu)
- [Tính năng](#tính-năng)
- [Cài đặt ứng dụng](#cài-đặt-ứng-dụng)
- [Hướng dẫn sử dụng](#hướng-dẫn-sử-dụng)
- [Cài đặt](#cài-đặt)
- [Định dạng](#định-dạng)
- [Khắc phục sự cố](#khắc-phục-sự-cố)
- [Quyền riêng tư và bảo mật](#quyền-riêng-tư-và-bảo-mật)
- [Câu hỏi](#câu-hỏi)
- [Dành cho nhà phát triển](#dành-cho-nhà-phát-triển)
- [Báo sự cố](#báo-sự-cố)
- [Ủng hộ dự án](#ủng-hộ-dự-án)
- [Ghi công](#ghi-công)
- [Giấy phép và thông tin pháp lý](#giấy-phép-và-thông-tin-pháp-lý)

## Giới thiệu

PurchaseKeeper ghi lại những gì bạn mua: món đồ, hóa đơn, ảnh, bảo hành và giá. Bạn thả hóa đơn vào cửa sổ, ứng dụng đọc và tạo lần mua. Mọi thứ diễn ra trong một cửa sổ, và không cần cài thêm gì.

- **Tự động**: cửa hàng, ngày, món hàng, giá và số đơn hàng được đọc từ hóa đơn, rồi kiểm tra đến từng xu.
- **Cẩn thận**: nếu có gì không khớp, không có gì được lưu. Ứng dụng chỉ cho bạn chỗ cần kiểm tra.
- **Riêng tư**: mọi thứ nằm lại trên máy của bạn, được mã hóa bằng mật khẩu của bạn.
- **Miễn phí và mở**: không quảng cáo, không tài khoản, không bản trả phí. Toàn bộ mã nguồn ở đây.
- **25 ngôn ngữ**: từ tiếng Việt và tiếng Anh đến tiếng Ả Rập, Hindi, Trung và Nhật. Danh sách đầy đủ ở đầu trang này.

### Có gì mới trong phiên bản 3.6

- Ứng dụng có **25 ngôn ngữ**.
- Với tiếng Ả Rập, Ba Tư và Urdu, cả cửa sổ đọc từ phải sang trái.
- Trong tệp PDF, tiêu đề và số tiền nổi bật hơn.

Danh sách thay đổi của từng phiên bản ở [trang phát hành](https://github.com/TGGSIO/PurchaseKeeper/releases/latest).

## Tính năng

| Hóa đơn | |
|---|---|
| Tệp | PDF, JPG và PNG, kể cả ảnh chụp và ảnh màn hình (nhận dạng chữ hoạt động không cần mạng) |
| Nhiều món hàng | Mỗi món một lần mua, phí giao hàng và giảm giá được chia đều theo món |
| Nhiều hóa đơn | Tệp chứa nhiều hơn một hóa đơn sẽ được tách ra |
| Kiểm tra | Tổng tiền, ngày, trùng lặp. Giá trị đáng ngờ được khoanh màu cam |
| Đơn hàng trên sàn thương mại | Ảnh màn hình đơn AliExpress dùng được khi không có hóa đơn thật |

| Mua sắm và bảo hành | |
|---|---|
| Các lần mua | Tìm kiếm, bộ lọc, danh sách hoặc thẻ, ảnh, số sê-ri |
| Các bảo hành | Ngày hết hạn của từng món, và những món sắp hết hiện ở trang chủ |
| Nhắc nhở | Thông báo trước khi hết bảo hành, kể cả khi ứng dụng đã đóng |
| Sửa chữa | Mỗi lần hỏng một hồ sơ, kèm lịch sử và giấy tờ |
| Hồ sơ hỏng hóc | Tin nhắn cho cửa hàng, ảnh và hóa đơn trong một PDF |
| Hồ sơ bảo hiểm | Một PDF gồm đồ đạc, giá, ảnh, số sê-ri và hóa đơn gốc. Mật khẩu tùy chọn |
| Chi tiêu | Theo tháng và theo loại, so với năm trước, xuất ra CSV hoặc Excel |

| Ứng dụng | |
|---|---|
| Bảo mật | Mật khẩu, mã hóa, khóa khôi phục |
| Sao lưu | Tự động mỗi lần mở, hằng tuần sang ổ đĩa khác, hoặc đầy đủ trong một tệp |
| Giao diện | Sáng, tối hoặc theo máy tính |
| Ngôn ngữ | 25, và bạn có thể đổi bất cứ lúc nào |
| Cập nhật | Được báo khi ứng dụng khởi động |

## Cài đặt ứng dụng

| Máy tính | Tệp | Bạn cần |
|---|---|---|
| Windows | `PurchaseKeeper.exe` | Windows 10 hoặc 11 (64-bit) |
| Mac có chip Apple (M1 trở lên) | `PurchaseKeeper_v3.6.0_Mac_Apple.dmg` | macOS 15 trở lên |
| Mac có bộ xử lý Intel | `PurchaseKeeper_v3.6.0_Mac_Intel.dmg` | macOS 15 trở lên |

Tất cả các tệp ở [trang phát hành](https://github.com/TGGSIO/PurchaseKeeper/releases/latest).

### Windows

1. Tải tệp, đặt vào thư mục bạn muốn rồi mở. Không cần cài đặt gì.
2. Chọn mật khẩu, rồi ghi lại khóa khôi phục.

> **Thấy "Windows protected your PC"?** Điều đó bình thường: ứng dụng chưa được ký, vì chứng chỉ tốn tiền mỗi năm. Nhấp "More info", rồi "Run anyway".

### Mac

1. Xem bạn có loại Mac nào: menu Apple, "Giới thiệu về máy Mac này".
2. Tải tệp tương ứng và mở ra.
3. Kéo PurchaseKeeper vào Ứng dụng, rồi mở từ đó.
4. macOS chặn ở lần đầu, vì ứng dụng không được Apple ký. Mở Cài đặt hệ thống, "Quyền riêng tư & Bảo mật", cuộn xuống và nhấp "Vẫn mở".
5. Chọn mật khẩu, rồi ghi lại khóa khôi phục.

> **Hãy giữ khóa khôi phục.** Không có mật khẩu và không có khóa này, không ai mở được dữ liệu của bạn, kể cả tác giả ứng dụng.

Ứng dụng khởi động bằng ngôn ngữ của máy. Để đổi, nhấp hai chữ cái ở góc dưới bên trái và chọn ngôn ngữ.

### Kiểm tra tệp đã tải

Mã SHA-256 của mỗi tệp có trên trang phát hành. Để so sánh với tệp của bạn:

```powershell
Get-FileHash .\PurchaseKeeper.exe
```

```bash
shasum -a 256 PurchaseKeeper_v3.6.0_Mac_Apple.dmg
```

### Cập nhật

Ứng dụng tìm phiên bản mới mỗi lần khởi động. Nếu bạn nhấp **Để sau**, nó không nhắc lại phiên bản đó trong một tuần. Trên Windows, nhấp **Cài đặt bản này**: ứng dụng đóng, cập nhật rồi mở lại. Trên Mac, nó mở trang tải về: kéo ứng dụng mới vào Ứng dụng. Dữ liệu của bạn không đổi.

Phiên bản 3.1 trở về trước, và bản 3.2.0 đầu tiên, không có tính năng này: hãy tự thay tệp bằng tệp mới một lần.

### Gỡ cài đặt

- **Windows**: xóa `PurchaseKeeper.exe`.
- **Mac**: kéo PurchaseKeeper từ Ứng dụng vào Thùng rác.

Dữ liệu vẫn ở trên máy của bạn: để xóa, hãy xóa thư mục nêu trong [Nơi lưu trữ](#nơi-lưu-trữ).

## Hướng dẫn sử dụng

### Thêm hóa đơn

1. Thả một hoặc nhiều tệp vào cửa sổ, dán chúng (Ctrl+V, hoặc Cmd+V trên Mac), hoặc nhấp **Thêm hóa đơn**.
2. **Mọi thứ khớp**: lần mua được tạo. Bạn có thể mở, sửa hoặc hoàn tác.
3. **Có gì đó sai**: hóa đơn vào mục **Cần kiểm tra**, và trang của nó hiện các ô cần kiểm tra bên cạnh tài liệu.

<p align="center"><img src="images/vi/verification.webp" width="760" alt="Một hóa đơn đáng ngờ: tổng tiền sai được khoanh màu cam, rồi được sửa và lưu"></p>

### Tìm một lần mua

**Các lần mua** hiện tất cả. Tìm theo tên, cửa hàng hoặc số sê-ri, lọc theo loại, cửa hàng hoặc năm, và chọn danh sách hay thẻ. Nhấp một lần mua để mở: chi tiết, bảo hành và ghi chú, ảnh và hóa đơn.

<p align="center"><img src="images/vi/recherche.webp" width="760" alt="Tìm một lần mua, rồi chuyển sang dạng thẻ"></p>

### Theo dõi bảo hành và sửa chữa

**Các bảo hành** cho biết mỗi món còn được bảo hành bao lâu: 2 năm với đồ mới, 1 năm với đồ cũ, tính từ lúc nhận hàng, hoặc lâu hơn nếu cửa hàng cho thêm. Nếu có gì hỏng, mở hồ sơ trong **Sửa chữa**.

Trong **Cài đặt**, **Báo trước khi hết hạn** hiện thông báo trước 1 tuần, 1 tháng hoặc 3 tháng khi bạn đăng nhập máy, kể cả khi ứng dụng đã đóng. Mục này tắt cho đến khi bạn chọn thời hạn.

<p align="center"><img src="images/vi/garanties.webp" width="760" alt="Bảo hành xếp theo ngày hết hạn, rồi đến sửa chữa"></p>

### Khi bị hỏng

1. Mở lần mua và nhấp **Khi bị hỏng**.
2. Viết hỏng chỗ nào. Tin nhắn cho cửa hàng đã sẵn sàng, kèm ngày và các số.
3. Nhấp **Sao chép tin nhắn**, hoặc **Tạo hồ sơ PDF…** để có tin nhắn, ảnh và hóa đơn trong một PDF.

<p align="center"><img src="images/vi/panne.webp" width="760" alt="Viết hỏng chỗ nào, rồi tạo PDF cho cửa hàng"></p>

### Chuẩn bị hồ sơ bảo hiểm

Trong **Các lần mua**, nhấp **Hồ sơ bảo hiểm**. Một PDF gom mọi thứ bạn có, kèm giá, ảnh, số sê-ri và hóa đơn gốc. Nhấp **Chọn** để chỉ giữ vài món, ví dụ sau khi bị trộm. Ứng dụng cũng cho biết còn thiếu gì, và bạn có thể thêm mật khẩu.

Hãy giữ một bản ở nơi khác ngoài nhà.

<p align="center"><img src="images/vi/assurance.webp" width="760" alt="Tạo hồ sơ bảo hiểm, rồi PDF mở ra"></p>

### Xem chi tiêu

**Chi tiêu** hiện từng tháng và từng loại. **Xuất** tạo tệp CSV hoặc Excel.

<p align="center"><img src="images/vi/depenses.webp" width="760" alt="Chi tiêu theo tháng và theo loại, rồi đến menu xuất"></p>

### Sao lưu dữ liệu

Trong **Cài đặt**, **Bản sao trên ổ đĩa khác** tạo bản sao lưu đầy đủ hằng tuần trong thư mục bạn chọn, khi ứng dụng đang mở và ổ đĩa được cắm. Giữ lại 8 bản gần nhất. **Sao lưu đầy đủ** tạo một tệp chứa tất cả. **Khôi phục bản sao lưu** đưa dữ liệu trở lại: cần mật khẩu lúc bạn sao lưu, hoặc khóa khôi phục của bản đó.

Bản sao lưu tạo trên Windows có thể khôi phục trên Mac, và ngược lại.

### AI trên máy (tùy chọn)

Có [Ollama](https://ollama.com) trên máy, ứng dụng còn có thể gợi ý hãng, mẫu và loại của món đồ. Cài đặt rồi chạy `ollama pull gemma3:4b`. Gợi ý được đánh dấu "phỏng đoán" cho đến khi bạn xác nhận. Không có Ollama, mọi thứ khác vẫn chạy như thường.

### Phím tắt

| Thao tác | Cách làm |
|---|---|
| Thêm hóa đơn | Thả tệp vào cửa sổ, hoặc Ctrl+V (Cmd+V trên Mac) |
| Di chuyển trong danh sách hoặc menu | Mũi tên lên và xuống |
| Mở lần mua đang chọn, hoặc xác nhận | Enter |
| Đóng bảng hoặc menu | Esc |
| Phóng to tài liệu | Ctrl (Cmd trên Mac) cùng con lăn chuột |

## Cài đặt

Nút giao diện và nút ngôn ngữ cũng có ở góc dưới bên trái cửa sổ. Các lần mua của bạn không được dịch.

<p align="center"><img src="images/vi/reglages.webp" width="760" alt="Nút giao diện, rồi nút ngôn ngữ, ở góc dưới bên trái"></p>

| Mục | Tác dụng | Ban đầu |
|---|---|---|
| **Giao diện** | Sáng, tối hoặc theo máy tính | Tối |
| **Ngôn ngữ** | Ứng dụng mở lại bằng ngôn ngữ bạn chọn | Theo máy tính |
| **Báo trước khi hết hạn** | Thông báo trước khi hết bảo hành 1 tuần, 1 tháng hoặc 3 tháng | Không bao giờ |
| **Tự động tạo lần mua** | Nếu tắt, bạn tự kiểm tra từng hóa đơn | Bật |
| **Cách thanh toán mặc định** | Dùng khi hóa đơn không ghi cách bạn trả tiền | Không có gì |
| **“Bộ 4” trên hóa đơn** | Một mục kèm số lượng, hoặc mỗi món một mục | Một phiếu có số lượng |
| **Thời gian tự khóa** | Hỏi lại mật khẩu khi bạn vắng mặt | 15 phút |
| **Khóa khôi phục** | Tạo khóa mới. Khóa cũ không còn dùng được | |
| **Thư mục dữ liệu** | Chuyển dữ liệu sang thư mục khác | |
| **Bản sao trên ổ đĩa khác** | Bản sao lưu đầy đủ hằng tuần | Tắt |
| **Nhập các lần mua** | Thêm các lần mua từ tệp CSV | |
| **Tìm bản mới mỗi khi mở** | Tìm phiên bản mới của ứng dụng | Bật |

## Định dạng

| Hóa đơn | Nên biết |
|---|---|
| PDF | Lựa chọn tốt nhất: chữ được đọc trực tiếp |
| JPG, PNG, PDF quét | Đọc bằng nhận dạng chữ. Ảnh phải rõ và thẳng |

| Tệp do ứng dụng tạo | Định dạng |
|---|---|
| Hồ sơ bảo hiểm | PDF, có hoặc không có mật khẩu |
| Hồ sơ hỏng hóc | PDF |
| Chi tiêu | CSV hoặc Excel, có hoặc không có mật khẩu |
| Sao lưu đầy đủ | ZIP, đã mã hóa |

## Khắc phục sự cố

| Sự cố | Cách xử lý |
|---|---|
| Hóa đơn bị đọc sai | Sửa trên trang của nó trước khi xác nhận. PDF rõ nét từ cửa hàng tốt hơn ảnh chụp |
| Ứng dụng báo hóa đơn đã được nhập | Không có gì bị tạo hai lần: lần mua đã có trong ứng dụng |
| Tôi quên mật khẩu | Ở màn hình khóa, hãy dùng khóa khôi phục |
| Bản sao lưu hằng tuần bị trễ | Cắm ổ đĩa đã chọn và để ứng dụng mở một lúc |
| Không có nhắc nhở trên Windows | Kiểm tra PurchaseKeeper đã được cho phép trong Settings, "Apps", "Startup" |
| Không có nhắc nhở trên Mac | Kiểm tra PurchaseKeeper đã được cho phép trong Cài đặt hệ thống, "Cài đặt chung", "Mục đăng nhập" |
| Ứng dụng không tìm thấy bản cập nhật | Kiểm tra kết nối mạng, hoặc xem [trang phát hành](https://github.com/TGGSIO/PurchaseKeeper/releases/latest) |

Nếu vẫn còn sự cố, hãy [báo cho chúng tôi](#báo-sự-cố).

## Quyền riêng tư và bảo mật

PurchaseKeeper không thu thập gì: không tài khoản, không thống kê, không quảng cáo. Các lần mua, hóa đơn và ảnh của bạn không bao giờ được gửi đi đâu. Ứng dụng chỉ liên lạc với các dịch vụ này:

| Dịch vụ | Để làm gì | Khi nào |
|---|---|---|
| GitHub | Để tìm bản cập nhật. Như mọi trang web, nó thấy địa chỉ IP của bạn | Mỗi lần mở ứng dụng, có thể tắt |
| Ollama | Để gợi ý hãng hoặc loại, ngay trên máy của bạn | Chỉ khi bạn đã cài nó |

- Cơ sở dữ liệu, hóa đơn, ảnh và bản sao lưu đều được mã hóa (AES-256-GCM). Khóa được bảo vệ bằng mật khẩu của bạn (Argon2id).
- Mật khẩu không được ghi ở bất kỳ đâu.
- Nếu bạn bật nhắc nhở, ngày hết bảo hành được giữ không mã hóa trong `config.json`, không kèm tên hay giá: thông báo hiện ra trước khi bạn nhập mật khẩu. PurchaseKeeper cũng được thêm vào các chương trình khởi động cùng máy.
- Nhật ký lỗi chỉ chứa loại lỗi và vị trí của nó trong chương trình, không bao giờ chứa dữ liệu của bạn.
- Ai có tệp PDF, CSV và Excel đều đọc được, trừ khi bạn đặt mật khẩu cho chúng.

Phần mã hóa chưa được chuyên gia độc lập đánh giá.

### Nơi lưu trữ

- **Windows**: `%LOCALAPPDATA%\PurchaseKeeper`. Nếu bạn từng dùng phiên bản 3.1 trở về trước, dữ liệu vẫn ở `%LOCALAPPDATA%\InventaireDepenses`.
- **Mac**: `~/Library/Application Support/PurchaseKeeper`

Bạn có thể chọn thư mục khác trong **Cài đặt**.

| Mục | Nội dung |
|---|---|
| `inventaire.db` | Lần mua, bảo hành, chi tiêu |
| `securite.json` | Thứ cần để mở dữ liệu bằng mật khẩu. Đừng xóa |
| `factures`, `photos`, `pieces` | Tệp của bạn, đã mã hóa |
| `sauvegardes` | Cơ sở dữ liệu ở mỗi lần trong 14 lần khởi động gần nhất |

## Câu hỏi

<details>
<summary>Có thật sự miễn phí không?</summary>

Có. Không có quảng cáo và không có gì phải mua.

Việc ủng hộ là tự nguyện và không mở khóa thêm gì.

</details>

<details>
<summary>Ứng dụng có đọc được hóa đơn không phải tiếng Pháp không?</summary>

Ứng dụng được làm cho hóa đơn Pháp, bằng euro. Hóa đơn khác có thể bị đọc sai: hãy kiểm tra trước khi xác nhận.

</details>

<details>
<summary>Vì sao phần mềm diệt virus hoặc Windows cảnh báo?</summary>

Vì ứng dụng chưa được ký và chưa nhiều người tải. Bạn có thể đọc toàn bộ mã ở đây, tự dựng ứng dụng, hoặc so sánh mã SHA-256 của tệp với mã trên trang phát hành.

</details>

<details>
<summary>Có phiên bản cho Android, iPhone hay Linux không?</summary>

Không, chỉ có cho Windows và Mac.

</details>

<details>
<summary>Tôi có thể dùng trên hai máy không?</summary>

Có, nhưng hai máy không dùng chung dữ liệu. Để chuyển tất cả, sao lưu đầy đủ trên một máy rồi khôi phục trên máy kia.

</details>

<details>
<summary>Tôi có thể đổi ngôn ngữ sau này không?</summary>

Có. Nhấp hai chữ cái ở góc dưới bên trái cửa sổ. Ứng dụng mở lại bằng ngôn ngữ mới.

</details>

## Dành cho nhà phát triển

Ứng dụng được viết bằng Python. Cửa sổ được làm bằng [Qt for Python](https://www.qt.io/qt-for-python).

```mermaid
flowchart LR
  I["Hóa đơn<br>PDF, JPG, PNG"] --> L["Đọc chữ"]
  L --> C["Kiểm tra"]
  C -->|"mọi thứ khớp"| A["Lần mua và bảo hành"]
  C -->|"có nghi ngờ"| V["Cần kiểm tra"]
  V -->|"đã sửa"| A
  A --> D["Cơ sở dữ liệu mã hóa"]
```

### Chạy từ mã nguồn

Bạn cần Python 3.14, phiên bản dùng để dựng ứng dụng.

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

Để thử với dữ liệu mẫu:

```powershell
# Windows
$env:INVENTAIRE_DOSSIER = "$env:TEMP\inventaire_essai"
.venv\Scripts\python main.py --demo
```

```bash
# Mac
INVENTAIRE_DOSSIER=/tmp/inventaire_essai .venv/bin/python main.py --demo
```

### Dựng ứng dụng

| Lệnh | Kết quả |
|---|---|
| `.venv\Scripts\python construire.py` | Chạy các bài kiểm tra, dựng `.exe`, chạy thử, rồi đặt vào `dist\` |
| `bash construire_mac.sh` | Ứng dụng Mac và tệp `.dmg`, trên máy Mac |
| `.venv\Scripts\python outils\creer_factures_exemple.py` | Tạo hóa đơn giả để thử |

### Kiểm thử

`lancer_tests.bat` chạy hơn 700 bài kiểm tra: đọc hóa đơn, bảo hành, mã hóa, sao lưu, tệp PDF, ngôn ngữ và giao diện. Chúng dùng thư mục tạm, nên dữ liệu của bạn không bị đụng đến.

Phiên bản Mac được dựng và kiểm thử trên máy Mac của GitHub, bởi `.github/workflows/mac.yml`.

### Cấu trúc dự án

```
main.py                    điểm bắt đầu
construire.py              dựng .exe
construire_mac.sh          dựng ứng dụng Mac
inventaire/                cơ sở dữ liệu, quy tắc, bảo mật, sao lưu
inventaire/factures/       đọc và kiểm tra hóa đơn
inventaire/langues/        bản dịch
inventaire/ia/             AI trên máy, tùy chọn
inventaire/ui/             giao diện
inventaire/simulateurs/    dịch vụ và hóa đơn giả cho kiểm tra
ressources/                biểu tượng, phông chữ, hình ảnh, dữ liệu nhận dạng chữ
tests/                     kiểm tra tự động
```

Mã và chú thích bằng tiếng Pháp. Vài phần, như theo dõi bưu kiện, không còn hiện trong ứng dụng.

### Thêm một ngôn ngữ

1. Sao chép `inventaire/langues/es.py` và dịch các dòng chữ.
2. Thêm ngôn ngữ vào `LANGUES`, `_WINDOWS` và `_embarquer` trong `inventaire/langues/__init__.py`.
3. Chạy `python -m pytest tests/test_langues.py`: nó chỉ ra những dòng còn thiếu.

## Báo sự cố

Mở một [báo cáo](https://github.com/TGGSIO/PurchaseKeeper/issues) và ghi rõ:

- phiên bản PurchaseKeeper và phiên bản Windows hoặc macOS;
- bạn đã làm gì, và điều gì đã xảy ra.

Đừng bao giờ đăng hóa đơn thật, mật khẩu hoặc khóa khôi phục của bạn.

Chúng tôi cũng hoan nghênh việc sửa bản dịch: chưa có người bản ngữ nào rà soát.

## Ủng hộ dự án

PurchaseKeeper miễn phí, dù bạn có ủng hộ hay không. Nếu ứng dụng hữu ích với bạn, bạn có thể ủng hộ việc phát triển:

- [GitHub Sponsors](https://github.com/sponsors/TGGSIO): cần tài khoản GitHub
- [Ko-fi](https://ko-fi.com/tggsio): không cần tài khoản

## Ghi công

| Dự án | Vai trò | Giấy phép |
|---|---|---|
| [Qt for Python](https://www.qt.io/qt-for-python) | Cửa sổ | LGPL |
| [PyMuPDF](https://github.com/pymupdf/PyMuPDF) | Đọc tệp PDF | AGPL |
| [Tesseract](https://github.com/tesseract-ocr/tesseract), [tesserocr](https://github.com/sirfz/tesserocr) | Nhận dạng chữ | Apache 2.0, MIT |
| [cryptography](https://cryptography.io) | Mã hóa | Apache 2.0, BSD |
| [openpyxl](https://openpyxl.readthedocs.io) | Tệp Excel | MIT |
| [Inter](https://rsms.me/inter/) | Phông chữ | OFL |

## Giấy phép và thông tin pháp lý

Mã được phát hành theo [giấy phép MIT](../LICENSE). Ứng dụng tải về còn chứa PyMuPDF theo AGPL: nếu bạn phân phối ứng dụng, hoặc bản đã sửa, bạn cũng phải cung cấp toàn bộ mã nguồn.

Ngày bảo hành chỉ để nhắc nhở, không phải tư vấn pháp lý. PurchaseKeeper không liên kết với các cửa hàng và thương hiệu nêu ở đây. Các lần mua và hóa đơn trong hình là ví dụ hư cấu.
