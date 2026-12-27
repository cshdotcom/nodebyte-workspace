<h2>NodeByte</h2>

<p>NodeByte est <a href="https://docs.nodebyte.cn/"><strong>un foyer pour l’IA</strong></a> : une plateforme auto-hébergée, extensible et facile à utiliser, conçue pour fonctionner entièrement hors ligne. Connectez des modèles locaux via Ollama, utilisez des API compatibles avec OpenAI pour des modèles locaux et cloud ou ajoutez des agents via <a href="https://docs.nodebyte.cn/features/open-terminal/agents">Agent Client Protocol (ACP)</a>.</p>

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

[![Démonstration d’NodeByte](https://cdn.nodebyte.cn/nodebyte-workspace-demo.gif)](https://docs.nodebyte.cn/)

![GitHub stars](https://img.shields.io/github/stars/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub forks](https://img.shields.io/github/forks/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub watchers](https://img.shields.io/github/watchers/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub repo size](https://img.shields.io/github/repo-size/nodebyte-workspace/nodebyte-workspace)
![GitHub language count](https://img.shields.io/github/languages/count/nodebyte-workspace/nodebyte-workspace)
![GitHub top language](https://img.shields.io/github/languages/top/nodebyte-workspace/nodebyte-workspace)
![GitHub last commit](https://img.shields.io/github/last-commit/nodebyte-workspace/nodebyte-workspace?color=red)
[![Discord](https://img.shields.io/badge/Discord-Open_WebUI-blue?logo=discord&logoColor=white)](https://discord.gg/5rJgQTnV4s)
[![](https://img.shields.io/static/v1?label=Sponsor&message=Support&logo=GitHub&color=%23fe8e86)](https://github.com/sponsors/nodebyte-workspace)

[Découvrir NodeByte →](https://docs.nodebyte.cn/)

### Installation

#### Python

Nécessite Python 3.12.

```bash
pip install nodebyte-workspace
nodebyte-workspace serve
```

Ouvrez ensuite [http://localhost:8080](http://localhost:8080).

#### Docker

```bash
docker run -d -p 3000:8080 --add-host=host.docker.internal:host-gateway -v nodebyte-workspace:/app/backend/data --name nodebyte-workspace --restart always ghcr.io/cshdotcom/nodebyte-workspace:main
```

Ouvrez ensuite [http://localhost:3000](http://localhost:3000).

| Tag de l’image | Contenu                                                                                                |
| -------------- | ------------------------------------------------------------------------------------------------------ |
| `:main`        | Image standard avec les dépendances d’IA locales                                                       |
| `:slim`        | Image légère utilisant des services externes pour les embeddings, l’extraction de documents et la voix |
| `:cuda`        | NodeByte avec accélération CUDA                                                                      |
| `:ollama`      | NodeByte avec Ollama intégré                                                                         |
| `:dev`         | Dernière version de développement                                                                      |

Ajoutez ces options à `docker run` avant le nom de l’image, selon vos besoins :

| Option                                               | Fonction                                                                                      |
| ---------------------------------------------------- | --------------------------------------------------------------------------------------------- |
| `-e OLLAMA_BASE_URL=http://your-ollama-server:11434` | Se connecter à Ollama sur un autre serveur                                                    |
| `-e OPENAI_API_KEY=your_secret_key`                  | Définir votre clé API OpenAI                                                                  |
| `-e HF_HUB_OFFLINE=1`                                | Désactiver le téléchargement des modèles Hugging Face pour une utilisation hors ligne         |
| `--gpus all`                                         | Activer l’accès aux GPU Nvidia pour `:cuda` ou `:ollama` ; nécessite Nvidia Container Toolkit |

Consultez le [guide d’installation Docker](https://docs.nodebyte.cn/getting-started/quick-start/) pour les instructions et les options de configuration.

#### Application de bureau

[Téléchargez l’application de bureau native](https://github.com/cshdotcom/desktop) pour macOS, Windows et Linux.

[Lire la documentation →](https://docs.nodebyte.cn/getting-started/)

### Écosystème

- [Open Terminal](https://github.com/cshdotcom/open-terminal) / [Terminals (Enterprise)](https://github.com/cshdotcom/terminals): La couche d’exécution qui fait d’NodeByte un environnement complet pour les agents, avec une orchestration d’entreprise des espaces de travail individuels.
- [Knowledge Base Sync (oikb)](https://github.com/cshdotcom/oikb): Répliquez dossiers, dépôts, buckets et wikis dans les bases de connaissances NodeByte grâce à la synchronisation incrémentale.
- [NodeByte Computer](https://github.com/cshdotcom/computer): Votre ordinateur dans n’importe quel navigateur : fichiers, éditeur, terminal, Git et agents IA facultatifs, exécutés sur votre propre machine.

Consultez la [documentation de l’écosystème](https://docs.nodebyte.cn/ecosystem/) pour en savoir plus.

### Dépannage et mises à jour

Consultez le [guide de dépannage](https://docs.nodebyte.cn/troubleshooting/) pour les problèmes de connexion et le [guide de mise à jour](https://docs.nodebyte.cn/getting-started/updating) pour actualiser votre installation.

### Documentation

Consultez la [documentation](https://docs.nodebyte.cn/) pour la configuration et l’utilisation, et la [feuille de route](https://docs.nodebyte.cn/roadmap/) pour les travaux prévus.

Pour Docker Compose, Kubernetes et les autres modes d’installation, consultez la [documentation d’installation](https://docs.nodebyte.cn/getting-started/).

### Assistance

[Ouvrez une issue](https://github.com/cshdotcom/nodebyte-workspace/issues) ou [lancez une discussion](https://github.com/cshdotcom/nodebyte-workspace/discussions).

Retrouvez-nous sur [Reddit](https://www.reddit.com/r/NodeByte/), [X](https://x.com/NodeByte) et [Discord](https://discord.gg/5rJgQTnV4s).

### Sécurité

Signalez les vulnérabilités de manière confidentielle via [GitHub Security Advisories](https://github.com/cshdotcom/nodebyte-workspace/security). Les signalements de sécurité sont acceptés uniquement sur GitHub.

### Historique des étoiles

<a href="https://star-history.com/#nodebyte-workspace/nodebyte-workspace&Date">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date&theme=dark" />
    <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date" />
    <img alt="Graphique de l’historique des étoiles" src="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date" />
  </picture>
</a>

#### Licence

Inclut du code sous NodeByte License, qui impose de conserver l’identité de marque NodeByte, ainsi que des contributions antérieures sous leurs licences d’origine. Consultez [LICENSE](./LICENSE) et [LICENSE_HISTORY](./LICENSE_HISTORY) pour les conditions et l’historique.

[Entreprise](https://docs.nodebyte.cn/enterprise) · [Carrières](https://careers.nodebyte.cn/) · [Soutenir](https://github.com/sponsors/nodebyte-workspace)

Créé par [Timothy Jaeryang Baek](https://github.com/tjbck).
