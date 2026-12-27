"""最小 Chrome DevTools Protocol 客户端（不依赖 playwright / websockets）。

为什么自己写
------------
1) 服务端已经是一个 Python 进程，为了「截一张图、点一下」拉 playwright 进镜像
   要多几百 MB 的浏览器依赖，而且 playwright 自带一份 Chromium，和我们要连的
   那个浏览器不是同一个；
2) 我们只需要 CDP 的一小撮方法，WebSocket 帧的编解码不到 200 行就能写对；
3) 出问题时能一眼看到线上到底发了什么帧，而不是隔着一层库猜。

边界
----
- 只支持 ws://（CDP 默认就是明文本地端口，Chrome 不对远程开 wss）
- 只做客户端掩码、文本帧、分片重组、ping/pong；不做压缩扩展（Chrome 默认不协商）
- 一个连接内串行调用：CDP 的响应靠 id 匹配，这里用「发一条等一条」的简单模型，
  够用且不会串包
"""

from __future__ import annotations

import base64
import json
import os
import socket
import struct
import time
import urllib.parse
from dataclasses import dataclass


class CDPError(Exception):
    """连接或协议层错误。"""


class CDPCommandError(CDPError):
    """浏览器明确回了一个 error（比如选择器不存在）。"""

    def __init__(self, method: str, payload: dict):
        self.method = method
        self.payload = payload
        super().__init__(f'{method} 失败：{payload.get("message") or payload}')


def _mask(payload: bytes, key: bytes) -> bytes:
    return bytes(b ^ key[i % 4] for i, b in enumerate(payload))


@dataclass
class WebSocket:
    """够用的 WebSocket 客户端：握手 + 文本帧收发。"""

    host: str
    port: int
    path: str
    timeout: float = 30.0
    sock: socket.socket | None = None
    _buf: bytes = b''

    def connect(self) -> None:
        try:
            sock = socket.create_connection((self.host, self.port), timeout=self.timeout)
        except OSError as exc:
            raise CDPError(f'连不上 CDP 端点 {self.host}:{self.port}（{exc}）') from exc
        key = base64.b64encode(os.urandom(16)).decode()
        req = (
            f'GET {self.path} HTTP/1.1\r\n'
            f'Host: {self.host}:{self.port}\r\n'
            'Upgrade: websocket\r\n'
            'Connection: Upgrade\r\n'
            f'Sec-WebSocket-Key: {key}\r\n'
            'Sec-WebSocket-Version: 13\r\n'
            '\r\n'
        )
        sock.sendall(req.encode())

        # 读完握手响应头（可能和第一帧粘在一起，多出来的字节留在缓冲里）
        data = b''
        while b'\r\n\r\n' not in data:
            chunk = sock.recv(4096)
            if not chunk:
                raise CDPError('WebSocket 握手被对端关闭')
            data += chunk
        head, _, rest = data.partition(b'\r\n\r\n')
        status_line = head.split(b'\r\n', 1)[0].decode('latin-1')
        if '101' not in status_line:
            raise CDPError(f'WebSocket 握手失败：{status_line}')
        if b'sec-websocket-accept' not in head.lower():
            raise CDPError('WebSocket 握手缺少 Sec-WebSocket-Accept')
        self.sock = sock
        self._buf = rest

    # -- 帧编解码 ---------------------------------------------------
    def send_text(self, text: str) -> None:
        if self.sock is None:
            raise CDPError('尚未连接')
        payload = text.encode()
        header = bytearray([0x81])  # FIN + text
        mask_key = os.urandom(4)
        length = len(payload)
        if length < 126:
            header.append(0x80 | length)
        elif length < (1 << 16):
            header.append(0x80 | 126)
            header += struct.pack('!H', length)
        else:
            header.append(0x80 | 127)
            header += struct.pack('!Q', length)
        header += mask_key
        self.sock.sendall(bytes(header) + _mask(payload, mask_key))

    def _read_exact(self, n: int) -> bytes:
        if self.sock is None:
            raise CDPError('尚未连接')
        while len(self._buf) < n:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise CDPError('连接已关闭')
            self._buf += chunk
        out, self._buf = self._buf[:n], self._buf[n:]
        return out

    def recv_text(self) -> str:
        """读一条完整文本消息（自动跳过 ping，处理分片）。"""
        chunks: list[bytes] = []
        while True:
            b1, b2 = self._read_exact(2)
            fin = b1 & 0x80
            opcode = b1 & 0x0F
            masked = b2 & 0x80
            length = b2 & 0x7F
            if length == 126:
                length = struct.unpack('!H', self._read_exact(2))[0]
            elif length == 127:
                length = struct.unpack('!Q', self._read_exact(8))[0]
            key = self._read_exact(4) if masked else b''
            payload = self._read_exact(length) if length else b''
            if masked:
                payload = _mask(payload, key)

            if opcode == 0x9:  # ping -> pong
                self._send_control(0xA, payload)
                continue
            if opcode == 0xA:  # pong
                continue
            if opcode == 0x8:  # close
                raise CDPError('对端关闭连接')
            chunks.append(payload)
            if fin:
                return b''.join(chunks).decode('utf-8', 'replace')

    def _send_control(self, opcode: int, payload: bytes) -> None:
        if self.sock is None:
            return
        key = os.urandom(4)
        self.sock.sendall(bytes([0x80 | opcode, 0x80 | len(payload)]) + key + _mask(payload, key))

    def close(self) -> None:
        if self.sock is not None:
            try:
                self._send_control(0x8, b'')
            except OSError:
                pass
            try:
                self.sock.close()
            finally:
                self.sock = None


