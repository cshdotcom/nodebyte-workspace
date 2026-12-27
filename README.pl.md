<h2>NodeByte</h2>

<p>NodeByte to <a href="https://docs.nodebyte.cn/"><strong>dom dla AI</strong></a>: rozszerzalna, łatwa w obsłudze platforma do samodzielnego hostowania, zaprojektowana do pracy całkowicie offline. Podłącz lokalne modele przez Ollama, korzystaj z API zgodnych z OpenAI dla modeli lokalnych i chmurowych lub dodawaj agentów przez <a href="https://docs.nodebyte.cn/features/open-terminal/agents">Agent Client Protocol (ACP)</a>.</p>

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

[![Prezentacja NodeByte](https://cdn.nodebyte.cn/nodebyte-workspace-demo.gif)](https://docs.nodebyte.cn/)

![GitHub stars](https://img.shields.io/github/stars/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub forks](https://img.shields.io/github/forks/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub watchers](https://img.shields.io/github/watchers/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub repo size](https://img.shields.io/github/repo-size/nodebyte-workspace/nodebyte-workspace)
![GitHub language count](https://img.shields.io/github/languages/count/nodebyte-workspace/nodebyte-workspace)
![GitHub top language](https://img.shields.io/github/languages/top/nodebyte-workspace/nodebyte-workspace)
![GitHub last commit](https://img.shields.io/github/last-commit/nodebyte-workspace/nodebyte-workspace?color=red)
[![Discord](https://img.shields.io/badge/Discord-Open_WebUI-blue?logo=discord&logoColor=white)](https://discord.gg/5rJgQTnV4s)
[![](https://img.shields.io/static/v1?label=Sponsor&message=Support&logo=GitHub&color=%23fe8e86)](https://github.com/sponsors/nodebyte-workspace)

[Poznaj NodeByte →](https://docs.nodebyte.cn/)

### Instalacja

#### Python

Wymaga Pythona 3.12.

```bash
pip install nodebyte-workspace
nodebyte-workspace serve
```

Następnie otwórz [http://localhost:8080](http://localhost:8080).

#### Docker

```bash
docker run -d -p 3000:8080 --add-host=host.docker.internal:host-gateway -v nodebyte-workspace:/app/backend/data --name nodebyte-workspace --restart always ghcr.io/cshdotcom/nodebyte-workspace:main
```

Następnie otwórz [http://localhost:3000](http://localhost:3000).

| Tag obrazu | Zawartość                                                                                       |
| ---------- | ----------------------------------------------------------------------------------------------- |
| `:main`    | Standardowy obraz z zależnościami dla lokalnej AI                                               |
| `:slim`    | Lekki obraz korzystający z usług zewnętrznych do osadzeń, ekstrakcji dokumentów i obsługi głosu |
| `:cuda`    | NodeByte z akceleracją CUDA                                                                   |
| `:ollama`  | NodeByte z dołączonym Ollama                                                                  |
| `:dev`     | Najnowsza kompilacja rozwojowa                                                                  |

W razie potrzeby dodaj te opcje do `docker run` przed nazwą obrazu:

| Opcja                                                | Zastosowanie                                                                               |
| ---------------------------------------------------- | ------------------------------------------------------------------------------------------ |
| `-e OLLAMA_BASE_URL=http://your-ollama-server:11434` | Połączenie z Ollama na innym serwerze                                                      |
| `-e OPENAI_API_KEY=your_secret_key`                  | Ustawienie klucza API OpenAI                                                               |
| `-e HF_HUB_OFFLINE=1`                                | Wyłączenie pobierania modeli Hugging Face do pracy offline                                 |
| `--gpus all`                                         | Włączenie dostępu do GPU Nvidia dla `:cuda` lub `:ollama`; wymaga Nvidia Container Toolkit |

Instrukcje i opcje konfiguracji znajdziesz w [przewodniku instalacji przez Docker](https://docs.nodebyte.cn/getting-started/quick-start/).

#### Aplikacja desktopowa

[Pobierz natywną aplikację desktopową](https://github.com/cshdotcom/desktop) dla macOS, Windows i Linux.

[Przeczytaj dokumentację →](https://docs.nodebyte.cn/getting-started/)

### Ekosystem

- [Open Terminal](https://github.com/cshdotcom/open-terminal) / [Terminals (Enterprise)](https://github.com/cshdotcom/terminals): Warstwa wykonawcza, która zmienia NodeByte w kompletne środowisko agentowe, z orkiestracją klasy enterprise dla osobnych przestrzeni roboczych użytkowników.
- [Knowledge Base Sync (oikb)](https://github.com/cshdotcom/oikb): Synchronizuj przyrostowo foldery, repozytoria, zasobniki i wiki z bazami wiedzy NodeByte.
- [NodeByte Computer](https://github.com/cshdotcom/computer): Twój komputer w dowolnej przeglądarce: pliki, edytor, terminal, Git i opcjonalni agenci AI, działający na twojej własnej maszynie.

Szczegóły znajdziesz w [dokumentacji ekosystemu](https://docs.nodebyte.cn/ecosystem/).

### Rozwiązywanie problemów i aktualizacje

W razie problemów z połączeniem skorzystaj z [poradnika rozwiązywania problemów](https://docs.nodebyte.cn/troubleshooting/), a aby zaktualizować instalację — z [poradnika aktualizacji](https://docs.nodebyte.cn/getting-started/updating).

### Dokumentacja

Informacje o konfiguracji i użytkowaniu znajdziesz w [dokumentacji](https://docs.nodebyte.cn/), a planowane prace w [planie rozwoju](https://docs.nodebyte.cn/roadmap/).

Informacje o Docker Compose, Kubernetes i innych sposobach instalacji znajdziesz w [dokumentacji instalacji](https://docs.nodebyte.cn/getting-started/).

### Pomoc

[Utwórz zgłoszenie](https://github.com/cshdotcom/nodebyte-workspace/issues) lub [rozpocznij dyskusję](https://github.com/cshdotcom/nodebyte-workspace/discussions).

Znajdziesz nas na [Reddicie](https://www.reddit.com/r/NodeByte/), [X](https://x.com/NodeByte) i [Discordzie](https://discord.gg/5rJgQTnV4s).

### Bezpieczeństwo

Zgłaszaj luki poufnie przez [GitHub Security Advisories](https://github.com/cshdotcom/nodebyte-workspace/security). Zgłoszenia dotyczące bezpieczeństwa przyjmujemy wyłącznie przez GitHub.

### Historia gwiazdek

<a href="https://star-history.com/#nodebyte-workspace/nodebyte-workspace&Date">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date&theme=dark" />
    <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date" />
    <img alt="Wykres historii gwiazdek" src="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date" />
  </picture>
</a>

#### Licencja

Zawiera kod na licencji NodeByte License, która wymaga zachowania oznaczeń marki NodeByte, oraz wcześniejsze wkłady na ich oryginalnych licencjach. Warunki i historię znajdziesz w [LICENSE](./LICENSE) i [LICENSE_HISTORY](./LICENSE_HISTORY).

[Enterprise](https://docs.nodebyte.cn/enterprise) · [Kariera](https://careers.nodebyte.cn/) · [Wesprzyj](https://github.com/sponsors/nodebyte-workspace)

Autor: [Timothy Jaeryang Baek](https://github.com/tjbck).
