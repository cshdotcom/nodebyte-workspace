<h2>NodeByte</h2>

<p>Το NodeByte είναι <a href="https://docs.nodebyte.cn/"><strong>ένα σπίτι για την τεχνητή νοημοσύνη</strong></a>: μια επεκτάσιμη, εύχρηστη πλατφόρμα που φιλοξενείτε εσείς, σχεδιασμένη να λειτουργεί πλήρως εκτός σύνδεσης. Συνδέστε τοπικά μοντέλα μέσω του Ollama, χρησιμοποιήστε API συμβατά με το OpenAI για τοπικά μοντέλα και μοντέλα στο cloud ή προσθέστε πράκτορες μέσω του <a href="https://docs.nodebyte.cn/features/open-terminal/agents">Agent Client Protocol (ACP)</a>.</p>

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

[![Επίδειξη του NodeByte](https://cdn.nodebyte.cn/nodebyte-workspace-demo.gif)](https://docs.nodebyte.cn/)

![GitHub stars](https://img.shields.io/github/stars/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub forks](https://img.shields.io/github/forks/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub watchers](https://img.shields.io/github/watchers/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub repo size](https://img.shields.io/github/repo-size/nodebyte-workspace/nodebyte-workspace)
![GitHub language count](https://img.shields.io/github/languages/count/nodebyte-workspace/nodebyte-workspace)
![GitHub top language](https://img.shields.io/github/languages/top/nodebyte-workspace/nodebyte-workspace)
![GitHub last commit](https://img.shields.io/github/last-commit/nodebyte-workspace/nodebyte-workspace?color=red)
[![Discord](https://img.shields.io/badge/Discord-Open_WebUI-blue?logo=discord&logoColor=white)](https://discord.gg/5rJgQTnV4s)
[![](https://img.shields.io/static/v1?label=Sponsor&message=Support&logo=GitHub&color=%23fe8e86)](https://github.com/sponsors/nodebyte-workspace)

[Εξερευνήστε το NodeByte →](https://docs.nodebyte.cn/)

### Εγκατάσταση

#### Python

Απαιτείται Python 3.12.

```bash
pip install nodebyte-workspace
nodebyte-workspace serve
```

Στη συνέχεια, ανοίξτε το [http://localhost:8080](http://localhost:8080).

#### Docker

```bash
docker run -d -p 3000:8080 --add-host=host.docker.internal:host-gateway -v nodebyte-workspace:/app/backend/data --name nodebyte-workspace --restart always ghcr.io/cshdotcom/nodebyte-workspace:main
```

Στη συνέχεια, ανοίξτε το [http://localhost:3000](http://localhost:3000).

| Ετικέτα εικόνας | Περιεχόμενο                                                                                                 |
| --------------- | ----------------------------------------------------------------------------------------------------------- |
| `:main`         | Τυπική εικόνα με εξαρτήσεις για τοπική AI                                                                   |
| `:slim`         | Ελαφριά εικόνα που χρησιμοποιεί εξωτερικές υπηρεσίες για embeddings, εξαγωγή περιεχομένου εγγράφων και φωνή |
| `:cuda`         | NodeByte με επιτάχυνση CUDA                                                                               |
| `:ollama`       | NodeByte με ενσωματωμένο Ollama                                                                           |
| `:dev`          | Νεότερη έκδοση ανάπτυξης                                                                                    |

Προσθέστε αυτές τις επιλογές στο `docker run` πριν από το όνομα της εικόνας, ανάλογα με τις ανάγκες σας:

| Επιλογή                                              | Σκοπός                                                                                            |
| ---------------------------------------------------- | ------------------------------------------------------------------------------------------------- |
| `-e OLLAMA_BASE_URL=http://your-ollama-server:11434` | Σύνδεση με Ollama σε άλλον διακομιστή                                                             |
| `-e OPENAI_API_KEY=your_secret_key`                  | Ορισμός του κλειδιού API OpenAI                                                                   |
| `-e HF_HUB_OFFLINE=1`                                | Απενεργοποίηση λήψεων μοντέλων Hugging Face για χρήση εκτός σύνδεσης                              |
| `--gpus all`                                         | Ενεργοποίηση πρόσβασης σε GPU Nvidia για `:cuda` ή `:ollama`· απαιτείται Nvidia Container Toolkit |

Δείτε τον [οδηγό εγκατάστασης με Docker](https://docs.nodebyte.cn/getting-started/quick-start/) για οδηγίες και επιλογές διαμόρφωσης.

#### Εφαρμογή υπολογιστή

[Κατεβάστε την εγγενή εφαρμογή υπολογιστή](https://github.com/cshdotcom/desktop) για macOS, Windows και Linux.

[Διαβάστε την τεκμηρίωση →](https://docs.nodebyte.cn/getting-started/)

### Οικοσύστημα

- [Open Terminal](https://github.com/cshdotcom/open-terminal) / [Terminals (Enterprise)](https://github.com/cshdotcom/terminals): Το επίπεδο εκτέλεσης που μετατρέπει το NodeByte σε πλήρες περιβάλλον πρακτόρων, με εταιρική ενορχήστρωση χώρων εργασίας ανά χρήστη.
- [Knowledge Base Sync (oikb)](https://github.com/cshdotcom/oikb): Αντικατοπτρίστε φακέλους, αποθετήρια, buckets και wiki στις βάσεις γνώσεων του NodeByte με αυξητικό συγχρονισμό.
- [NodeByte Computer](https://github.com/cshdotcom/computer): Ο υπολογιστής σας σε οποιονδήποτε περιηγητή: αρχεία, επεξεργαστής, τερματικό, Git και προαιρετικοί πράκτορες AI, που εκτελούνται στο πραγματικό σας μηχάνημα.

Δείτε την [τεκμηρίωση του οικοσυστήματος](https://docs.nodebyte.cn/ecosystem/) για λεπτομέρειες.

### Αντιμετώπιση προβλημάτων και ενημερώσεις

Δείτε τον [οδηγό αντιμετώπισης προβλημάτων](https://docs.nodebyte.cn/troubleshooting/) για προβλήματα σύνδεσης και τον [οδηγό ενημέρωσης](https://docs.nodebyte.cn/getting-started/updating) για να ενημερώσετε την εγκατάστασή σας.

### Τεκμηρίωση

Δείτε την [τεκμηρίωση](https://docs.nodebyte.cn/) για τη διαμόρφωση και τη χρήση, και τον [οδικό χάρτη](https://docs.nodebyte.cn/roadmap/) για τις προγραμματισμένες εργασίες.

Για Docker Compose, Kubernetes και άλλες εγκαταστάσεις, δείτε την [τεκμηρίωση εγκατάστασης](https://docs.nodebyte.cn/getting-started/).

### Υποστήριξη

[Ανοίξτε ένα issue](https://github.com/cshdotcom/nodebyte-workspace/issues) ή [ξεκινήστε μια συζήτηση](https://github.com/cshdotcom/nodebyte-workspace/discussions).

Βρείτε μας στο [Reddit](https://www.reddit.com/r/NodeByte/), στο [X](https://x.com/NodeByte) και στο [Discord](https://discord.gg/5rJgQTnV4s).

### Ασφάλεια

Αναφέρετε ευπάθειες ιδιωτικά μέσω των [GitHub Security Advisories](https://github.com/cshdotcom/nodebyte-workspace/security). Οι αναφορές ασφάλειας γίνονται δεκτές μόνο μέσω του GitHub.

### Ιστορικό αστεριών

<a href="https://star-history.com/#nodebyte-workspace/nodebyte-workspace&Date">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date&theme=dark" />
    <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date" />
    <img alt="Γράφημα ιστορικού αστεριών" src="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date" />
  </picture>
</a>

#### Άδεια χρήσης

Περιλαμβάνει κώδικα υπό την NodeByte License, η οποία απαιτεί τη διατήρηση της ταυτότητας του NodeByte, καθώς και παλαιότερες συνεισφορές υπό τις αρχικές τους άδειες. Δείτε τα [LICENSE](./LICENSE) και [LICENSE_HISTORY](./LICENSE_HISTORY) για τους όρους και το ιστορικό.

[Επιχειρήσεις](https://docs.nodebyte.cn/enterprise) · [Καριέρα](https://careers.nodebyte.cn/) · [Χορηγία](https://github.com/sponsors/nodebyte-workspace)

Δημιουργήθηκε από τον [Timothy Jaeryang Baek](https://github.com/tjbck).
