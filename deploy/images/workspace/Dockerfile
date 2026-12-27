# NodeByte 远程图形工作区镜像（云电脑基座）
#
# 基座：Selkies 官方 desktop 镜像，但只用它的 WebSocket 单端口模式 ——
# UDP / WebRTC / QUIC 全部关掉，保证能穿 Cloudflare Tunnel 与普通反代。
#
# 为什么钉版本而不是用 latest：
#   1) 上游镜像 tag 会变，latest 曾经直接 404（一路一查才发现要带发行号）；
#   2) 云电脑是用户日常在用的东西，不能某天拉镜像就换了一整套桌面环境。
# 升级流程：改 SELKIES_TAG -> 本地起一台 -> 验输入法/音频/剪贴板 -> 再推 tag。
#
# 构建：docker build -t ghcr.io/cshdotcom/nodebyte-sandbox:latest .
# 由 CI 的 images 矩阵自动构建（见 .github/workflows/build.yml）

ARG SELKIES_TAG=2.3.1-debiantrixie
FROM ghcr.io/selkies-project/selkies/desktop:${SELKIES_TAG}

LABEL org.opencontainers.image.title="NodeByte Sandbox Desktop"
LABEL org.opencontainers.image.description="XFCE + Selkies 单端口 WebSocket 远程桌面"

USER root

ENV DEBIAN_FRONTEND=noninteractive \
    LANG=C.UTF-8 \
    LANGUAGE=C.UTF-8 \
    DISPLAY=:1 \
    SCREEN_WIDTH=1600 \
    SCREEN_HEIGHT=900 \
    SCREEN_DEPTH=24 \
    # 只走 WebSocket，禁止 UDP/WebRTC；两套命名都写上，兼容基座不同大版本
    SELKIES_MODE=websockets \
    SELKIES_ENABLE_DUAL_MODE=false \
    SELKIES_ENABLE_WEBRTC=false \
    SELKIES_ENABLE_RESIZE=true \
    SELKIES_AUDIO_ENABLED=true \
    SELKIES_PORT=8080

# 只补「中文能看、能打、能听」需要的东西，桌面本体交由基座镜像自己启动：
# 覆盖 ENTRYPOINT 去手搓 Xvfb/selkies 的启动顺序，等于跟上游内部实现赛跑，
# 每次基座升级都可能坏，这里刻意不这么做。
RUN apt-get update && apt-get install -y --no-install-recommends \
        fonts-noto-cjk \
        fonts-noto-color-emoji \
        fonts-wqy-zenhei \
        xfce4-terminal \
        thunar \
        dbus-x11 \
        pulseaudio-utils \
        ca-certificates \
        curl \
    && fc-cache -f \
    && rm -rf /var/lib/apt/lists/*

# 工作区目录：用户文件落这里，运行时由沙箱编排器挂独立卷覆盖
RUN mkdir -p /workspace \
    && chown -R 1000:1000 /workspace \
    && ln -sfn /workspace /home/ubuntu/workspace || true

# 备用启动脚本：只有基座镜像不再自带启动逻辑时才用它
# （docker run --entrypoint /opt/nodebyte/entrypoint.sh ...）
COPY --chmod=755 entrypoint.sh /opt/nodebyte/entrypoint.sh

EXPOSE 8080

# 刻意不写 USER/ENTRYPOINT：基座镜像自己知道怎么起桌面与 selkies。
USER 1000
