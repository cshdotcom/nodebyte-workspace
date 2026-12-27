<h2>NodeByte</h2>

<p>NodeByte — це <a href="https://docs.nodebyte.cn/"><strong>дім для ШІ</strong></a>: розширювана й зручна платформа для самостійного розгортання, здатна працювати повністю офлайн. Підключайте локальні моделі через Ollama, використовуйте сумісні з OpenAI API для локальних і хмарних моделей або додавайте агентів через <a href="https://docs.nodebyte.cn/features/open-terminal/agents">Agent Client Protocol (ACP)</a>.</p>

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

[![Демонстрація NodeByte](https://cdn.nodebyte.cn/nodebyte-workspace-demo.gif)](https://docs.nodebyte.cn/)

![GitHub stars](https://img.shields.io/github/stars/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub forks](https://img.shields.io/github/forks/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub watchers](https://img.shields.io/github/watchers/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub repo size](https://img.shields.io/github/repo-size/nodebyte-workspace/nodebyte-workspace)
![GitHub language count](https://img.shields.io/github/languages/count/nodebyte-workspace/nodebyte-workspace)
![GitHub top language](https://img.shields.io/github/languages/top/nodebyte-workspace/nodebyte-workspace)
![GitHub last commit](https://img.shields.io/github/last-commit/nodebyte-workspace/nodebyte-workspace?color=red)
[![Discord](https://img.shields.io/badge/Discord-Open_WebUI-blue?logo=discord&logoColor=white)](https://discord.gg/5rJgQTnV4s)
[![](https://img.shields.io/static/v1?label=Sponsor&message=Support&logo=GitHub&color=%23fe8e86)](https://github.com/sponsors/nodebyte-workspace)

[Дізнатися про NodeByte →](https://docs.nodebyte.cn/)

### Встановлення

#### Python

Потрібен Python 3.12.

```bash
pip install nodebyte-workspace
nodebyte-workspace serve
```

Потім відкрийте [http://localhost:8080](http://localhost:8080).

#### Docker

```bash
docker run -d -p 3000:8080 --add-host=host.docker.internal:host-gateway -v nodebyte-workspace:/app/backend/data --name nodebyte-workspace --restart always ghcr.io/cshdotcom/nodebyte-workspace:main
```

Потім відкрийте [http://localhost:3000](http://localhost:3000).

| Тег образу | Вміст                                                                                                       |
| ---------- | ----------------------------------------------------------------------------------------------------------- |
| `:main`    | Стандартний образ із залежностями для локального ШІ                                                         |
| `:slim`    | Полегшений образ із зовнішніми сервісами для ембедингів, видобування даних із документів і обробки мовлення |
| `:cuda`    | NodeByte з прискоренням CUDA                                                                              |
| `:ollama`  | NodeByte із вбудованим Ollama                                                                             |
| `:dev`     | Найновіша збірка для розробки                                                                               |

За потреби додайте ці параметри до `docker run` перед назвою образу:

| Параметр                                             | Призначення                                                                       |
| ---------------------------------------------------- | --------------------------------------------------------------------------------- |
| `-e OLLAMA_BASE_URL=http://your-ollama-server:11434` | Підключення до Ollama на іншому сервері                                           |
| `-e OPENAI_API_KEY=your_secret_key`                  | Встановлення ключа API OpenAI                                                     |
| `-e HF_HUB_OFFLINE=1`                                | Вимкнення завантаження моделей Hugging Face для роботи офлайн                     |
| `--gpus all`                                         | Доступ до GPU Nvidia для `:cuda` або `:ollama`; потрібен Nvidia Container Toolkit |

Інструкції та параметри налаштування наведено в [посібнику зі встановлення через Docker](https://docs.nodebyte.cn/getting-started/quick-start/).

#### Настільний застосунок

[Завантажте нативний настільний застосунок](https://github.com/cshdotcom/desktop) для macOS, Windows і Linux.

[Читати документацію →](https://docs.nodebyte.cn/getting-started/)

### Екосистема

- [Open Terminal](https://github.com/cshdotcom/open-terminal) / [Terminals (Enterprise)](https://github.com/cshdotcom/terminals): Шар виконання дій, який перетворює NodeByte на повноцінне середовище для агентів, із корпоративною оркестрацією окремих робочих просторів користувачів.
- [Knowledge Base Sync (oikb)](https://github.com/cshdotcom/oikb): Дзеркальне копіювання папок, репозиторіїв, бакетів і вікі до баз знань NodeByte з інкрементальною синхронізацією.
- [NodeByte Computer](https://github.com/cshdotcom/computer): Ваш комп’ютер у будь-якому браузері: файли, редактор, термінал, Git і необов’язкові ШІ-агенти, що працюють на вашій реальній машині.

Докладніше — у [документації екосистеми](https://docs.nodebyte.cn/ecosystem/).

### Усунення несправностей та оновлення

У разі проблем із підключенням дивіться [посібник з усунення несправностей](https://docs.nodebyte.cn/troubleshooting/), а для оновлення інсталяції — [посібник з оновлення](https://docs.nodebyte.cn/getting-started/updating).

### Документація

Налаштування й використання описано в [документації](https://docs.nodebyte.cn/), а заплановані роботи — у [дорожній карті](https://docs.nodebyte.cn/roadmap/).

Для Docker Compose, Kubernetes та інших способів встановлення дивіться [документацію зі встановлення](https://docs.nodebyte.cn/getting-started/).

### Підтримка

[Створіть issue](https://github.com/cshdotcom/nodebyte-workspace/issues) або [розпочніть обговорення](https://github.com/cshdotcom/nodebyte-workspace/discussions).

Знайдіть нас на [Reddit](https://www.reddit.com/r/NodeByte/), [X](https://x.com/NodeByte) і [Discord](https://discord.gg/5rJgQTnV4s).

### Безпека

Повідомляйте про вразливості конфіденційно через [GitHub Security Advisories](https://github.com/cshdotcom/nodebyte-workspace/security). Повідомлення про безпеку приймаються лише через GitHub.

### Історія зірок

<a href="https://star-history.com/#nodebyte-workspace/nodebyte-workspace&Date">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date&theme=dark" />
    <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date" />
    <img alt="Графік історії зірок" src="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date" />
  </picture>
</a>

#### Ліцензія

Містить код під NodeByte License, яка вимагає збереження брендингу NodeByte, а також попередні внески під їхніми початковими ліцензіями. Умови й історію наведено в [LICENSE](./LICENSE) та [LICENSE_HISTORY](./LICENSE_HISTORY).

[Для організацій](https://docs.nodebyte.cn/enterprise) · [Кар’єра](https://careers.nodebyte.cn/) · [Підтримати проєкт](https://github.com/sponsors/nodebyte-workspace)

Автор: [Timothy Jaeryang Baek](https://github.com/tjbck).
