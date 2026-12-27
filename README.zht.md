<h2>NodeByte</h2>

<p>NodeByte 是 <a href="https://docs.nodebyte.cn/"><strong>AI 的家</strong></a>：一個可擴充、易於使用的自架平台，支援完全離線執行。透過 Ollama 連接本機模型，使用相容於 OpenAI 的 API 連接本機和雲端模型，或透過 <a href="https://docs.nodebyte.cn/features/open-terminal/agents">Agent Client Protocol (ACP)</a> 新增代理。</p>

[English](README.md) |
[简体中文](README.zh.md) |
[繁體中文](README.zht.md) |
[한국어](README.ko.md) |
[Deutsch](README.de.md) |
[Español](README.es.md) |
[Français](README.fr.md) |
[Italiano](README.it.md) |
[Dansk](README.da.md) |
[日本語](README.ja.md) |
[Polski](README.pl.md) |
[Русский](README.ru.md) |
[Bosanski](README.bs.md) |
[العربية](README.ar.md) |
[Norsk](README.no.md) |
[Português (Brasil)](README.br.md) |
[ไทย](README.th.md) |
[Türkçe](README.tr.md) |
[Українська](README.uk.md) |
[বাংলা](README.bn.md) |
[Ελληνικά](README.gr.md) |
[Tiếng Việt](README.vi.md)

[![NodeByte 示範](https://cdn.nodebyte.cn/nodebyte-workspace-demo.gif)](https://docs.nodebyte.cn/)

![GitHub stars](https://img.shields.io/github/stars/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub forks](https://img.shields.io/github/forks/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub watchers](https://img.shields.io/github/watchers/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub repo size](https://img.shields.io/github/repo-size/nodebyte-workspace/nodebyte-workspace)
![GitHub language count](https://img.shields.io/github/languages/count/nodebyte-workspace/nodebyte-workspace)
![GitHub top language](https://img.shields.io/github/languages/top/nodebyte-workspace/nodebyte-workspace)
![GitHub last commit](https://img.shields.io/github/last-commit/nodebyte-workspace/nodebyte-workspace?color=red)
[![Discord](https://img.shields.io/badge/Discord-Open_WebUI-blue?logo=discord&logoColor=white)](https://discord.gg/5rJgQTnV4s)
[![](https://img.shields.io/static/v1?label=Sponsor&message=Support&logo=GitHub&color=%23fe8e86)](https://github.com/sponsors/nodebyte-workspace)

[探索 NodeByte →](https://docs.nodebyte.cn/)

### 安裝

#### Python

需要 Python 3.12。

```bash
pip install nodebyte-workspace
nodebyte-workspace serve
```

接著開啟 [http://localhost:8080](http://localhost:8080)。

#### Docker

```bash
docker run -d -p 3000:8080 --add-host=host.docker.internal:host-gateway -v nodebyte-workspace:/app/backend/data --name nodebyte-workspace --restart always ghcr.io/cshdotcom/nodebyte-workspace:main
```

接著開啟 [http://localhost:3000](http://localhost:3000)。

| 映像標籤  | 內容                                           |
| --------- | ---------------------------------------------- |
| `:main`   | 包含本機 AI 相依套件的標準映像                 |
| `:slim`   | 輕量映像，透過外部服務處理嵌入、文件擷取與語音 |
| `:cuda`   | 支援 CUDA 加速的 NodeByte                    |
| `:ollama` | 內建 Ollama 的 NodeByte                      |
| `:dev`    | 最新開發版本                                   |

視需要在 `docker run` 的映像名稱前加入以下選項：

| 選項                                                 | 用途                                                                        |
| ---------------------------------------------------- | --------------------------------------------------------------------------- |
| `-e OLLAMA_BASE_URL=http://your-ollama-server:11434` | 連接另一台伺服器上的 Ollama                                                 |
| `-e OPENAI_API_KEY=your_secret_key`                  | 設定 OpenAI API 金鑰                                                        |
| `-e HF_HUB_OFFLINE=1`                                | 停用 Hugging Face 模型下載，以便離線使用                                    |
| `--gpus all`                                         | 為 `:cuda` 或 `:ollama` 啟用 Nvidia GPU 存取；需要 Nvidia Container Toolkit |

安裝步驟與設定選項請參閱 [Docker 安裝指南](https://docs.nodebyte.cn/getting-started/quick-start/)。

#### 桌面應用程式

[下載原生桌面應用程式](https://github.com/cshdotcom/desktop)，支援 macOS、Windows 和 Linux。

[閱讀文件 →](https://docs.nodebyte.cn/getting-started/)

### 生態系統

- [Open Terminal](https://github.com/cshdotcom/open-terminal) / [Terminals (Enterprise)](https://github.com/cshdotcom/terminals): 為 NodeByte 提供執行能力，使其成為完整的代理執行框架，並透過企業級協調管理每位使用者的獨立工作區。
- [Knowledge Base Sync (oikb)](https://github.com/cshdotcom/oikb): 透過增量同步，將資料夾、程式碼儲存庫、儲存桶和 Wiki 鏡像同步至 NodeByte 知識庫。
- [NodeByte Computer](https://github.com/cshdotcom/computer): 在任何瀏覽器中使用你的電腦：檔案、編輯器、終端機、Git 與選用的 AI 代理，皆在你的實際機器上執行。

詳情請參閱[生態系統文件](https://docs.nodebyte.cn/ecosystem/)。

### 疑難排解與更新

連線問題請參閱[疑難排解指南](https://docs.nodebyte.cn/troubleshooting/)，更新安裝請參閱[更新指南](https://docs.nodebyte.cn/getting-started/updating)。

### 文件

設定與使用方式請參閱[文件](https://docs.nodebyte.cn/)，規劃中的工作請參閱[路線圖](https://docs.nodebyte.cn/roadmap/)。

Docker Compose、Kubernetes 與其他部署方式請參閱[安裝文件](https://docs.nodebyte.cn/getting-started/)。

### 支援

[提交 Issue](https://github.com/cshdotcom/nodebyte-workspace/issues) 或[發起討論](https://github.com/cshdotcom/nodebyte-workspace/discussions)。

也可以在 [Reddit](https://www.reddit.com/r/NodeByte/)、[X](https://x.com/NodeByte) 和 [Discord](https://discord.gg/5rJgQTnV4s) 找到我們。

### 安全性

請透過 [GitHub 安全公告](https://github.com/cshdotcom/nodebyte-workspace/security)私下通報漏洞。安全性通報僅透過 GitHub 接收。

### Star 歷史

<a href="https://star-history.com/#nodebyte-workspace/nodebyte-workspace&Date">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date&theme=dark" />
    <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date" />
    <img alt="Star 歷史圖表" src="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date" />
  </picture>
</a>

#### 授權

包含採用 NodeByte License 的程式碼，該授權要求保留 NodeByte 品牌標示；先前的貢獻仍適用各自的原始授權。條款與歷史請參閱 [LICENSE](./LICENSE) 和 [LICENSE_HISTORY](./LICENSE_HISTORY)。

[企業版](https://docs.nodebyte.cn/enterprise) · [徵才](https://careers.nodebyte.cn/) · [贊助](https://github.com/sponsors/nodebyte-workspace)

由 [Timothy Jaeryang Baek](https://github.com/tjbck) 建立。