class CDP:
    """CDP 会话：发一条等一条。"""

    def __init__(self, ws_url: str, timeout: float = 30.0):
        parsed = urllib.parse.urlsplit(ws_url)
        if parsed.scheme not in ('ws', ''):
            raise CDPError('只支持 ws:// 端点')
        if not parsed.hostname:
            raise CDPError(f'无法解析 CDP 地址：{ws_url}')
        self._ws = WebSocket(
            host=parsed.hostname,
            port=parsed.port or 9222,
            path=(parsed.path or '/') + (('?' + parsed.query) if parsed.query else ''),
            timeout=timeout,
        )
        self._next_id = 0

    def connect(self) -> 'CDP':
        self._ws.connect()
        return self

    def close(self) -> None:
        self._ws.close()

    def __enter__(self) -> 'CDP':
        return self.connect()

    def __exit__(self, *exc) -> None:
        self.close()

    # -- 调用 ------------------------------------------------------
    def call(self, method: str, params: dict | None = None, timeout: float = 30.0) -> dict:
        self._next_id += 1
        msg_id = self._next_id
        self._ws.send_text(json.dumps({'id': msg_id, 'method': method, 'params': params or {}}))

        deadline = time.time() + timeout
        while time.time() < deadline:
            raw = self._ws.recv_text()
            try:
                data = json.loads(raw)
            except ValueError:
                continue
            # 事件（没有 id）直接丢弃：我们不用事件流
            if data.get('id') != msg_id:
                continue
            if 'error' in data:
                raise CDPCommandError(method, data['error'])
            return data.get('result') or {}
        raise CDPError(f'{method} 超时（{timeout}s）')

    # -- 常用封装 ---------------------------------------------------
    def navigate(self, url: str) -> dict:
        return self.call('Page.navigate', {'url': url})

    def screenshot(self, fmt: str = 'jpeg', quality: int = 70) -> bytes:
        result = self.call('Page.captureScreenshot', {'format': fmt, 'quality': quality})
        return base64.b64decode(result.get('data', ''))

    def evaluate(self, expression: str) -> object:
        result = self.call(
            'Runtime.evaluate',
            {'expression': expression, 'returnByValue': True, 'awaitPromise': True},
        )
        if result.get('exceptionDetails'):
            raise CDPCommandError('Runtime.evaluate', {'message': str(result['exceptionDetails'])})
        return (result.get('result') or {}).get('value')

    def click(self, x: float, y: float) -> None:
        for kind in ('mouseMoved', 'mousePressed', 'mouseReleased'):
            params = {'type': kind, 'x': x, 'y': y, 'button': 'left', 'clickCount': 1}
            self.call('Input.dispatchMouseEvent', params)

    def type_text(self, text: str) -> None:
        self.call('Input.insertText', {'text': text})

    def press_key(self, key: str) -> None:
        for kind in ('keyDown', 'keyUp'):
            self.call('Input.dispatchKeyEvent', {'type': kind, 'key': key})

    def scroll(self, dx: float, dy: float) -> None:
        self.call(
            'Input.dispatchMouseEvent',
            {'type': 'mouseWheel', 'x': 0, 'y': 0, 'deltaX': dx, 'deltaY': dy},
        )


def endpoint_from_devtools(host: str, port: int = 9222) -> str:
    """从 /json/version 拿 webSocketDebuggerUrl；拿不到就按约定拼一个。

    远端 CDP 常见部署是 `chrome --remote-debugging-port=9222`，此时
    `/json/version` 返回的 URL 里 host 可能是 127.0.0.1，跨容器时不可用，
    所以调用方通常直接用 `endpoint_for(host, port)`。
    """
    return f'ws://{host}:{port}/devtools/browser'


def endpoint_for(target_id: str, host: str, port: int = 9222) -> str:
    return f'ws://{host}:{port}/devtools/page/{target_id}'
