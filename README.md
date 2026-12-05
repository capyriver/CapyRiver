<p align="center">
  <img src="assets/capyriver-readme-banner.svg" width="100%" alt="CapyRiver.ai: Official CapyRiver.ai app downloads." />
</p>

<h1 align="center">CapyRiver.ai</h1>

<p align="center"><strong>Official CapyRiver.ai app downloads.</strong><br />Windows and Android releases · versioned files · SHA-256</p>

<p align="center"><a href="https://github.com/capyriver/CapyRiver-Downloads/releases"><img src="assets/icons/capy-box.svg" width="30" height="30" alt="" align="absmiddle" /> Releases</a> &nbsp;·&nbsp; <a href="https://capyriver.pages.dev/"><img src="assets/icons/capy-globe.svg" width="30" height="30" alt="" align="absmiddle" /> Website</a> &nbsp;·&nbsp; <a href="https://github.com/capyriver"><img src="assets/icons/capy-heart.svg" width="30" height="30" alt="" align="absmiddle" /> CapyRiver</a></p>

<p align="center"><img src="assets/icons/capy-globe.svg" width="30" height="30" alt="" align="absmiddle" /> <a href="#en"><b>English</b></a> &nbsp;·&nbsp; <a href="#zh"><b>简体中文</b></a> &nbsp;·&nbsp; <a href="#ru"><b>Русский</b></a> &nbsp;·&nbsp; <a href="#kk"><b>Қазақша</b></a></p>

---

<a id="en"></a>

## <img src="assets/icons/capy-box.svg" width="34" height="34" alt="" align="absmiddle" /> English

### <img src="assets/guide/capy-rocket.svg" width="28" height="28" alt="" align="absmiddle" /> Get the right file for your device

**What it does:** This repo distributes ready-to-run packages, not source code. Windows and Android have separate release versions; don't use the release number alone to pick a file.

**Quick start:** For Windows x64, download `CapyRiver.ai.exe` and the checksum text from v1.0.6 Assets. For Android 7.0+ ARM64, get the APK and its checksum from v1.0.4 Assets. This APK is debug-signed for manual installation, not distributed through Google Play.

**Try it:** Before opening the file, check SHA-256 against the matching release text. On Windows: `Get-FileHash .\CapyRiver.ai.exe -Algorithm SHA256`. If the values differ, do not run it; download again from the same release.

**Good to know:** The first Android model download needs internet and space for about 1.22 GiB of weights. After setup, ordinary chat can work offline. If setup stalls, check connection and free space. There is no iOS package listed.

