<h2>NodeByte</h2>

<p>NodeByte هو <a href="https://docs.nodebyte.cn/"><strong>بيت للذكاء الاصطناعي</strong></a>: منصة قابلة للتوسعة وسهلة الاستخدام تستضيفها بنفسك، ومصممة للعمل بالكامل دون اتصال بالإنترنت. اربط النماذج المحلية عبر Ollama، أو استخدم واجهات API المتوافقة مع OpenAI للنماذج المحلية والسحابية، أو أضف الوكلاء عبر <a href="https://docs.nodebyte.cn/features/open-terminal/agents">Agent Client Protocol (ACP)</a>.</p>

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

[![عرض توضيحي لـ NodeByte](https://cdn.nodebyte.cn/nodebyte-workspace-demo.gif)](https://docs.nodebyte.cn/)

![GitHub stars](https://img.shields.io/github/stars/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub forks](https://img.shields.io/github/forks/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub watchers](https://img.shields.io/github/watchers/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub repo size](https://img.shields.io/github/repo-size/nodebyte-workspace/nodebyte-workspace)
![GitHub language count](https://img.shields.io/github/languages/count/nodebyte-workspace/nodebyte-workspace)
![GitHub top language](https://img.shields.io/github/languages/top/nodebyte-workspace/nodebyte-workspace)
![GitHub last commit](https://img.shields.io/github/last-commit/nodebyte-workspace/nodebyte-workspace?color=red)
[![Discord](https://img.shields.io/badge/Discord-Open_WebUI-blue?logo=discord&logoColor=white)](https://discord.gg/5rJgQTnV4s)
[![](https://img.shields.io/static/v1?label=Sponsor&message=Support&logo=GitHub&color=%23fe8e86)](https://github.com/sponsors/nodebyte-workspace)

[استكشف NodeByte →](https://docs.nodebyte.cn/)

### التثبيت

#### Python

يتطلب Python 3.12.

```bash
pip install nodebyte-workspace
nodebyte-workspace serve
```

ثم افتح [http://localhost:8080](http://localhost:8080).

#### Docker

```bash
docker run -d -p 3000:8080 --add-host=host.docker.internal:host-gateway -v nodebyte-workspace:/app/backend/data --name nodebyte-workspace --restart always ghcr.io/cshdotcom/nodebyte-workspace:main
```

ثم افتح [http://localhost:3000](http://localhost:3000).

| وسم الصورة | المحتوى                                                                  |
| ---------- | ------------------------------------------------------------------------ |
| `:main`    | صورة قياسية تتضمن اعتماديات الذكاء الاصطناعي المحلي                      |
| `:slim`    | صورة خفيفة تستخدم خدمات خارجية للتضمينات واستخراج محتوى المستندات والصوت |
| `:cuda`    | NodeByte مع تسريع CUDA                                                 |
| `:ollama`  | NodeByte مرفقًا معه Ollama                                             |
| `:dev`     | أحدث نسخة تطوير                                                          |

أضف هذه الخيارات إلى `docker run` قبل اسم الصورة حسب الحاجة:

| الخيار                                               | الغرض                                                                                                 |
| ---------------------------------------------------- | ----------------------------------------------------------------------------------------------------- |
| `-e OLLAMA_BASE_URL=http://your-ollama-server:11434` | الاتصال بـ Ollama على خادم آخر                                                                        |
| `-e OPENAI_API_KEY=your_secret_key`                  | تعيين مفتاح API الخاص بك لدى OpenAI                                                                   |
| `-e HF_HUB_OFFLINE=1`                                | تعطيل تنزيل نماذج Hugging Face للاستخدام دون اتصال                                                    |
| `--gpus all`                                         | تمكين الوصول إلى وحدة معالجة الرسوميات Nvidia مع `:cuda` أو `:ollama`؛ يتطلب Nvidia Container Toolkit |

راجع [دليل التثبيت باستخدام Docker](https://docs.nodebyte.cn/getting-started/quick-start/) للاطلاع على خطوات الإعداد وخيارات الضبط.

#### تطبيق سطح المكتب

[نزّل تطبيق سطح المكتب الأصلي](https://github.com/cshdotcom/desktop) لأنظمة macOS وWindows وLinux.

[اقرأ الوثائق →](https://docs.nodebyte.cn/getting-started/)

### المنظومة

- [Open Terminal](https://github.com/cshdotcom/open-terminal) / [Terminals (Enterprise)](https://github.com/cshdotcom/terminals): طبقة التنفيذ التي تجعل NodeByte بيئة متكاملة للوكلاء، مع تنسيق مؤسسي لمساحات عمل منفصلة لكل مستخدم.
- [Knowledge Base Sync (oikb)](https://github.com/cshdotcom/oikb): اعكس المجلدات والمستودعات وحاويات التخزين ومواقع الويكي في قواعد معرفة NodeByte باستخدام المزامنة التزايدية.
- [NodeByte Computer](https://github.com/cshdotcom/computer): حاسوبك في أي متصفح: الملفات والمحرر والطرفية وGit ووكلاء الذكاء الاصطناعي الاختياريون، جميعها تعمل على جهازك الفعلي.

راجع [وثائق المنظومة](https://docs.nodebyte.cn/ecosystem/) لمزيد من التفاصيل.

### استكشاف الأخطاء والتحديثات

راجع [دليل استكشاف الأخطاء](https://docs.nodebyte.cn/troubleshooting/) لحل مشكلات الاتصال، و[دليل التحديث](https://docs.nodebyte.cn/getting-started/updating) لتحديث تثبيتك.

### الوثائق

راجع [الوثائق](https://docs.nodebyte.cn/) للإعداد والاستخدام، و[خارطة الطريق](https://docs.nodebyte.cn/roadmap/) للاطلاع على الأعمال المخطط لها.

لإعداد Docker Compose أو Kubernetes أو غيرهما، راجع [وثائق التثبيت](https://docs.nodebyte.cn/getting-started/).

### الدعم

[افتح بلاغًا](https://github.com/cshdotcom/nodebyte-workspace/issues) أو [ابدأ نقاشًا](https://github.com/cshdotcom/nodebyte-workspace/discussions).

تجدنا على [Reddit](https://www.reddit.com/r/NodeByte/) و[X](https://x.com/NodeByte) و[Discord](https://discord.gg/5rJgQTnV4s).

### الأمان

أبلغ عن الثغرات بسرية عبر [GitHub Security Advisories](https://github.com/cshdotcom/nodebyte-workspace/security). تُقبل البلاغات الأمنية عبر GitHub فقط.

### سجل النجوم

<a href="https://star-history.com/#nodebyte-workspace/nodebyte-workspace&Date">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date&theme=dark" />
    <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date" />
    <img alt="مخطط سجل النجوم" src="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date" />
  </picture>
</a>

#### الترخيص

يتضمن كودًا يخضع لترخيص NodeByte License الذي يشترط الحفاظ على هوية NodeByte التجارية، ومساهمات سابقة تخضع لتراخيصها الأصلية. راجع [LICENSE](./LICENSE) و[LICENSE_HISTORY](./LICENSE_HISTORY) للاطلاع على الشروط والسجل.

[المؤسسات](https://docs.nodebyte.cn/enterprise) · [الوظائف](https://careers.nodebyte.cn/) · [الرعاية](https://github.com/sponsors/nodebyte-workspace)

أنشأه [Timothy Jaeryang Baek](https://github.com/tjbck).
