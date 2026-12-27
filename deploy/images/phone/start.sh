#!/bin/sh
# 云手机容器启动：先起 redroid，再起控制代理。
# 网络只接内部 bridge；ADB 只走容器内回环，不映射到宿主。
set -eu

: "${ANDROID_BP_ADB:=1}"

# binderfs 由宿主以 volume 形式挂进来；没有就明确报错，不假装启动成功
if [ ! -d /dev/binderfs ] && [ ! -e /dev/binder ]; then
  echo "缺少 binder/binderfs：宿主内核未开启 binder，redroid 无法运行" >&2
  echo "请在内核打开 CONFIG_ANDROID_BINDER_IPC 并在运行容器时挂载 binderfs" >&2
  exit 1
fi

# 用户数据卷：保留数据就是保留这个目录
mkdir -p /data
chown -R 1000:1000 /data || true

# redroid 的 init 在前台跑；代理在后台，两者同生命周期
/init &

adb start-server >/dev/null 2>&1 || true
sleep 2
adb connect 127.0.0.1:5555 >/dev/null 2>&1 || true

exec python3 /opt/nodebyte/agent.py
