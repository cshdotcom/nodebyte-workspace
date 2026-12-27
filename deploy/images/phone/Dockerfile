# NodeByte 云手机镜像（redroid）
#
# 注意：redroid 需要宿主内核开启 binder 与 ashmem，普通内核起不来。
# 容器必须 privileged，并单独挂 binderfs；这不是安全妥协，是 Android
# 运行时本身的硬要求。网络只接内部 bridge，出口经服务端代理。
FROM redroid/redroid:13.0.0_64only-latest

LABEL org.opencontainers.image.title="NodeByte Cloud Phone"

ENV ANDROID_BP_DEBUGGABLE=1 \
    ANDROID_BP_WIFI=1 \
    ANDROID_BP_ADB=1 \
    ANDROID_BP_FAKE_WIFI=1

# 云手机控制代理：对内暴露 ADB-over-WS 与控制通道，不直接暴露宿主 adb
COPY --chmod=755 agent.py /opt/nodebyte/agent.py
COPY --chmod=755 start.sh /opt/nodebyte/start.sh

EXPOSE 5555 8080
ENTRYPOINT ["/opt/nodebyte/start.sh"]
