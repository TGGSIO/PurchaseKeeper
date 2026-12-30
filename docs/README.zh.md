<p align="center"><img src="logo.png" width="120" alt=""></p>

<h1 align="center">PurchaseKeeper</h1>

<p align="center">拖入一张发票，应用就会记下这次购买、价格和保修。<br>适用于 Windows 和 Mac 的免费应用。没有广告，无需账号。</p>

<p align="center">
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="images/zh/button-windows.svg" height="46" alt="下载 Windows 版"></a>
  &nbsp;
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="images/zh/button-mac.svg" height="46" alt="下载 Mac 版"></a>
</p>

<p align="center"><a href="https://github.com/TGGSIO/PurchaseKeeper/releases/tag/v3.6.0-rust-beta">Windows 的 Rust 版（beta）</a></p>

<p align="center">
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="https://img.shields.io/github/v/release/TGGSIO/PurchaseKeeper?color=0071e3&amp;style=flat-square&amp;labelColor=3a3a3c&amp;label=version" alt="版本"></a>
  <a href="../LICENSE"><img src="https://img.shields.io/badge/_-MIT-0071e3?color=0071e3&amp;style=flat-square&amp;labelColor=3a3a3c&amp;label=license" alt="许可证 MIT"></a>
</p>

<p align="center"><a href="../README.md">English</a> · <a href="README.fr.md">Français</a> · <a href="README.es.md">Español</a> · <a href="README.de.md">Deutsch</a> · <a href="README.it.md">Italiano</a> · <a href="README.pt.md">Português</a> · <a href="README.nl.md">Nederlands</a> · <a href="README.pl.md">Polski</a> · <a href="README.tr.md">Türkçe</a> · <a href="README.ru.md">Русский</a> · <a href="README.uk.md">Українська</a> · <a href="README.ar.md">العربية</a>‎ · <a href="README.fa.md">فارسی</a>‎ · <a href="README.ur.md">اردو</a>‎ · <a href="README.hi.md">हिन्दी</a> · <a href="README.bn.md">বাংলা</a> · <a href="README.ta.md">தமிழ்</a> · <b>简体中文</b> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.vi.md">Tiếng Việt</a> · <a href="README.th.md">ไทย</a> · <a href="README.id.md">Bahasa Indonesia</a> · <a href="README.tl.md">Filipino</a> · <a href="README.sw.md">Kiswahili</a></p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/zh/demo-sombre.webp">
    <img src="images/zh/demo.webp" width="820" alt="把发票拖到窗口：自动生成购买记录，带有价格和保修">
  </picture>
</p>

## 目录

