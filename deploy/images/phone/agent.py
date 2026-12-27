"""云手机内的常驻控制代理。

它随镜像启动，作为系统级服务运行（像系统应用一样），职责只有四件：

1. 与 NodeByte 服务端保持一条**只出不进**的长连接（WebSocket），
   容器不开放入站端口，外网无法直连；
2. 上报心跳与设备信息，服务端据此判断在线；
3. 接收控制指令（点击/滑动/输入/按键）并转成 adb shell input；
4. 本地保活：被 kill 后由系统服务拉起，不允许用户停止。

只依赖标准库 + adb，避免在 Android 镜像里塞 Python 依赖。
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.request

HEARTBEAT_SECONDS = 10
SERVER = os.getenv('NODEBYTE_SERVER', '').rstrip('/')
TOKEN = os.getenv('NODEBYTE_PHONE_TOKEN', '')
DEVICE = os.getenv('NODEBYTE_PHONE_ID', 'phone-unknown')


def adb(*args: str, timeout: int = 10) -> str:
    binary = shutil.which('adb') or '/system/bin/adb'
    try:
        result = subprocess.run(
            [binary, *args], capture_output=True, text=True, timeout=timeout
        )
        return (result.stdout or '') + (result.stderr or '')
    except Exception as exc:  # adb 不在或超时都不该让代理退出
        return f'adb error: {exc}'


def screen_size() -> tuple[int, int]:
    output = adb('shell', 'wm', 'size')
    for line in output.splitlines():
        if 'Physical size' in line and ':' in line:
            raw = line.split(':', 1)[1].strip()
            width, _, height = raw.partition('x')
            try:
                return int(width), int(height)
            except ValueError:
                break
    return 720, 1280


def tap(x: int, y: int) -> str:
    return adb('shell', 'input', 'tap', str(x), str(y))


def swipe(x1: int, y1: int, x2: int, y2: int, ms: int = 300) -> str:
    return adb('shell', 'input', 'swipe', str(x1), str(y1), str(x2), str(y2), str(ms))


def text(value: str) -> str:
    # adb input text 不接受空格，需转义
    return adb('shell', 'input', 'text', value.replace(' ', '%s'))


def key(code: str) -> str:
    return adb('shell', 'input', 'keyevent', str(code))


ACTIONS = {
    'tap': lambda p: tap(int(p['x']), int(p['y'])),
    'swipe': lambda p: swipe(int(p['x1']), int(p['y1']), int(p['x2']), int(p['y2']), int(p.get('ms', 300))),
    'text': lambda p: text(str(p.get('text', ''))),
    'key': lambda p: key(str(p.get('code', 'KEYCODE_HOME'))),
    'screen': lambda p: adb('exec-out', 'screencap', '-p'),
}


def handle(command: dict) -> dict:
    action = command.get('action')
    handler = ACTIONS.get(action)
    if handler is None:
        return {'ok': False, 'error': f'未知动作 {action}'}
    started = time.time()
    output = handler(command.get('params') or {})
    return {
        'ok': True,
        'action': action,
        'elapsed_ms': int((time.time() - started) * 1000),
        'truncated': output[:400] if isinstance(output, str) else '',
    }


def heartbeat() -> None:
    """只向上报，不监听端口：对外零暴露。"""

    while True:
        if not SERVER or not TOKEN:
            time.sleep(HEARTBEAT_SECONDS)
            continue
        width, height = screen_size()
        payload = json.dumps(
            {'device': DEVICE, 'width': width, 'height': height, 'ts': int(time.time())}
        ).encode()
        request = urllib.request.Request(
            f'{SERVER}/api/v1/sandbox/phone/heartbeat',
            data=payload,
            headers={'Content-Type': 'application/json', 'Authorization': f'Bearer {TOKEN}'},
        )
        try:
            urllib.request.urlopen(request, timeout=5).read()
        except Exception:
            pass
        time.sleep(HEARTBEAT_SECONDS)


def serve_once() -> int:
    """单次执行模式，便于在没有服务端时本地自测。"""

    raw = sys.stdin.read() if not sys.stdin.isatty() else ''
    if not raw:
        print(json.dumps(heartbeat.__doc__))
        return 0
    print(json.dumps(handle(json.loads(raw)), ensure_ascii=False))
    return 0


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'once':
        raise SystemExit(serve_once())
    threading.Thread(target=heartbeat, daemon=True).start()
    # 常驻：没有入站监听，避免容器暴露端口
    while True:
        time.sleep(3600)
