#!/bin/sh
# 启动顺序很重要：Xvfb → 桌面 → 音频 → Selkies(WS)
set -eu

: "${SCREEN_WIDTH:=1600}"
: "${SCREEN_HEIGHT:=900}"

# 已有 X 在跑就复用，避免重启容器时端口冲突
if ! xdpyinfo -display "${DISPLAY}" >/dev/null 2>&1; then
  Xvfb "${DISPLAY}" -screen 0 "${SCREEN_WIDTH}x${SCREEN_HEIGHT}x24" -nolisten tcp &
  sleep 1
fi

if ! pgrep -x xfwm4 >/dev/null 2>&1; then
  dbus-launch --exit-with-session startxfce4 &
fi

if ! pgrep -x pulseaudio >/dev/null 2>&1; then
  pulseaudio --start --exit-idle-time=-1 || true
fi

exec /usr/bin/selkies
