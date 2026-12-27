<h2>NodeByte</h2>

<p>NodeByte ist <a href="https://docs.nodebyte.cn/"><strong>ein Zuhause für KI</strong></a>: eine erweiterbare, benutzerfreundliche Plattform zum Selbsthosten, die vollständig offline betrieben werden kann. Verbinde lokale Modelle über Ollama, nutze OpenAI-kompatible APIs für lokale und cloudbasierte Modelle oder füge Agenten über das <a href="https://docs.nodebyte.cn/features/open-terminal/agents">Agent Client Protocol (ACP)</a> hinzu.</p>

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

[![NodeByte in Aktion](https://cdn.nodebyte.cn/nodebyte-workspace-demo.gif)](https://docs.nodebyte.cn/)

![GitHub stars](https://img.shields.io/github/stars/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub forks](https://img.shields.io/github/forks/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub watchers](https://img.shields.io/github/watchers/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub repo size](https://img.shields.io/github/repo-size/nodebyte-workspace/nodebyte-workspace)
![GitHub language count](https://img.shields.io/github/languages/count/nodebyte-workspace/nodebyte-workspace)
![GitHub top language](https://img.shields.io/github/languages/top/nodebyte-workspace/nodebyte-workspace)
![GitHub last commit](https://img.shields.io/github/last-commit/nodebyte-workspace/nodebyte-workspace?color=red)
[![Discord](https://img.shields.io/badge/Discord-Open_WebUI-blue?logo=discord&logoColor=white)](https://discord.gg/5rJgQTnV4s)
[![](https://img.shields.io/static/v1?label=Sponsor&message=Support&logo=GitHub&color=%23fe8e86)](https://github.com/sponsors/nodebyte-workspace)

[NodeByte entdecken →](https://docs.nodebyte.cn/)

### Installation

#### Python

Erfordert Python 3.12.

```bash
pip install nodebyte-workspace
nodebyte-workspace serve
```

Öffne anschließend [http://localhost:8080](http://localhost:8080).

#### Docker

```bash
docker run -d -p 3000:8080 --add-host=host.docker.internal:host-gateway -v nodebyte-workspace:/app/backend/data --name nodebyte-workspace --restart always ghcr.io/cshdotcom/nodebyte-workspace:main
```

Öffne anschließend [http://localhost:3000](http://localhost:3000).

| Image-Tag | Inhalt                                                                                 |
| --------- | -------------------------------------------------------------------------------------- |
| `:main`   | Standard-Image mit Abhängigkeiten für lokale KI                                        |
| `:slim`   | Schlankes Image mit externen Diensten für Embeddings, Dokumentenextraktion und Sprache |
| `:cuda`   | NodeByte mit CUDA-Beschleunigung                                                     |
| `:ollama` | NodeByte mit integriertem Ollama                                                     |
| `:dev`    | Neuester Entwicklungsbuild                                                             |

Füge diese Optionen bei Bedarf vor dem Image-Namen zu `docker run` hinzu:

| Option                                               | Zweck                                                                                            |
| ---------------------------------------------------- | ------------------------------------------------------------------------------------------------ |
| `-e OLLAMA_BASE_URL=http://your-ollama-server:11434` | Verbindung zu Ollama auf einem anderen Server                                                    |
| `-e OPENAI_API_KEY=your_secret_key`                  | OpenAI-API-Schlüssel festlegen                                                                   |
| `-e HF_HUB_OFFLINE=1`                                | Downloads von Hugging-Face-Modellen für den Offlinebetrieb deaktivieren                          |
| `--gpus all`                                         | Nvidia-GPU-Zugriff für `:cuda` oder `:ollama` aktivieren; erfordert das Nvidia Container Toolkit |

Einrichtung und Konfigurationsoptionen findest du in der [Docker-Installationsanleitung](https://docs.nodebyte.cn/getting-started/quick-start/).

#### Desktop-App

[Native Desktop-App herunterladen](https://github.com/cshdotcom/desktop) für macOS, Windows und Linux.

[Dokumentation lesen →](https://docs.nodebyte.cn/getting-started/)

### Ökosystem

- [Open Terminal](https://github.com/cshdotcom/open-terminal) / [Terminals (Enterprise)](https://github.com/cshdotcom/terminals): Die Ausführungsebene, die NodeByte zu einer vollständigen Agentenumgebung macht, mit Enterprise-Orchestrierung für Arbeitsbereiche pro Benutzer.
- [Knowledge Base Sync (oikb)](https://github.com/cshdotcom/oikb): Ordner, Repositories, Buckets und Wikis durch inkrementelle Synchronisierung in NodeByte Knowledge Bases spiegeln.
- [NodeByte Computer](https://github.com/cshdotcom/computer): Dein Computer in jedem Browser: Dateien, Editor, Terminal, Git und optionale KI-Agenten auf deinem eigenen Rechner.

Weitere Informationen findest du in der [Ökosystem-Dokumentation](https://docs.nodebyte.cn/ecosystem/).

### Fehlerbehebung und Updates

Bei Verbindungsproblemen hilft die [Anleitung zur Fehlerbehebung](https://docs.nodebyte.cn/troubleshooting/); zum Aktualisieren deiner Installation gibt es die [Update-Anleitung](https://docs.nodebyte.cn/getting-started/updating).

### Dokumentation

Informationen zu Konfiguration und Nutzung findest du in der [Dokumentation](https://docs.nodebyte.cn/), geplante Arbeiten in der [Roadmap](https://docs.nodebyte.cn/roadmap/).

Für Docker Compose, Kubernetes und weitere Installationsarten siehe die [Installationsdokumentation](https://docs.nodebyte.cn/getting-started/).

### Hilfe

[Erstelle ein Issue](https://github.com/cshdotcom/nodebyte-workspace/issues) oder [starte eine Diskussion](https://github.com/cshdotcom/nodebyte-workspace/discussions).

Du findest uns auf [Reddit](https://www.reddit.com/r/NodeByte/), [X](https://x.com/NodeByte) und [Discord](https://discord.gg/5rJgQTnV4s).

### Sicherheit

Melde Sicherheitslücken vertraulich über [GitHub Security Advisories](https://github.com/cshdotcom/nodebyte-workspace/security). Sicherheitsmeldungen werden ausschließlich über GitHub angenommen.

### GitHub-Sterne im Zeitverlauf

<a href="https://star-history.com/#nodebyte-workspace/nodebyte-workspace&Date">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date&theme=dark" />
    <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date" />
    <img alt="Diagramm der GitHub-Sterne" src="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date" />
  </picture>
</a>

#### Lizenz

Enthält Code unter der NodeByte License, die den Erhalt des NodeByte-Brandings vorschreibt, sowie frühere Beiträge unter ihren ursprünglichen Lizenzen. Bedingungen und Lizenzhistorie stehen in [LICENSE](./LICENSE) und [LICENSE_HISTORY](./LICENSE_HISTORY).

[Enterprise](https://docs.nodebyte.cn/enterprise) · [Karriere](https://careers.nodebyte.cn/) · [Unterstützen](https://github.com/sponsors/nodebyte-workspace)

Erstellt von [Timothy Jaeryang Baek](https://github.com/tjbck).
