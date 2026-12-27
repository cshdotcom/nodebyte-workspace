<h2>NodeByte</h2>

<p>NodeByte là <a href="https://docs.nodebyte.cn/"><strong>ngôi nhà dành cho AI</strong></a>: một nền tảng tự lưu trữ, dễ mở rộng, dễ sử dụng và được thiết kế để hoạt động hoàn toàn ngoại tuyến. Kết nối mô hình cục bộ qua Ollama, dùng API tương thích với OpenAI cho các mô hình cục bộ và trên đám mây, hoặc thêm tác tử qua <a href="https://docs.nodebyte.cn/features/open-terminal/agents">Agent Client Protocol (ACP)</a>.</p>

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

[![Bản trình diễn NodeByte](https://cdn.nodebyte.cn/nodebyte-workspace-demo.gif)](https://docs.nodebyte.cn/)

![GitHub stars](https://img.shields.io/github/stars/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub forks](https://img.shields.io/github/forks/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub watchers](https://img.shields.io/github/watchers/nodebyte-workspace/nodebyte-workspace?style=social)
![GitHub repo size](https://img.shields.io/github/repo-size/nodebyte-workspace/nodebyte-workspace)
![GitHub language count](https://img.shields.io/github/languages/count/nodebyte-workspace/nodebyte-workspace)
![GitHub top language](https://img.shields.io/github/languages/top/nodebyte-workspace/nodebyte-workspace)
![GitHub last commit](https://img.shields.io/github/last-commit/nodebyte-workspace/nodebyte-workspace?color=red)
[![Discord](https://img.shields.io/badge/Discord-Open_WebUI-blue?logo=discord&logoColor=white)](https://discord.gg/5rJgQTnV4s)
[![](https://img.shields.io/static/v1?label=Sponsor&message=Support&logo=GitHub&color=%23fe8e86)](https://github.com/sponsors/nodebyte-workspace)

[Khám phá NodeByte →](https://docs.nodebyte.cn/)

### Cài đặt

#### Python

Yêu cầu Python 3.12.

```bash
pip install nodebyte-workspace
nodebyte-workspace serve
```

Sau đó mở [http://localhost:8080](http://localhost:8080).

#### Docker

```bash
docker run -d -p 3000:8080 --add-host=host.docker.internal:host-gateway -v nodebyte-workspace:/app/backend/data --name nodebyte-workspace --restart always ghcr.io/cshdotcom/nodebyte-workspace:main
```

Sau đó mở [http://localhost:3000](http://localhost:3000).

| Thẻ image | Nội dung                                                                             |
| --------- | ------------------------------------------------------------------------------------ |
| `:main`   | Image tiêu chuẩn với các thư viện phụ thuộc cho AI cục bộ                            |
| `:slim`   | Image gọn nhẹ dùng dịch vụ bên ngoài cho embedding, trích xuất tài liệu và giọng nói |
| `:cuda`   | NodeByte với tăng tốc CUDA                                                         |
| `:ollama` | NodeByte tích hợp sẵn Ollama                                                       |
| `:dev`    | Bản dựng phát triển mới nhất                                                         |

Thêm các tùy chọn sau vào `docker run` trước tên image khi cần:

| Tùy chọn                                             | Mục đích                                                                                   |
| ---------------------------------------------------- | ------------------------------------------------------------------------------------------ |
| `-e OLLAMA_BASE_URL=http://your-ollama-server:11434` | Kết nối đến Ollama trên máy chủ khác                                                       |
| `-e OPENAI_API_KEY=your_secret_key`                  | Thiết lập khóa API OpenAI                                                                  |
| `-e HF_HUB_OFFLINE=1`                                | Tắt tải mô hình Hugging Face để sử dụng ngoại tuyến                                        |
| `--gpus all`                                         | Bật quyền truy cập GPU Nvidia cho `:cuda` hoặc `:ollama`; yêu cầu Nvidia Container Toolkit |

Xem [hướng dẫn cài đặt Docker](https://docs.nodebyte.cn/getting-started/quick-start/) để biết các bước thiết lập và tùy chọn cấu hình.

#### Ứng dụng máy tính

[Tải ứng dụng máy tính gốc](https://github.com/cshdotcom/desktop) cho macOS, Windows và Linux.

[Đọc tài liệu →](https://docs.nodebyte.cn/getting-started/)

### Hệ sinh thái

- [Open Terminal](https://github.com/cshdotcom/open-terminal) / [Terminals (Enterprise)](https://github.com/cshdotcom/terminals): Lớp thực thi biến NodeByte thành môi trường tác tử hoàn chỉnh, với khả năng điều phối cấp doanh nghiệp cho không gian làm việc riêng của từng người dùng.
- [Knowledge Base Sync (oikb)](https://github.com/cshdotcom/oikb): Đồng bộ các thư mục, kho mã, bucket và wiki vào cơ sở tri thức NodeByte theo kiểu gia tăng.
- [NodeByte Computer](https://github.com/cshdotcom/computer): Máy tính của bạn trong bất kỳ trình duyệt nào: tệp, trình soạn thảo, terminal, Git và các tác tử AI tùy chọn đều chạy trên máy thật của bạn.

Xem [tài liệu hệ sinh thái](https://docs.nodebyte.cn/ecosystem/) để biết chi tiết.

### Khắc phục sự cố và cập nhật

Xem [hướng dẫn khắc phục sự cố](https://docs.nodebyte.cn/troubleshooting/) khi gặp vấn đề kết nối và [hướng dẫn cập nhật](https://docs.nodebyte.cn/getting-started/updating) để cập nhật bản cài đặt.

### Tài liệu

Xem [tài liệu](https://docs.nodebyte.cn/) để biết cách cấu hình và sử dụng, cùng [lộ trình](https://docs.nodebyte.cn/roadmap/) cho các công việc dự kiến.

Với Docker Compose, Kubernetes và các cách thiết lập khác, xem [tài liệu cài đặt](https://docs.nodebyte.cn/getting-started/).

### Hỗ trợ

[Tạo issue](https://github.com/cshdotcom/nodebyte-workspace/issues) hoặc [bắt đầu thảo luận](https://github.com/cshdotcom/nodebyte-workspace/discussions).

Tìm chúng tôi trên [Reddit](https://www.reddit.com/r/NodeByte/), [X](https://x.com/NodeByte) và [Discord](https://discord.gg/5rJgQTnV4s).

### Bảo mật

Báo cáo lỗ hổng một cách riêng tư qua [GitHub Security Advisories](https://github.com/cshdotcom/nodebyte-workspace/security). Báo cáo bảo mật chỉ được tiếp nhận qua GitHub.

### Lịch sử sao

<a href="https://star-history.com/#nodebyte-workspace/nodebyte-workspace&Date">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date&theme=dark" />
    <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date" />
    <img alt="Biểu đồ lịch sử sao" src="https://api.star-history.com/svg?repos=nodebyte-workspace/nodebyte-workspace&type=Date" />
  </picture>
</a>

#### Giấy phép

Bao gồm mã theo NodeByte License, yêu cầu giữ nguyên thương hiệu NodeByte, và các đóng góp trước đây theo giấy phép gốc tương ứng. Xem [LICENSE](./LICENSE) và [LICENSE_HISTORY](./LICENSE_HISTORY) để biết điều khoản và lịch sử.

[Doanh nghiệp](https://docs.nodebyte.cn/enterprise) · [Tuyển dụng](https://careers.nodebyte.cn/) · [Tài trợ](https://github.com/sponsors/nodebyte-workspace)

Được tạo bởi [Timothy Jaeryang Baek](https://github.com/tjbck).
