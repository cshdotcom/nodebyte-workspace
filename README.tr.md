<h2>NodeByte</h2>

<p>NodeByte, <a href="https://docs.nodebyte.cn/"><strong>yapay zekâ için bir yuva</strong></a>dır: tamamen çevrimdışı çalışmak üzere tasarlanmış, genişletilebilir, kullanımı kolay ve kendi sunucunuzda barındırabileceğiniz bir platform. Yerel modellere Ollama üzerinden bağlanın, yerel ve bulut modelleri için OpenAI uyumlu API’leri kullanın veya <a href="https://docs.nodebyte.cn/features/open-terminal/agents">Agent Client Protocol (ACP)</a> üzerinden ajanlar ekleyin.</p>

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

[![NodeByte tanıtımı](https://cdn.nodebyte.cn/nodebyte-workspace-demo.gif)](https://docs.nodebyte.cn/)

![GitHub stars](https://img.shields.io/github/stars/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub forks](https://img.shields.io/github/forks/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub watchers](https://img.shields.io/github/watchers/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub repo size](https://img.shields.io/github/repo-size/nodebyte-workspace/nodebyte-workspace)
![GitHub language count](https://img.shields.io/github/languages/count/nodebyte-workspace/nodebyte-workspace)
![GitHub top language](https://img.shields.io/github/languages/top/nodebyte-workspace/nodebyte-workspace)
![GitHub last commit](https://img.shields.io/github/last-commit/nodebyte-workspace/nodebyte-workspace?color=red)
[![Discord](https://img.shields.io/badge/Discord-Open_WebUI-blue?logo=discord&logoColor=white)](https://discord.gg/5rJgQTnV4s)
[![](https://img.shields.io/static/v1?label=Sponsor&message=Support&logo=GitHub&color=%23fe8e86)](https://github.com/sponsors/nodebyte-workspace)

[NodeByte’ı keşfedin →](https://docs.nodebyte.cn/)

### Kurulum

#### Python

Python 3.12 gerektirir.

```bash
pip install nodebyte-workspace
nodebyte-workspace serve
```

Ardından [http://localhost:8080](http://localhost:8080) adresini açın.

#### Docker

```bash
docker run -d -p 3000:8080 --add-host=host.docker.internal:host-gateway -v nodebyte-workspace:/app/backend/data --name nodebyte-workspace --restart always ghcr.io/cshdotcom/nodebyte-workspace:main
```

Ardından [http://localhost:3000](http://localhost:3000) adresini açın.

| İmaj etiketi | İçerik                                                                            |
| ------------ | --------------------------------------------------------------------------------- |
| `:main`      | Yerel yapay zekâ bağımlılıklarını içeren standart imaj                            |
| `:slim`      | Gömme vektörleri, belge çıkarımı ve ses için harici hizmetler kullanan hafif imaj |
| `:cuda`      | CUDA hızlandırmalı NodeByte                                                     |
| `:ollama`    | Ollama ile birlikte gelen NodeByte                                              |
| `:dev`       | En son geliştirme derlemesi                                                       |

Gerektiğinde bu seçenekleri `docker run` komutunda imaj adından önce ekleyin:

| Seçenek                                              | Amaç                                                                                                |
| ---------------------------------------------------- | --------------------------------------------------------------------------------------------------- |
| `-e OLLAMA_BASE_URL=http://your-ollama-server:11434` | Başka bir sunucudaki Ollama’ya bağlanma                                                             |
| `-e OPENAI_API_KEY=your_secret_key`                  | OpenAI API anahtarınızı ayarlama                                                                    |
| `-e HF_HUB_OFFLINE=1`                                | Çevrimdışı kullanım için Hugging Face model indirmelerini devre dışı bırakma                        |
| `--gpus all`                                         | `:cuda` veya `:ollama` için Nvidia GPU erişimini etkinleştirme; Nvidia Container Toolkit gerektirir |

Kurulum adımları ve yapılandırma seçenekleri için [Docker kurulum kılavuzuna](https://docs.nodebyte.cn/getting-started/quick-start/) bakın.

#### Masaüstü uygulaması

macOS, Windows ve Linux için [yerel masaüstü uygulamasını indirin](https://github.com/cshdotcom/desktop).

[Belgeleri okuyun →](https://docs.nodebyte.cn/getting-started/)

### Ekosistem

- [Open Terminal](https://github.com/cshdotcom/open-terminal) / [Terminals (Enterprise)](https://github.com/cshdotcom/terminals): NodeByte’ı eksiksiz bir ajan çalışma ortamına dönüştüren yürütme katmanı; kullanıcıya özel çalışma alanları için kurumsal orkestrasyon sunar.
- [Knowledge Base Sync (oikb)](https://github.com/cshdotcom/oikb): Klasörleri, depoları, nesne depolama kovalarını ve vikileri artımlı eşitleme ile NodeByte bilgi tabanlarına yansıtın.
- [NodeByte Computer](https://github.com/cshdotcom/computer): Bilgisayarınız her tarayıcıda: dosyalar, düzenleyici, terminal, Git ve isteğe bağlı yapay zekâ ajanları kendi gerçek makinenizde çalışır.

Ayrıntılar için [ekosistem belgelerine](https://docs.nodebyte.cn/ecosystem/) bakın.

### Sorun giderme ve güncellemeler

Bağlantı sorunları için [sorun giderme kılavuzuna](https://docs.nodebyte.cn/troubleshooting/), kurulumunuzu güncellemek için [güncelleme kılavuzuna](https://docs.nodebyte.cn/getting-started/updating) bakın.

### Belgeler

Yapılandırma ve kullanım için [belgelere](https://docs.nodebyte.cn/), planlanan çalışmalar için [yol haritasına](https://docs.nodebyte.cn/roadmap/) bakın.

Docker Compose, Kubernetes ve diğer kurulumlar için [kurulum belgelerine](https://docs.nodebyte.cn/getting-started/) bakın.

### Destek

[Bir issue açın](https://github.com/cshdotcom/nodebyte-workspace/issues) veya [tartışma başlatın](https://github.com/cshdotcom/nodebyte-workspace/discussions).

Bizi [Reddit](https://www.reddit.com/r/NodeByte/), [X](https://x.com/NodeByte) ve [Discord](https://discord.gg/5rJgQTnV4s) üzerinde bulabilirsiniz.

### Güvenlik

Güvenlik açıklarını [GitHub Security Advisories](https://github.com/cshdotcom/nodebyte-workspace/security) üzerinden gizli olarak bildirin. Güvenlik bildirimleri yalnızca GitHub üzerinden kabul edilir.

### Yıldız geçmişi

<a href="https://star-history.com/#nodebyte-workspace/nodebyte-workspace&Date">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date&theme=dark" />
    <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date" />
    <img alt="Yıldız geçmişi grafiği" src="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date" />
  </picture>
</a>

#### Lisans

NodeByte markasının korunmasını gerektiren NodeByte License kapsamındaki kodu ve kendi özgün lisanslarına tabi önceki katkıları içerir. Koşullar ve geçmiş için [LICENSE](./LICENSE) ve [LICENSE_HISTORY](./LICENSE_HISTORY) dosyalarına bakın.

[Kurumsal](https://docs.nodebyte.cn/enterprise) · [Kariyer](https://careers.nodebyte.cn/) · [Sponsor olun](https://github.com/sponsors/nodebyte-workspace)

Geliştiren: [Timothy Jaeryang Baek](https://github.com/tjbck).