Official release files for CapyRiver.ai. For Windows, you can get `CapyRiver.ai.exe` from [v1.0.6](https://github.com/capyriver/CapyRiver-Downloads/releases/tag/v1.0.6). For Android ARM64, the APK is in [v1.0.4](https://github.com/capyriver/CapyRiver-Downloads/releases/tag/v1.0.4). Both releases include SHA-256 checksum files. This is the download repository, not the application source. It also hosts the separate [Soup DevOps benchmark write-up](devops-inference-2xt4/README.md).

---

<a id="zh"></a>

## <img src="assets/icons/capy-box.svg" width="34" height="34" alt="" align="absmiddle" /> 简体中文

### <img src="assets/guide/capy-rocket.svg" width="28" height="28" alt="" align="absmiddle" /> 选择与你设备匹配的文件

**用途:** 这里发布可安装文件，不提供源代码。Windows 和 Android 的发布版本分开，别只按版本号选文件。

**快速开始:** Windows x64 在 v1.0.6 的 Assets 下载 `CapyRiver.ai.exe` 和校验文件。Android 7.0+ ARM64 在 v1.0.4 下载 APK 和对应校验文件。此 APK 使用调试证书签名，供手动安装，不是 Google Play 版本。

**试试看:** 打开前对照同一发布页的 SHA-256。Windows 可运行 `Get-FileHash .\CapyRiver.ai.exe -Algorithm SHA256`。校验不一致时不要运行，应从同一发布页重新下载。

**注意事项:** Android 首次下载模型需联网，并为约 1.22 GiB 的权重预留空间。设置完成后，普通聊天可离线使用。安装停滞时检查网络和可用空间。当前未列出 iOS 包。

这里提供 CapyRiver.ai 的官方发行文件。Windows 版 `CapyRiver.ai.exe` 见 [v1.0.6](https://github.com/capyriver/CapyRiver-Downloads/releases/tag/v1.0.6)，Android ARM64 的 APK 见 [v1.0.4](https://github.com/capyriver/CapyRiver-Downloads/releases/tag/v1.0.4)。两个版本均附有 SHA-256 校验文件。这里是下载仓库，不是应用的源码仓库。另附 [Soup DevOps 基准测试说明](devops-inference-2xt4/README.md)。

---

<a id="ru"></a>

## <img src="assets/icons/capy-box.svg" width="34" height="34" alt="" align="absmiddle" /> Русский

### <img src="assets/guide/capy-rocket.svg" width="28" height="28" alt="" align="absmiddle" /> Какой файл скачать

**Что это:** Здесь готовые сборки, не исходники. Версии для Windows и Android выходят отдельно, поэтому смотри на платформу, а не только на номер.

**Быстрый старт:** На Windows x64 скачай `CapyRiver.ai.exe` и файл с контрольной суммой из Assets релиза v1.0.6. На Android 7.0+ ARM64 скачай APK и его контрольную сумму из v1.0.4. APK подписан отладочным ключом для ручной установки, а не для Google Play.

**На практике:** Перед запуском сверь SHA-256 с файлом из того же релиза. В PowerShell: `Get-FileHash .\CapyRiver.ai.exe -Algorithm SHA256`. Если значения расходятся, не запускай файл и скачай его заново.

**Что важно:** На Android для первой загрузки модели нужны интернет и примерно 1,22 ГиБ под веса. Затем обычный чат работает офлайн. Если загрузка встала, проверь соединение и свободное место. Сборка для iOS не указана.

Официальные файлы релизов CapyRiver.ai. Для Windows скачай `CapyRiver.ai.exe` из [v1.0.6](https://github.com/capyriver/CapyRiver-Downloads/releases/tag/v1.0.6), для Android ARM64 скачай APK из [v1.0.4](https://github.com/capyriver/CapyRiver-Downloads/releases/tag/v1.0.4). В обоих релизах есть файлы контрольных сумм SHA-256. Это репозиторий загрузок, а не исходников приложения. Здесь также лежит отдельный [отчёт о бенчмарке Soup DevOps](devops-inference-2xt4/README.md).

---

<a id="kk"></a>

## <img src="assets/icons/capy-box.svg" width="34" height="34" alt="" align="absmiddle" /> Қазақша

### <img src="assets/guide/capy-rocket.svg" width="28" height="28" alt="" align="absmiddle" /> Құрылғыға сай файлды таңдау

**Не істейді:** Мұнда бастапқы код емес, дайын жинақтар жарияланады. Windows пен Android нұсқалары бөлек шығады, сондықтан нөмірмен қатар платформаны да тексеріңіз.

**Жылдам бастау:** Windows x64 үшін v1.0.6 нұсқасының Assets бөлімінен `CapyRiver.ai.exe` мен бақылау сомасын жүктеңіз. Android 7.0+ ARM64 үшін v1.0.4 нұсқасынан APK мен оның сомасын алыңыз. APK жөндеу кілтімен қол қойылған, қолмен орнатылады және Google Play нұсқасы емес.

**Мысал:** Файлды ашпас бұрын SHA-256 мәнін сол шығарылымдағы сомамен салыстырыңыз. Windows пәрмені: `Get-FileHash .\CapyRiver.ai.exe -Algorithm SHA256`. Мәндер сәйкес келмесе, файлды іске қоспай, қайта жүктеңіз.

**Ескеріңіз:** Android-та модельді алғаш жүктеуге интернет және салмақтарға шамамен 1,22 ГиБ орын қажет. Содан кейін кәдімгі чат офлайн жұмыс істейді. Жүктеу тоқтап қалса, байланыс пен бос орынды тексеріңіз. iOS жинағы тізімде жоқ.

Мұнда CapyRiver.ai қолданбасының ресми шығарылымдары бар. Windows үшін `CapyRiver.ai.exe` файлын [v1.0.6](https://github.com/capyriver/CapyRiver-Downloads/releases/tag/v1.0.6) нұсқасынан, Android ARM64 үшін APK файлын [v1.0.4](https://github.com/capyriver/CapyRiver-Downloads/releases/tag/v1.0.4) нұсқасынан жүктеуге болады. Екі шығарылымда да SHA-256 бақылау сомалары берілген. Бұл бастапқы код емес, жүктеу репозиторийі. Мұнда бөлек [Soup DevOps сынағының есебі](devops-inference-2xt4/README.md) де бар.

