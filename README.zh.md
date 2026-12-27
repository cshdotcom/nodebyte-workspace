<h2>NodeByte</h2>

<p>NodeByte 是 <a href="https://docs.nodebyte.cn/"><strong>AI 的家</strong></a>：一个可扩展、易于使用的自托管平台，支持完全离线运行。通过 Ollama 连接本地模型，使用兼容 OpenAI 的 API 连接本地和云端模型，或通过 <a href="https://docs.nodebyte.cn/features/open-terminal/agents">Agent Client Protocol (ACP)</a> 添加智能体。</p>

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

[![NodeByte 演示](https://cdn.nodebyte.cn/nodebyte-workspace-demo.gif)](https://docs.nodebyte.cn/)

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

### 安装

#### Python

需要 Python 3.12。

```bash
pip install nodebyte-workspace
nodebyte-workspace serve
```

然后打开 [http://localhost:8080](http://localhost:8080)。

#### Docker

```bash
docker run -d -p 3000:8080 --add-host=host.docker.internal:host-gateway -v nodebyte-workspace:/app/backend/data --name nodebyte-workspace --restart always ghcr.io/cshdotcom/nodebyte-workspace:main
```

然后打开 [http://localhost:3000](http://localhost:3000)。

| 镜像标签  | 内容                                           |
| --------- | ---------------------------------------------- |
| `:main`   | 包含本地 AI 依赖的标准镜像                     |
| `:slim`   | 轻量镜像，通过外部服务处理嵌入、文档提取和语音 |
| `:cuda`   | 支持 CUDA 加速的 NodeByte                    |
| `:ollama` | 内置 Ollama 的 NodeByte                      |
| `:dev`    | 最新开发版本                                   |

根据需要，在 `docker run` 的镜像名称前添加以下选项：

| 选项                                                 | 用途                                                                        |
| ---------------------------------------------------- | --------------------------------------------------------------------------- |
| `-e OLLAMA_BASE_URL=http://your-ollama-server:11434` | 连接另一台服务器上的 Ollama                                                 |
| `-e OPENAI_API_KEY=your_secret_key`                  | 设置 OpenAI API 密钥                                                        |
| `-e HF_HUB_OFFLINE=1`                                | 禁用 Hugging Face 模型下载，以便离线使用                                    |
| `--gpus all`                                         | 为 `:cuda` 或 `:ollama` 启用 Nvidia GPU 访问；需要 Nvidia Container Toolkit |

安装步骤和配置选项请参阅 [Docker 安装指南](https://docs.nodebyte.cn/getting-started/quick-start/)。

#### 桌面应用

[下载原生桌面应用](https://github.com/cshdotcom/desktop)，支持 macOS、Windows 和 Linux。

[阅读文档 →](https://docs.nodebyte.cn/getting-started/)

### 生态系统

- [Open Terminal](https://github.com/cshdotcom/open-terminal) / [Terminals (Enterprise)](https://github.com/cshdotcom/terminals): 为 NodeByte 提供执行能力，使其成为完整的智能体运行框架，并通过企业级编排为每位用户管理独立工作空间。
- [Knowledge Base Sync (oikb)](https://github.com/cshdotcom/oikb): 通过增量同步，将文件夹、代码仓库、存储桶和 Wiki 镜像到 NodeByte 知识库。
- [NodeByte Computer](https://github.com/cshdotcom/computer): 在任意浏览器中使用你的电脑：文件、编辑器、终端、Git 和可选的 AI 智能体，均在你的真实机器上运行。

详情请参阅[生态系统文档](https://docs.nodebyte.cn/ecosystem/)。

### 故障排查与更新

连接问题请参阅[故障排查指南](https://docs.nodebyte.cn/troubleshooting/)，更新安装请参阅[更新指南](https://docs.nodebyte.cn/getting-started/updating)。

### 文档

配置和使用方法请参阅[文档](https://docs.nodebyte.cn/)，计划中的工作请参阅[路线图](https://docs.nodebyte.cn/roadmap/)。

Docker Compose、Kubernetes 及其他部署方式请参阅[安装文档](https://docs.nodebyte.cn/getting-started/)。

### 支持

[提交 Issue](https://github.com/cshdotcom/nodebyte-workspace/issues) 或[发起讨论](https://github.com/cshdotcom/nodebyte-workspace/discussions)。

也可以在 [Reddit](https://www.reddit.com/r/NodeByte/)、[X](https://x.com/NodeByte) 和 [Discord](https://discord.gg/5rJgQTnV4s) 找到我们。

### 安全

请通过 [GitHub 安全公告](https://github.com/cshdotcom/nodebyte-workspace/security)私下报告漏洞。安全报告仅通过 GitHub 接收。

### Star 历史

<a href="https://star-history.com/#nodebyte-workspace/nodebyte-workspace&Date">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date&theme=dark" />
    <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date" />
    <img alt="Star 历史图表" src="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date" />
  </picture>
</a>

#### 许可证

包含采用 NodeByte License 的代码，该许可证要求保留 NodeByte 品牌标识；此前的贡献仍适用各自的原始许可证。条款和历史请参阅 [LICENSE](./LICENSE) 和 [LICENSE_HISTORY](./LICENSE_HISTORY)。

[企业版](https://docs.nodebyte.cn/enterprise) · [招聘](https://careers.nodebyte.cn/) · [赞助](https://github.com/sponsors/nodebyte-workspace)

由 [Timothy Jaeryang Baek](https://github.com/tjbck) 创建。