- [概览](#概览)
- [功能](#功能)
- [安装](#安装)
- [使用指南](#使用指南)
- [设置](#设置)
- [格式](#格式)
- [故障排除](#故障排除)
- [隐私与安全](#隐私与安全)
- [常见问题](#常见问题)
- [开发者信息](#开发者信息)
- [报告问题](#报告问题)
- [支持本项目](#支持本项目)
- [致谢](#致谢)
- [许可证和法律声明](#许可证和法律声明)

## 概览

PurchaseKeeper 记录你买的东西：物品、发票、照片、保修和价格。把发票拖到窗口，应用读取后生成购买记录。一切都在一个窗口里完成，不需要安装其他东西。

- **自动**：从发票中读取商店、日期、商品、价格和订单号，并精确核对到分。
- **谨慎**：只要有一处对不上，就什么都不保存。应用会告诉你需要核对什么。
- **私密**：一切都留在你的电脑上，并用你的密码加密。
- **免费开放**：没有广告，无需账号，没有付费版。全部代码都在这里。
- **25 种语言**：从中文、英语到阿拉伯语、印地语、西班牙语和日语。完整列表在本页顶部。

### 3.6 版新功能

- 应用提供 **25 种语言**。
- 使用阿拉伯语、波斯语和乌尔都语时，整个窗口从右向左阅读。
- PDF 文件中的标题和金额更加醒目。

每个版本的更新内容见[发布页面](https://github.com/TGGSIO/PurchaseKeeper/releases/latest)。

## 功能

| 发票 | |
|---|---|
| 文件 | PDF、JPG 和 PNG，包括照片和截图（文字识别无需联网） |
| 多件商品 | 每件商品一条购买记录，运费和折扣会分摊 |
| 多张发票 | 一个文件里有多张发票时会自动拆分 |
| 核对 | 总额、日期、重复项。可疑的数值用橙色框标出 |
| 电商平台订单 | 没有正式发票时，可以使用 AliExpress 订单截图 |

| 购买与保修 | |
|---|---|
| 购买记录 | 搜索、筛选、列表或卡片、照片、序列号 |
| 保修列表 | 每件物品的到期日，即将到期的显示在首页 |
| 提醒 | 保修到期前发出通知，即使应用已关闭 |
| 维修 | 每次故障一份档案，带有历史记录和文件 |
| 故障档案 | 给商店的消息、照片和发票合成一个 PDF |
| 保险档案 | 一个 PDF 包含你的物品、价格、照片、序列号和发票原件。可设密码 |
| 支出 | 按月份和类别查看，与上一年比较，可导出为 CSV 或 Excel |

| 应用 | |
|---|---|
| 安全 | 密码、加密、恢复密钥 |
| 备份 | 每次启动时自动备份，每周备份到另一块硬盘，或完整备份成一个文件 |
| 外观 | 浅色、深色或跟随电脑 |
| 语言 | 25 种，随时可以更换 |
| 更新 | 应用启动时会告知 |

## 安装

| 电脑 | 文件 | 系统要求 |
|---|---|---|
| Windows | `PurchaseKeeper.exe` | Windows 10 或 11（64 位） |
| Apple 芯片的 Mac（M1 或更新） | `PurchaseKeeper_v3.6.0_Mac_Apple.dmg` | macOS 15 或更新版本 |
| Intel 处理器的 Mac | `PurchaseKeeper_v3.6.0_Mac_Intel.dmg` | macOS 15 或更新版本 |

所有文件都在[发布页面](https://github.com/TGGSIO/PurchaseKeeper/releases/latest)。

### Windows

1. 下载文件，放到你喜欢的文件夹，然后打开。无需安装。
2. 选择一个密码，然后写下恢复密钥。

> **出现“Windows 已保护你的电脑”？** 这很正常：应用没有签名，因为证书每年都要花钱。点击“更多信息”，再点击“仍要运行”。

### Mac

1. 查看你的 Mac 型号：苹果菜单，“关于本机”。
2. 下载对应的文件并打开。
3. 把 PurchaseKeeper 拖到“应用程序”，然后从那里打开。
4. 第一次打开时 macOS 会阻止，因为应用没有 Apple 签名。打开“系统设置”，“隐私与安全性”，向下滚动，点击“仍要打开”。
5. 选择一个密码，然后写下恢复密钥。

> **请保管好恢复密钥。** 没有密码也没有这个密钥，谁也打不开你的数据，应用的作者也不行。

应用以电脑的语言启动。要更换语言，点击左下角的两个字母，然后选择你的语言。

### 检查下载的文件

每个文件的 SHA-256 指纹都在它的发布页面上。要与你的文件比较：

```powershell
Get-FileHash .\PurchaseKeeper.exe
```

```bash
shasum -a 256 PurchaseKeeper_v3.6.0_Mac_Apple.dmg
```

### 更新

应用每次启动时都会查找新版本。点击 **稍后** 后，一周内不再提示该版本。在 Windows 上点击 **安装**：应用会关闭、更新并重新打开。在 Mac 上会打开下载页面：把新应用拖到“应用程序”。你的数据不会改变。

3.1 及更早版本，以及最初的 3.2.0，没有这个功能：请自己用新文件替换一次。

### 卸载

- **Windows**：删除 `PurchaseKeeper.exe`。
- **Mac**：把 PurchaseKeeper 从“应用程序”拖到废纸篓。

你的数据留在电脑上：要清除数据，请删除[存储位置](#存储位置)中列出的文件夹。

## 使用指南

### 添加发票

1. 把一个或多个文件拖到窗口，或粘贴（Ctrl+V，Mac 上为 Cmd+V），或点击 **添加发票**。
2. **全部一致**：生成购买记录。你可以打开、更正或撤销它。
3. **有问题**：发票进入 **待核对**，它的页面会在文件旁边显示需要核对的栏目。

<p align="center"><img src="images/zh/verification.webp" width="760" alt="一张可疑的发票：错误的总额用橙色框标出，更正后保存"></p>

### 查找购买记录

**购买记录** 显示全部内容。可按名称、商店或序列号搜索，按类别、商店或年份筛选，并选择列表或卡片。点击一条购买记录即可打开：详情、保修和备注、照片和发票。

<p align="center"><img src="images/zh/recherche.webp" width="760" alt="搜索购买记录，然后切换到卡片"></p>

### 跟踪保修和维修

**保修列表** 显示每件物品还能保修多久：从收货日算起，新品 2 年，二手 1 年，商店给得更多则更长。如果有东西坏了，在 **维修** 中建立档案。

在 **设置** 中，**到期前提醒我** 会在到期前 1 周、1 个月或 3 个月，在你登录电脑时显示通知，即使应用已关闭。选择期限之前它是关闭的。

<p align="center"><img src="images/zh/garanties.webp" width="760" alt="按到期日排列的保修，然后是维修"></p>

### 出现故障时

1. 打开购买记录，点击 **出现故障时**。
2. 写下出了什么问题。给商店的消息已经准备好，包含日期和编号。
3. 点击 **复制信息**，或点击 **创建 PDF 档案…**，把消息、照片和发票合成一个 PDF。

<p align="center"><img src="images/zh/panne.webp" width="760" alt="写下问题，然后为商店生成 PDF"></p>

### 准备保险档案

在 **购买记录** 中点击 **保险档案**。一个 PDF 汇集你拥有的一切，包含价格、照片、序列号和发票原件。点击 **选择** 可以只选部分物品，例如失窃之后。应用还会显示缺少什么，你也可以加上密码。

请在家以外的地方也保存一份。

<p align="center"><img src="images/zh/assurance.webp" width="760" alt="生成保险档案，然后 PDF 打开"></p>

### 查看支出

**支出** 显示每个月和每个类别。**导出** 生成 CSV 或 Excel 文件。

<p align="center"><img src="images/zh/depenses.webp" width="760" alt="按月份和类别显示支出，然后是导出菜单"></p>

### 备份

在 **设置** 中，**复制到另一块磁盘** 会在应用打开且硬盘已连接时，每周在你选择的文件夹中做一次完整备份，保留最近 8 份。**完整备份** 生成一个包含全部内容的文件。**恢复备份** 用来恢复：需要备份时使用的密码，或该备份的恢复密钥。

在 Windows 上做的备份可以在 Mac 上恢复，反过来也可以。

### 本地 AI（可选）

电脑上有 [Ollama](https://ollama.com) 时，应用还可以建议物品的品牌、型号和类别。安装后运行 `ollama pull gemma3:4b`。在你确认之前，建议会标记为“估计”。没有 Ollama，其他功能照常使用。

### 快捷键

| 操作 | 方法 |
|---|---|
| 添加发票 | 把文件拖到窗口，或按 Ctrl+V（Mac 上为 Cmd+V） |
| 在列表或菜单中移动 | 上下方向键 |
| 打开选中的购买记录，或确认 | Enter |
| 关闭面板或菜单 | Esc |
| 放大文件 | 按住 Ctrl（Mac 上为 Cmd）并滚动鼠标滚轮 |

## 设置

主题和语言按钮也在窗口左下角。你的购买记录不会被翻译。

<p align="center"><img src="images/zh/reglages.webp" width="760" alt="左下角的主题按钮，然后是语言按钮"></p>

| 设置项 | 作用 | 初始值 |
|---|---|---|
| **主题** | 浅色、深色或跟随电脑 | 深色 |
| **语言** | 应用会以你选择的语言重新打开 | 电脑的语言 |
| **到期前提醒我** | 保修到期前 1 周、1 个月或 3 个月通知 | 从不 |
| **自动创建购买** | 关闭后，每张发票都由你自己核对 | 开 |
| **默认付款方式** | 发票没有写明付款方式时使用 | 无 |
| **发票上的“4 件装”** | 一条记录加数量，或每件物品一条记录 | 一张卡片并注明数量 |
| **自动锁定等待时间** | 你离开时再次要求输入密码 | 15 分钟 |
| **恢复密钥** | 生成新密钥。旧密钥随即失效 | |
| **数据文件夹** | 把数据移到另一个文件夹 | |
| **复制到另一块磁盘** | 每周一次完整备份 | 关 |
| **导入购买** | 从 CSV 文件添加购买记录 | |
| **每次打开时检查** | 查找应用的新版本 | 开 |

## 格式

| 发票 | 须知 |
|---|---|
| PDF | 最佳选择：直接读取文字 |
| JPG、PNG、扫描的 PDF | 通过文字识别读取。图片必须清晰、端正 |

| 应用生成的文件 | 格式 |
|---|---|
| 保险档案 | PDF，可设或不设密码 |
| 故障档案 | PDF |
| 支出 | CSV 或 Excel，可设或不设密码 |
| 完整备份 | ZIP，已加密 |

## 故障排除

| 问题 | 解决方法 |
|---|---|
| 发票读取有误 | 确认之前在它的页面上更正。商店提供的清晰 PDF 比照片效果好 |
| 应用提示发票已经导入 | 没有重复生成：这条购买记录已在应用中 |
| 我忘记了密码 | 在锁定界面使用恢复密钥 |
| 每周备份推迟了 | 连接你选择的硬盘，让应用打开一会儿 |
| Windows 上没有提醒 | 检查 PurchaseKeeper 是否在“设置”的“应用”“启动”中被允许 |
| Mac 上没有提醒 | 检查 PurchaseKeeper 是否在“系统设置”的“通用”“登录项”中被允许 |
| 应用找不到更新 | 检查网络连接，或查看[发布页面](https://github.com/TGGSIO/PurchaseKeeper/releases/latest) |

如果问题仍然存在，请[告诉我们](#报告问题)。

## 隐私与安全

PurchaseKeeper 不收集任何东西：没有账号，没有统计，没有广告。你的购买记录、发票和照片从不会发送到任何地方。它只联系以下服务：

| 服务 | 用途 | 时间 |
|---|---|---|
| GitHub | 查找更新。和任何网站一样，它会看到你的 IP 地址 | 每次打开应用时，可以关闭 |
| Ollama | 在你自己的电脑上建议品牌或类别 | 仅当你安装了它 |

- 数据库、发票、照片和备份都已加密（AES-256-GCM）。密钥由你的密码保护（Argon2id）。
- 密码不会写在任何地方。
- 如果打开提醒，保修到期日会以未加密的形式保存在 `config.json` 中，不含名称和价格：通知会在你输入密码之前显示。PurchaseKeeper 还会加入随电脑启动的程序。
- 错误日志只包含错误类型和它在程序中的位置，绝不包含你的数据。
- 任何拿到 PDF、CSV 和 Excel 文件的人都能阅读，除非你给它们设了密码。

加密没有经过独立专家审查。

### 存储位置

- **Windows**：`%LOCALAPPDATA%\PurchaseKeeper`。如果你用过 3.1 或更早的版本，数据仍在 `%LOCALAPPDATA%\InventaireDepenses`。
- **Mac**: `~/Library/Application Support/PurchaseKeeper`

你可以在 **设置** 中选择其他文件夹。

| 项目 | 内容 |
|---|---|
| `inventaire.db` | 购买、保修、支出 |
| `securite.json` | 用密码打开数据所需的内容。请勿删除 |
| `factures`, `photos`, `pieces` | 你的文件，已加密 |
| `sauvegardes` | 最近 14 次启动时的数据库 |

## 常见问题

<details>
<summary>真的免费吗？</summary>

是的。没有广告，也没有要购买的东西。

捐款完全自愿，不会解锁任何功能。

</details>

<details>
<summary>它能读取非法语的发票吗？</summary>

它是为以欧元计价的法国发票设计的。其他发票可能读取有误：确认之前请核对。

</details>

<details>
<summary>为什么杀毒软件或 Windows 会显示警告？</summary>

因为应用没有签名，而且目前下载的人还不多。你可以在这里阅读全部代码，自己构建应用，或把文件指纹与发布页面上的比较。

</details>

<details>
<summary>有 Android、iPhone 或 Linux 版本吗？</summary>

没有，只有 Windows 和 Mac 版。

</details>

<details>
<summary>可以在两台电脑上使用吗？</summary>

可以，但它们不共享数据。要转移全部内容，请在一台上做完整备份，然后在另一台上恢复。

</details>

<details>
<summary>以后可以更换语言吗？</summary>

可以。点击窗口左下角的两个字母。应用会以新语言重新打开。

</details>

## 开发者信息

应用用 Python 编写。窗口用 [Qt for Python](https://www.qt.io/qt-for-python) 制作。

```mermaid
flowchart LR
  I["发票<br>PDF, JPG, PNG"] --> L["读取文字"]
  L --> C["核对"]
  C -->|"全部一致"| A["购买与保修"]
  C -->|"有疑问"| V["待核对"]
  V -->|"已更正"| A
  A --> D["加密的数据库"]
```

### 从源代码运行

需要 Python 3.14，即构建应用所用的版本。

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

用示例数据试用：

```powershell
# Windows
$env:INVENTAIRE_DOSSIER = "$env:TEMP\inventaire_essai"
.venv\Scripts\python main.py --demo
```

```bash
# Mac
INVENTAIRE_DOSSIER=/tmp/inventaire_essai .venv/bin/python main.py --demo
```

### 构建应用

| 命令 | 结果 |
|---|---|
| `.venv\Scripts\python construire.py` | 运行测试，构建 `.exe`，试运行，然后放到 `dist\` |
| `bash construire_mac.sh` | Mac 应用及其 `.dmg` 文件，需在 Mac 上运行 |
| `.venv\Scripts\python outils\creer_factures_exemple.py` | 生成虚构的发票用于试用 |

### 测试

`lancer_tests.bat` 运行 700 多项测试：读取发票、保修、加密、备份、PDF 文件、语言和界面。测试使用临时文件夹，不会触及你的数据。

Mac 版由 `.github/workflows/mac.yml` 在 GitHub 的 Mac 上构建和测试。

### 项目结构

```
main.py                    入口文件
construire.py              构建 .exe
construire_mac.sh          构建 Mac 应用
inventaire/                数据库、规则、安全、备份
inventaire/factures/       读取和核对发票
inventaire/langues/        翻译
inventaire/ia/             可选的本地 AI
inventaire/ui/             界面
inventaire/simulateurs/    测试用的模拟服务和发票
ressources/                图标、字体、图片、文字识别数据
tests/                     自动测试
```

代码和注释为法语。有些部分，例如包裹跟踪，已不再显示在应用中。

### 添加语言

1. 复制 `inventaire/langues/es.py` 并翻译其中的文字。
2. 在 `inventaire/langues/__init__.py` 中把该语言加入 `LANGUES`、`_WINDOWS` 和 `_embarquer`。
3. 运行 `python -m pytest tests/test_langues.py`：它会指出缺少的文字。

## 报告问题

提交一个 [issue](https://github.com/TGGSIO/PurchaseKeeper/issues)，并说明：

- PurchaseKeeper 的版本，以及 Windows 或 macOS 的版本；
- 你做了什么，发生了什么。

切勿发布真实的发票、你的密码或恢复密钥。

也欢迎修正翻译：这些翻译还没有经过母语者校对。

## 支持本项目

无论你是否捐款，PurchaseKeeper 都是免费的。如果它对你有用，你可以支持它的开发：

- [GitHub Sponsors](https://github.com/sponsors/TGGSIO)：需要 GitHub 账户
- [Ko-fi](https://ko-fi.com/tggsio)：无需账户

## 致谢

| 项目 | 作用 | 许可证 |
|---|---|---|
| [Qt for Python](https://www.qt.io/qt-for-python) | 窗口 | LGPL |
| [PyMuPDF](https://github.com/pymupdf/PyMuPDF) | 读取 PDF 文件 | AGPL |
| [Tesseract](https://github.com/tesseract-ocr/tesseract), [tesserocr](https://github.com/sirfz/tesserocr) | 文字识别 | Apache 2.0, MIT |
| [cryptography](https://cryptography.io) | 加密 | Apache 2.0, BSD |
| [openpyxl](https://openpyxl.readthedocs.io) | Excel 文件 | MIT |
| [Inter](https://rsms.me/inter/) | 字体 | OFL |

## 许可证和法律声明

代码以 [MIT 许可证](../LICENSE)发布。可下载的应用还包含采用 AGPL 的 PyMuPDF：如果你分发该应用或其修改版，也必须提供完整的源代码。

保修日期仅供提醒，不是法律建议。PurchaseKeeper 与此处提到的商店和品牌没有关系。图片中的购买记录和发票都是虚构的示例。
