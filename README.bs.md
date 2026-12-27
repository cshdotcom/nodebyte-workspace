<h2>NodeByte</h2>

<p>NodeByte je <a href="https://docs.nodebyte.cn/"><strong>dom za AI</strong></a>: proširiva platforma jednostavna za korištenje, koju sami hostujete i koja može raditi potpuno offline. Povežite lokalne modele putem Ollame, koristite API-je kompatibilne s OpenAI-jem za lokalne modele i modele u oblaku ili dodajte agente putem protokola <a href="https://docs.nodebyte.cn/features/open-terminal/agents">Agent Client Protocol (ACP)</a>.</p>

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

[![Demonstracija NodeByte-ja](https://cdn.nodebyte.cn/nodebyte-workspace-demo.gif)](https://docs.nodebyte.cn/)

![GitHub stars](https://img.shields.io/github/stars/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub forks](https://img.shields.io/github/forks/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub watchers](https://img.shields.io/github/watchers/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub repo size](https://img.shields.io/github/repo-size/nodebyte-workspace/nodebyte-workspace)
![GitHub language count](https://img.shields.io/github/languages/count/nodebyte-workspace/nodebyte-workspace)
![GitHub top language](https://img.shields.io/github/languages/top/nodebyte-workspace/nodebyte-workspace)
![GitHub last commit](https://img.shields.io/github/last-commit/nodebyte-workspace/nodebyte-workspace?color=red)
[![Discord](https://img.shields.io/badge/Discord-Open_WebUI-blue?logo=discord&logoColor=white)](https://discord.gg/5rJgQTnV4s)
[![](https://img.shields.io/static/v1?label=Sponsor&message=Support&logo=GitHub&color=%23fe8e86)](https://github.com/sponsors/nodebyte-workspace)

[Istražite NodeByte →](https://docs.nodebyte.cn/)

### Instalacija

#### Python

Potreban je Python 3.12.

```bash
pip install nodebyte-workspace
nodebyte-workspace serve
```

Zatim otvorite [http://localhost:8080](http://localhost:8080).

#### Docker

```bash
docker run -d -p 3000:8080 --add-host=host.docker.internal:host-gateway -v nodebyte-workspace:/app/backend/data --name nodebyte-workspace --restart always ghcr.io/cshdotcom/nodebyte-workspace:main
```

Zatim otvorite [http://localhost:3000](http://localhost:3000).

| Oznaka slike | Sadržaj                                                                                         |
| ------------ | ----------------------------------------------------------------------------------------------- |
| `:main`      | Standardna slika sa zavisnostima za lokalni AI                                                  |
| `:slim`      | Lagana slika koja koristi vanjske servise za embeddinge, izdvajanje sadržaja dokumenata i govor |
| `:cuda`      | NodeByte s CUDA ubrzanjem                                                                     |
| `:ollama`    | NodeByte s uključenom Ollamom                                                                 |
| `:dev`       | Najnovija razvojna verzija                                                                      |

Po potrebi dodajte ove opcije u `docker run` prije naziva slike:

| Opcija                                               | Namjena                                                                                           |
| ---------------------------------------------------- | ------------------------------------------------------------------------------------------------- |
| `-e OLLAMA_BASE_URL=http://your-ollama-server:11434` | Povezivanje s Ollamom na drugom serveru                                                           |
| `-e OPENAI_API_KEY=your_secret_key`                  | Postavljanje OpenAI API ključa                                                                    |
| `-e HF_HUB_OFFLINE=1`                                | Isključivanje preuzimanja Hugging Face modela za rad offline                                      |
| `--gpus all`                                         | Omogućavanje pristupa Nvidia GPU-u za `:cuda` ili `:ollama`; potreban je Nvidia Container Toolkit |

Upute i opcije konfiguracije nalaze se u [vodiču za instalaciju putem Dockera](https://docs.nodebyte.cn/getting-started/quick-start/).

#### Desktop aplikacija

[Preuzmite nativnu desktop aplikaciju](https://github.com/cshdotcom/desktop) za macOS, Windows i Linux.

[Pročitajte dokumentaciju →](https://docs.nodebyte.cn/getting-started/)

### Ekosistem

- [Open Terminal](https://github.com/cshdotcom/open-terminal) / [Terminals (Enterprise)](https://github.com/cshdotcom/terminals): Izvršni sloj koji pretvara NodeByte u potpuno okruženje za agente, s poslovnom orkestracijom zasebnih radnih prostora za svakog korisnika.
- [Knowledge Base Sync (oikb)](https://github.com/cshdotcom/oikb): Preslikajte foldere, repozitorije, spremnike i wikije u baze znanja NodeByte-ja uz inkrementalnu sinhronizaciju.
- [NodeByte Computer](https://github.com/cshdotcom/computer): Vaš računar u bilo kojem pregledniku: datoteke, uređivač, terminal, Git i opcionalni AI agenti koji rade na vašem stvarnom računaru.

Detalje potražite u [dokumentaciji ekosistema](https://docs.nodebyte.cn/ecosystem/).

### Rješavanje problema i ažuriranja

Za probleme s povezivanjem pogledajte [vodič za rješavanje problema](https://docs.nodebyte.cn/troubleshooting/), a za ažuriranje instalacije [vodič za ažuriranje](https://docs.nodebyte.cn/getting-started/updating).

### Dokumentacija

Za konfiguraciju i korištenje pogledajte [dokumentaciju](https://docs.nodebyte.cn/), a za planirani rad [plan razvoja](https://docs.nodebyte.cn/roadmap/).

Za Docker Compose, Kubernetes i druge načine instalacije pogledajte [dokumentaciju za instalaciju](https://docs.nodebyte.cn/getting-started/).

### Podrška

[Otvorite prijavu](https://github.com/cshdotcom/nodebyte-workspace/issues) ili [pokrenite raspravu](https://github.com/cshdotcom/nodebyte-workspace/discussions).

Pronađite nas na [Redditu](https://www.reddit.com/r/NodeByte/), [X-u](https://x.com/NodeByte) i [Discordu](https://discord.gg/5rJgQTnV4s).

### Sigurnost

Ranjivosti prijavite privatno putem [GitHub Security Advisories](https://github.com/cshdotcom/nodebyte-workspace/security). Sigurnosne prijave prihvatamo isključivo putem GitHuba.

### Historija zvjezdica

<a href="https://star-history.com/#nodebyte-workspace/nodebyte-workspace&Date">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date&theme=dark" />
    <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date" />
    <img alt="Grafikon historije zvjezdica" src="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date" />
  </picture>
</a>

#### Licenca

Sadrži kod pod licencom NodeByte License, koja zahtijeva očuvanje brenda NodeByte, te ranije doprinose pod njihovim izvornim licencama. Uslove i historiju pogledajte u [LICENSE](./LICENSE) i [LICENSE_HISTORY](./LICENSE_HISTORY).

[Enterprise](https://docs.nodebyte.cn/enterprise) · [Karijere](https://careers.nodebyte.cn/) · [Sponzorišite](https://github.com/sponsors/nodebyte-workspace)

Autor: [Timothy Jaeryang Baek](https://github.com/tjbck).
