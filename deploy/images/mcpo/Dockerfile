# NodeByte MCP 网关镜像（mcpo）
#
# 作用：把一堆 stdio 型的 MCP 服务器包成 OpenAI 兼容的 HTTP 接口，
# 让服务端（以及任何懂 OpenAPI 的客户端）用普通 HTTP 就能调工具。
# 服务端侧的 mcp_gateway（大结果落盘、能力开关）就是接在它后面的。
#
# 为什么自己构建而不是直接用上游镜像：镜像名带着上游品牌，且我们只需要
# 「一个 pin 住版本的 python + 一个 pip 包」，没必要继承别人的 ENTRYPOINT。
#
# 构建：docker build -t ghcr.io/cshdotcom/nodebyte-mcpo:latest .
FROM python:3.12-slim

LABEL org.opencontainers.image.title="NodeByte MCP Gateway"
LABEL org.opencontainers.image.description="mcpo：把 stdio MCP 服务器暴露成 OpenAPI/HTTP"

ARG MCPO_VERSION=0.0.23

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# nodejs 是给 npx 型 MCP 服务器用的（社区里一大半 MCP 是 node 包）
RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates \
        curl \
        nodejs \
        npm \
    && rm -rf /var/lib/apt/lists/*

RUN pip install "mcpo==${MCPO_VERSION}"

# 非 root 运行：工具服务器会执行外部命令，降权是底线
RUN useradd --create-home --uid 10001 mcpo \
    && mkdir -p /app \
    && chown -R 10001:10001 /app
USER 10001
WORKDIR /app

EXPOSE 8000

# 配置由编排器挂进来：/app/config.json
ENTRYPOINT ["mcpo"]
CMD ["--config", "/app/config.json", "--port", "8000", "--host", "0.0.0.0"]
