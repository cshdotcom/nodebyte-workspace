<h2>NodeByte</h2>

<p>NodeByte — это <a href="https://docs.nodebyte.cn/"><strong>дом для ИИ</strong></a>: расширяемая и удобная платформа для самостоятельного размещения, способная работать полностью офлайн. Подключайте локальные модели через Ollama, используйте совместимые с OpenAI API для локальных и облачных моделей или добавляйте агентов через <a href="https://docs.nodebyte.cn/features/open-terminal/agents">Agent Client Protocol (ACP)</a>.</p>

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

[![Демонстрация NodeByte](https://cdn.nodebyte.cn/nodebyte-workspace-demo.gif)](https://docs.nodebyte.cn/)

![GitHub stars](https://img.shields.io/github/stars/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub forks](https://img.shields.io/github/forks/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub watchers](https://img.shields.io/github/watchers/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub repo size](https://img.shields.io/github/repo-size/nodebyte-workspace/nodebyte-workspace)
![GitHub language count](https://img.shields.io/github/languages/count/nodebyte-workspace/nodebyte-workspace)
![GitHub top language](https://img.shields.io/github/languages/top/nodebyte-workspace/nodebyte-workspace)
![GitHub last commit](https://img.shields.io/github/last-commit/nodebyte-workspace/nodebyte-workspace?color=red)
[![Discord](https://img.shields.io/badge/Discord-Open_WebUI-blue?logo=discord&logoColor=white)](https://discord.gg/5rJgQTnV4s)
[![](https://img.shields.io/static/v1?label=Sponsor&message=Support&logo=GitHub&color=%23fe8e86)](https://github.com/sponsors/nodebyte-workspace)

[Знакомство с NodeByte →](https://docs.nodebyte.cn/)

### Установка

#### Python

Требуется Python 3.12.

```bash
pip install nodebyte-workspace
nodebyte-workspace serve
```

Затем откройте [http://localhost:8080](http://localhost:8080).

#### Docker

```bash
docker run -d -p 3000:8080 --add-host=host.docker.internal:host-gateway -v nodebyte-workspace:/app/backend/data --name nodebyte-workspace --restart always ghcr.io/cshdotcom/nodebyte-workspace:main
```

Затем откройте [http://localhost:3000](http://localhost:3000).

| Тег образа | Содержимое                                                                                               |
| ---------- | -------------------------------------------------------------------------------------------------------- |
| `:main`    | Стандартный образ с зависимостями для локального ИИ                                                      |
| `:slim`    | Облегчённый образ с внешними сервисами для эмбеддингов, извлечения данных из документов и обработки речи |
| `:cuda`    | NodeByte с ускорением CUDA                                                                             |
| `:ollama`  | NodeByte со встроенным Ollama                                                                          |
| `:dev`     | Последняя сборка для разработки                                                                          |

При необходимости добавьте эти параметры в `docker run` перед именем образа:

| Параметр                                             | Назначение                                                                        |
| ---------------------------------------------------- | --------------------------------------------------------------------------------- |
| `-e OLLAMA_BASE_URL=http://your-ollama-server:11434` | Подключение к Ollama на другом сервере                                            |
| `-e OPENAI_API_KEY=your_secret_key`                  | Установка ключа API OpenAI                                                        |
| `-e HF_HUB_OFFLINE=1`                                | Отключение загрузки моделей Hugging Face для работы офлайн                        |
| `--gpus all`                                         | Доступ к GPU Nvidia для `:cuda` или `:ollama`; требуется Nvidia Container Toolkit |

Инструкции и параметры настройки приведены в [руководстве по установке через Docker](https://docs.nodebyte.cn/getting-started/quick-start/).

#### Приложение для компьютера

[Скачайте нативное приложение](https://github.com/cshdotcom/desktop) для macOS, Windows и Linux.

[Читать документацию →](https://docs.nodebyte.cn/getting-started/)

### Экосистема

- [Open Terminal](https://github.com/cshdotcom/open-terminal) / [Terminals (Enterprise)](https://github.com/cshdotcom/terminals): Слой выполнения действий, который превращает NodeByte в полноценную среду для агентов, с корпоративной оркестрацией отдельных рабочих пространств пользователей.
- [Knowledge Base Sync (oikb)](https://github.com/cshdotcom/oikb): Зеркалирование папок, репозиториев, бакетов и вики в базы знаний NodeByte с инкрементальной синхронизацией.
- [NodeByte Computer](https://github.com/cshdotcom/computer): Ваш компьютер в любом браузере: файлы, редактор, терминал, Git и необязательные ИИ-агенты, работающие на вашей реальной машине.

Подробнее — в [документации экосистемы](https://docs.nodebyte.cn/ecosystem/).

### Устранение неполадок и обновления

При проблемах с подключением обратитесь к [руководству по устранению неполадок](https://docs.nodebyte.cn/troubleshooting/), а для обновления установки — к [руководству по обновлению](https://docs.nodebyte.cn/getting-started/updating).

### Документация

Настройка и использование описаны в [документации](https://docs.nodebyte.cn/), а запланированные работы — в [дорожной карте](https://docs.nodebyte.cn/roadmap/).

Для Docker Compose, Kubernetes и других вариантов установки см. [документацию по установке](https://docs.nodebyte.cn/getting-started/).

### Поддержка

[Создайте issue](https://github.com/cshdotcom/nodebyte-workspace/issues) или [начните обсуждение](https://github.com/cshdotcom/nodebyte-workspace/discussions).

Мы есть на [Reddit](https://www.reddit.com/r/NodeByte/), [X](https://x.com/NodeByte) и [Discord](https://discord.gg/5rJgQTnV4s).

### Безопасность

Сообщайте об уязвимостях конфиденциально через [GitHub Security Advisories](https://github.com/cshdotcom/nodebyte-workspace/security). Сообщения о безопасности принимаются только через GitHub.

### История звёзд

<a href="https://star-history.com/#nodebyte-workspace/nodebyte-workspace&Date">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date&theme=dark" />
    <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date" />
    <img alt="График истории звёзд" src="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date" />
  </picture>
</a>

#### Лицензия

Включает код под NodeByte License, которая требует сохранения брендинга NodeByte, а также предыдущие вклады под их исходными лицензиями. Условия и история приведены в [LICENSE](./LICENSE) и [LICENSE_HISTORY](./LICENSE_HISTORY).

[Для организаций](https://docs.nodebyte.cn/enterprise) · [Карьера](https://careers.nodebyte.cn/) · [Поддержать проект](https://github.com/sponsors/nodebyte-workspace)

Автор: [Timothy Jaeryang Baek](https://github.com/tjbck).
