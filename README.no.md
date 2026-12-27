<h2>NodeByte</h2>

<p>NodeByte er <a href="https://docs.nodebyte.cn/"><strong>et hjem for KI</strong></a>: en utvidbar og brukervennlig plattform du drifter selv, bygget for å kjøre helt uten nettilgang. Koble til lokale modeller via Ollama, bruk OpenAI-kompatible API-er for lokale og skybaserte modeller, eller legg til agenter via <a href="https://docs.nodebyte.cn/features/open-terminal/agents">Agent Client Protocol (ACP)</a>.</p>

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

[![Demonstrasjon av NodeByte](https://cdn.nodebyte.cn/nodebyte-workspace-demo.gif)](https://docs.nodebyte.cn/)

![GitHub stars](https://img.shields.io/github/stars/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub forks](https://img.shields.io/github/forks/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub watchers](https://img.shields.io/github/watchers/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub repo size](https://img.shields.io/github/repo-size/nodebyte-workspace/nodebyte-workspace)
![GitHub language count](https://img.shields.io/github/languages/count/nodebyte-workspace/nodebyte-workspace)
![GitHub top language](https://img.shields.io/github/languages/top/nodebyte-workspace/nodebyte-workspace)
![GitHub last commit](https://img.shields.io/github/last-commit/nodebyte-workspace/nodebyte-workspace?color=red)
[![Discord](https://img.shields.io/badge/Discord-Open_WebUI-blue?logo=discord&logoColor=white)](https://discord.gg/5rJgQTnV4s)
[![](https://img.shields.io/static/v1?label=Sponsor&message=Support&logo=GitHub&color=%23fe8e86)](https://github.com/sponsors/nodebyte-workspace)

[Utforsk NodeByte →](https://docs.nodebyte.cn/)

### Installasjon

#### Python

Krever Python 3.12.

```bash
pip install nodebyte-workspace
nodebyte-workspace serve
```

Åpne deretter [http://localhost:8080](http://localhost:8080).

#### Docker

```bash
docker run -d -p 3000:8080 --add-host=host.docker.internal:host-gateway -v nodebyte-workspace:/app/backend/data --name nodebyte-workspace --restart always ghcr.io/cshdotcom/nodebyte-workspace:main
```

Åpne deretter [http://localhost:3000](http://localhost:3000).

| Image-tagg | Innhold                                                                       |
| ---------- | ----------------------------------------------------------------------------- |
| `:main`    | Standardimage med avhengigheter for lokal KI                                  |
| `:slim`    | Lettvektsimage med eksterne tjenester for embeddings, dokumentuttrekk og tale |
| `:cuda`    | NodeByte med CUDA-akselerasjon                                              |
| `:ollama`  | NodeByte med Ollama inkludert                                               |
| `:dev`     | Nyeste utviklingsbygg                                                         |

Legg til disse valgene i `docker run` før image-navnet etter behov:

| Valg                                                 | Formål                                                                                      |
| ---------------------------------------------------- | ------------------------------------------------------------------------------------------- |
| `-e OLLAMA_BASE_URL=http://your-ollama-server:11434` | Koble til Ollama på en annen server                                                         |
| `-e OPENAI_API_KEY=your_secret_key`                  | Angi OpenAI-API-nøkkelen din                                                                |
| `-e HF_HUB_OFFLINE=1`                                | Deaktiver nedlasting av Hugging Face-modeller for bruk uten nettilgang                      |
| `--gpus all`                                         | Aktiver tilgang til Nvidia-GPU for `:cuda` eller `:ollama`; krever Nvidia Container Toolkit |

Se [installasjonsveiledningen for Docker](https://docs.nodebyte.cn/getting-started/quick-start/) for oppsett og konfigurasjonsvalg.

#### Skrivebordsapp

[Last ned den native skrivebordsappen](https://github.com/cshdotcom/desktop) for macOS, Windows og Linux.

[Les dokumentasjonen →](https://docs.nodebyte.cn/getting-started/)

### Økosystem

- [Open Terminal](https://github.com/cshdotcom/open-terminal) / [Terminals (Enterprise)](https://github.com/cshdotcom/terminals): Utførelseslaget som gjør NodeByte til et komplett agentmiljø, med enterprise-orkestrering av egne arbeidsområder for hver bruker.
- [Knowledge Base Sync (oikb)](https://github.com/cshdotcom/oikb): Speil mapper, kodearkiver, bøtter og wikier til NodeByte Knowledge Bases med inkrementell synkronisering.
- [NodeByte Computer](https://github.com/cshdotcom/computer): Datamaskinen din i enhver nettleser: filer, editor, terminal, Git og valgfrie KI-agenter, som kjører på din egen maskin.

Se [økosystemets dokumentasjon](https://docs.nodebyte.cn/ecosystem/) for detaljer.

### Feilsøking og oppdateringer

Se [feilsøkingsveiledningen](https://docs.nodebyte.cn/troubleshooting/) ved tilkoblingsproblemer og [oppdateringsveiledningen](https://docs.nodebyte.cn/getting-started/updating) for å oppdatere installasjonen.

### Dokumentasjon

Se [dokumentasjonen](https://docs.nodebyte.cn/) for konfigurasjon og bruk, og [veikartet](https://docs.nodebyte.cn/roadmap/) for planlagt arbeid.

For Docker Compose, Kubernetes og andre oppsett, se [installasjonsdokumentasjonen](https://docs.nodebyte.cn/getting-started/).

### Hjelp

[Opprett en sak](https://github.com/cshdotcom/nodebyte-workspace/issues) eller [start en diskusjon](https://github.com/cshdotcom/nodebyte-workspace/discussions).

Du finner oss på [Reddit](https://www.reddit.com/r/NodeByte/), [X](https://x.com/NodeByte) og [Discord](https://discord.gg/5rJgQTnV4s).

### Sikkerhet

Rapporter sårbarheter privat via [GitHub Security Advisories](https://github.com/cshdotcom/nodebyte-workspace/security). Sikkerhetsrapporter mottas kun via GitHub.

### Stjernehistorikk

<a href="https://star-history.com/#nodebyte-workspace/nodebyte-workspace&Date">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date&theme=dark" />
    <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date" />
    <img alt="Diagram over stjernehistorikk" src="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date" />
  </picture>
</a>

#### Lisens

Inneholder kode under NodeByte License, som krever at NodeByte-merkevaren beholdes, samt tidligere bidrag under sine opprinnelige lisenser. Se [LICENSE](./LICENSE) og [LICENSE_HISTORY](./LICENSE_HISTORY) for vilkår og historikk.

[Enterprise](https://docs.nodebyte.cn/enterprise) · [Karriere](https://careers.nodebyte.cn/) · [Støtt prosjektet](https://github.com/sponsors/nodebyte-workspace)

Laget av [Timothy Jaeryang Baek](https://github.com/tjbck).
