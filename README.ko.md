<h2>NodeByte</h2>

<p>NodeByte는 <a href="https://docs.nodebyte.cn/"><strong>AI를 위한 집</strong></a>입니다. 확장하기 쉽고 사용하기 편리하며, 완전한 오프라인 실행을 지원하는 셀프 호스팅 플랫폼입니다. Ollama로 로컬 모델에 연결하거나, OpenAI 호환 API를 통해 로컬 및 클라우드 모델을 사용하거나, <a href="https://docs.nodebyte.cn/features/open-terminal/agents">Agent Client Protocol (ACP)</a>를 통해 에이전트를 추가하세요.</p>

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

[![NodeByte 데모](https://cdn.nodebyte.cn/nodebyte-workspace-demo.gif)](https://docs.nodebyte.cn/)

![GitHub stars](https://img.shields.io/github/stars/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub forks](https://img.shields.io/github/forks/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub watchers](https://img.shields.io/github/watchers/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub repo size](https://img.shields.io/github/repo-size/nodebyte-workspace/nodebyte-workspace)
![GitHub language count](https://img.shields.io/github/languages/count/nodebyte-workspace/nodebyte-workspace)
![GitHub top language](https://img.shields.io/github/languages/top/nodebyte-workspace/nodebyte-workspace)
![GitHub last commit](https://img.shields.io/github/last-commit/nodebyte-workspace/nodebyte-workspace?color=red)
[![Discord](https://img.shields.io/badge/Discord-Open_WebUI-blue?logo=discord&logoColor=white)](https://discord.gg/5rJgQTnV4s)
[![](https://img.shields.io/static/v1?label=Sponsor&message=Support&logo=GitHub&color=%23fe8e86)](https://github.com/sponsors/nodebyte-workspace)

[NodeByte 둘러보기 →](https://docs.nodebyte.cn/)

### 설치

#### Python

Python 3.12가 필요합니다.

```bash
pip install nodebyte-workspace
nodebyte-workspace serve
```

그런 다음 [http://localhost:8080](http://localhost:8080)을 여세요.

#### Docker

```bash
docker run -d -p 3000:8080 --add-host=host.docker.internal:host-gateway -v nodebyte-workspace:/app/backend/data --name nodebyte-workspace --restart always ghcr.io/cshdotcom/nodebyte-workspace:main
```

그런 다음 [http://localhost:3000](http://localhost:3000)을 여세요.

| 이미지 태그 | 구성                                                              |
| ----------- | ----------------------------------------------------------------- |
| `:main`     | 로컬 AI 의존성이 포함된 표준 이미지                               |
| `:slim`     | 임베딩, 문서 추출, 음성 처리에 외부 서비스를 사용하는 경량 이미지 |
| `:cuda`     | CUDA 가속을 지원하는 NodeByte                                   |
| `:ollama`   | Ollama가 포함된 NodeByte                                        |
| `:dev`      | 최신 개발 빌드                                                    |

필요에 따라 `docker run`의 이미지 이름 앞에 다음 옵션을 추가하세요.

| 옵션                                                 | 용도                                                                             |
| ---------------------------------------------------- | -------------------------------------------------------------------------------- |
| `-e OLLAMA_BASE_URL=http://your-ollama-server:11434` | 다른 서버의 Ollama에 연결                                                        |
| `-e OPENAI_API_KEY=your_secret_key`                  | OpenAI API 키 설정                                                               |
| `-e HF_HUB_OFFLINE=1`                                | 오프라인 사용을 위해 Hugging Face 모델 다운로드 비활성화                         |
| `--gpus all`                                         | `:cuda` 또는 `:ollama`에서 Nvidia GPU 사용 활성화. Nvidia Container Toolkit 필요 |

설치 방법과 설정 옵션은 [Docker 설치 가이드](https://docs.nodebyte.cn/getting-started/quick-start/)를 참고하세요.

#### 데스크톱 앱

macOS, Windows, Linux용 [네이티브 데스크톱 앱을 다운로드하세요](https://github.com/cshdotcom/desktop).

[문서 읽기 →](https://docs.nodebyte.cn/getting-started/)

### 생태계

- [Open Terminal](https://github.com/cshdotcom/open-terminal) / [Terminals (Enterprise)](https://github.com/cshdotcom/terminals): NodeByte를 완전한 에이전트 실행 환경으로 만드는 실행 계층으로, 사용자별 작업 공간을 위한 엔터프라이즈 오케스트레이션을 제공합니다.
- [Knowledge Base Sync (oikb)](https://github.com/cshdotcom/oikb): 폴더, 저장소, 버킷, 위키를 증분 동기화하여 NodeByte 지식 베이스에 반영합니다.
- [NodeByte Computer](https://github.com/cshdotcom/computer): 어떤 브라우저에서든 내 컴퓨터를 사용하세요. 파일, 편집기, 터미널, Git, 선택적으로 사용하는 AI 에이전트가 실제 내 컴퓨터에서 실행됩니다.

자세한 내용은 [생태계 문서](https://docs.nodebyte.cn/ecosystem/)를 참고하세요.

### 문제 해결 및 업데이트

연결 문제는 [문제 해결 가이드](https://docs.nodebyte.cn/troubleshooting/)를, 설치 업데이트는 [업데이트 가이드](https://docs.nodebyte.cn/getting-started/updating)를 참고하세요.

### 문서

설정과 사용법은 [문서](https://docs.nodebyte.cn/)를, 예정된 작업은 [로드맵](https://docs.nodebyte.cn/roadmap/)을 참고하세요.

Docker Compose, Kubernetes 및 기타 설치 방법은 [설치 문서](https://docs.nodebyte.cn/getting-started/)를 참고하세요.

### 지원

[이슈를 등록](https://github.com/cshdotcom/nodebyte-workspace/issues)하거나 [토론을 시작](https://github.com/cshdotcom/nodebyte-workspace/discussions)하세요.

[Reddit](https://www.reddit.com/r/NodeByte/), [X](https://x.com/NodeByte), [Discord](https://discord.gg/5rJgQTnV4s)에서도 만나보세요.

### 보안

취약점은 [GitHub Security Advisories](https://github.com/cshdotcom/nodebyte-workspace/security)를 통해 비공개로 제보해 주세요. 보안 제보는 GitHub를 통해서만 접수합니다.

### 스타 기록

<a href="https://star-history.com/#nodebyte-workspace/nodebyte-workspace&Date">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date&theme=dark" />
    <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date" />
    <img alt="스타 기록 차트" src="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date" />
  </picture>
</a>

#### 라이선스

NodeByte 브랜드 유지를 요구하는 NodeByte License가 적용된 코드와, 각각 원래 라이선스가 적용되는 이전 기여분을 포함합니다. 조건과 이력은 [LICENSE](./LICENSE)와 [LICENSE_HISTORY](./LICENSE_HISTORY)를 참고하세요.

[엔터프라이즈](https://docs.nodebyte.cn/enterprise) · [채용](https://careers.nodebyte.cn/) · [후원](https://github.com/sponsors/nodebyte-workspace)

제작: [Timothy Jaeryang Baek](https://github.com/tjbck).
