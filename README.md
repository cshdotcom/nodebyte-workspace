# NodeByte Workspace

自托管 AI 工作台：对话、知识库、工具编排、远程工作区于一体，桌面与手机同一套界面。

> 内部代号 `nodebyte-workspace`，当前版本 `0.14.3-nodebyte.1`。
> 许可见 [LICENSE](./LICENSE)，第三方与历史声明见 [LICENSE_NOTICE](./LICENSE_NOTICE)、[LICENSE_HISTORY](./LICENSE_HISTORY)。

## 能力

- **对话**：多模型并行、流式输出、会话分支、文件与图片理解
- **知识库**：文档入库、向量检索、外部知识库连接器（qdrant / milvus / pgvector / OpenAI 兼容）
- **工具与 MCP**：函数热插拔、MCP 连接器、工具结果可直接落盘到工作区
- **工作区**：服务器与本机文件浏览、远程主机接入（SSH / 本地终端）
- **自动化**：定时任务、事件触发、Webhook
- **多端**：响应式 Web + PWA，可安装到手机主屏

## 快速开始

```bash
cd deploy
cp .env.example .env
docker compose up -d
```

默认拉起 `db`（pgvector）、`redis`、`webui`、`caddy` 四件；额外能力按需加 profile：

```bash
docker compose --profile search --profile docs up -d
```

| profile | 作用 |
|---|---|
| `search` | SearXNG 联网检索 |
| `docs` | Tika 文档解析 |

## 更新

**容器更新**

```bash
docker compose pull && docker compose up -d
```

镜像由本仓库 CI 构建并推送到 `ghcr.io/cshdotcom/nodebyte-workspace`，跟随本仓库 tag 发布，不追踪上游。

**应用内 OTA**

- `GET /api/ota/check` — 返回当前版本、最新版本、是否有更新
- `POST /api/ota/apply` — 仅管理员，返回升级指令

版本源为本仓库 Releases，可用 `OTA_REPO` 覆盖。

## 目录

```
backend/nodebyte/      # FastAPI 后端
src/                   # SvelteKit 前端
deploy/                # 编排：compose / Caddyfile / 环境变量
.github/workflows/     # CI：前端构建、后端检查、镜像、发布
```
