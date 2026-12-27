<h2>NodeByte</h2>

<p>NodeByte er <a href="https://docs.nodebyte.cn/"><strong>et hjem til AI</strong></a>: en udvidelig og brugervenlig platform, som du selv hoster, og som er bygget til at køre helt offline. Tilslut lokale modeller via Ollama, brug OpenAI-kompatible API’er til lokale modeller og cloudmodeller, eller tilføj agenter via <a href="https://docs.nodebyte.cn/features/open-terminal/agents">Agent Client Protocol (ACP)</a>.</p>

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

[![NodeByte-demonstration](https://cdn.nodebyte.cn/nodebyte-workspace-demo.gif)](https://docs.nodebyte.cn/)

![GitHub stars](https://img.shields.io/github/stars/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub forks](https://img.shields.io/github/forks/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub watchers](https://img.shields.io/github/watchers/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub repo size](https://img.shields.io/github/repo-size/nodebyte-workspace/nodebyte-workspace)
![GitHub language count](https://img.shields.io/github/languages/count/nodebyte-workspace/nodebyte-workspace)
![GitHub top language](https://img.shields.io/github/languages/top/nodebyte-workspace/nodebyte-workspace)
![GitHub last commit](https://img.shields.io/github/last-commit/nodebyte-workspace/nodebyte-workspace?color=red)
[![Discord](https://img.shields.io/badge/Discord-Open_WebUI-blue?logo=discord&logoColor=white)](https://discord.gg/5rJgQTnV4s)
[![](https://img.shields.io/static/v1?label=Sponsor&message=Support&logo=GitHub&color=%23fe8e86)](https://github.com/sponsors/nodebyte-workspace)

[Udforsk NodeByte →](https://docs.nodebyte.cn/)

### Installation

#### Python

Kræver Python 3.12.

```bash
pip install nodebyte-workspace
nodebyte-workspace serve
```

Åbn derefter [http://localhost:8080](http://localhost:8080).

#### Docker

```bash
docker run -d -p 3000:8080 --add-host=host.docker.internal:host-gateway -v nodebyte-workspace:/app/backend/data --name nodebyte-workspace --restart always ghcr.io/cshdotcom/nodebyte-workspace:main
```

Åbn derefter [http://localhost:3000](http://localhost:3000).

| Image-tag | Indhold                                                                     |
| --------- | --------------------------------------------------------------------------- |
| `:main`   | Standardimage med afhængigheder til lokal AI                                |
| `:slim`   | Letvægtsimage med eksterne tjenester til embeddings, dokumentudtræk og tale |
| `:cuda`   | NodeByte med CUDA-acceleration                                            |
| `:ollama` | NodeByte med Ollama inkluderet                                            |
| `:dev`    | Nyeste udviklingsbuild                                                      |

Tilføj disse indstillinger til `docker run` før image-navnet efter behov:

| Indstilling                                          | Formål                                                                                 |
| ---------------------------------------------------- | -------------------------------------------------------------------------------------- |
| `-e OLLAMA_BASE_URL=http://your-ollama-server:11434` | Opret forbindelse til Ollama på en anden server                                        |
| `-e OPENAI_API_KEY=your_secret_key`                  | Angiv din OpenAI-API-nøgle                                                             |
| `-e HF_HUB_OFFLINE=1`                                | Deaktiver download af Hugging Face-modeller til offlinebrug                            |
| `--gpus all`                                         | Aktiver Nvidia-GPU-adgang for `:cuda` eller `:ollama`; kræver Nvidia Container Toolkit |

Se [installationsvejledningen til Docker](https://docs.nodebyte.cn/getting-started/quick-start/) for opsætning og konfigurationsmuligheder.

#### Desktop-app

[Download den native desktop-app](https://github.com/cshdotcom/desktop) til macOS, Windows og Linux.

[Læs dokumentationen →](https://docs.nodebyte.cn/getting-started/)

### Økosystem

- [Open Terminal](https://github.com/cshdotcom/open-terminal) / [Terminals (Enterprise)](https://github.com/cshdotcom/terminals): Det eksekveringslag, der gør NodeByte til et komplet agentmiljø, med enterprise-orkestrering af individuelle arbejdsområder til hver bruger.
- [Knowledge Base Sync (oikb)](https://github.com/cshdotcom/oikb): Spejl mapper, repositories, buckets og wikier i NodeByte Knowledge Bases med inkrementel synkronisering.
- [NodeByte Computer](https://github.com/cshdotcom/computer): Din computer i enhver browser: filer, editor, terminal, Git og valgfrie AI-agenter, som kører på din egen maskine.

Se [dokumentationen til økosystemet](https://docs.nodebyte.cn/ecosystem/) for flere oplysninger.

### Fejlfinding og opdateringer

Se [fejlfindingsvejledningen](https://docs.nodebyte.cn/troubleshooting/) ved forbindelsesproblemer og [opdateringsvejledningen](https://docs.nodebyte.cn/getting-started/updating) for at opdatere din installation.

### Dokumentation

Se [dokumentationen](https://docs.nodebyte.cn/) for konfiguration og brug samt [køreplanen](https://docs.nodebyte.cn/roadmap/) for planlagt arbejde.

For Docker Compose, Kubernetes og andre opsætninger, se [installationsdokumentationen](https://docs.nodebyte.cn/getting-started/).

### Hjælp

[Opret et issue](https://github.com/cshdotcom/nodebyte-workspace/issues), eller [start en diskussion](https://github.com/cshdotcom/nodebyte-workspace/discussions).

Find os på [Reddit](https://www.reddit.com/r/NodeByte/), [X](https://x.com/NodeByte) og [Discord](https://discord.gg/5rJgQTnV4s).

### Sikkerhed

Indberet sårbarheder fortroligt via [GitHub Security Advisories](https://github.com/cshdotcom/nodebyte-workspace/security). Sikkerhedsrapporter modtages kun via GitHub.

### Stjernehistorik

<a href="https://star-history.com/#nodebyte-workspace/nodebyte-workspace&Date">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date&theme=dark" />
    <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date" />
    <img alt="Diagram over stjernehistorik" src="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date" />
  </picture>
</a>

#### Licens

Indeholder kode under NodeByte License, som kræver, at NodeByte-brandingen bevares, samt tidligere bidrag under deres oprindelige licenser. Se [LICENSE](./LICENSE) og [LICENSE_HISTORY](./LICENSE_HISTORY) for vilkår og historik.

[Enterprise](https://docs.nodebyte.cn/enterprise) · [Karriere](https://careers.nodebyte.cn/) · [Støt projektet](https://github.com/sponsors/nodebyte-workspace)

Skabt af [Timothy Jaeryang Baek](https://github.com/tjbck).
