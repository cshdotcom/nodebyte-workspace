# NodeByte 远程图形工作区镜像
#
# 基座：Selkies（Kasm 的 WebRTC/WebSocket 桌面容器），但我们只用它的
# WebSocket 单端口模式——UDP/QUIC 全部关闭，保证能穿 Cloudflare Tunnel。
#
# 构建：docker build -t ghcr.io/cshdotcom/nodebyte-sandbox:latest .
# 该镜像由 CI 的 images 矩阵自动构建（见 .github/workflows/build.yml）
FROM ghcr.io/selkies-project/selkies:latest

LABEL org.opencontainers.image.title="NodeByte Sandbox Desktop"
LABEL org.opencontainers.image.description="XFCE + Selkies 单端口 WebSocket 远程桌面"

ENV DEBIAN_FRONTEND=noninteractive \
    DISPLAY=:1 \
    SCREEN_WIDTH=1600 \
    SCREEN_HEIGHT=900 \
    SCREEN_DEPTH=24 \
    # 只走 WebSocket，禁止 UDP/WebRTC
    SELKIES_ENCODER=x264enc \
    SELKIES_MODE=websockets \
    SELKIES_ENABLE_DUAL_MODE=false \
    SELKIES_ENABLE_RESIZE=true \
    SELKIES_AUDIO_ENABLED=true \
    SELKIES_PORT=8080

USER root

RUN apt-get update && apt-get install -y --no-install-recommends \
        xfce4 xfce4-terminal thunar dbus-x11 \
        pulseaudio pulseaudio-utils \
        fonts-noto-cjk fonts-noto-color-emoji \
        tini curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# 工作区目录：用户的文件都在这里，挂载卷覆盖它
RUN mkdir -p /workspace /home/ubuntu/.config && chown -R 1000:1000 /workspace

COPY --chmod=755 entrypoint.sh /usr/local/bin/entrypoint.sh

EXPOSE 8080
USER 1000
ENTRYPOINT ["/usr/bin/tini", "--", "/usr/local/bin/entrypoint.sh"]
