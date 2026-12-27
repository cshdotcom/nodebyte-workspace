#!/usr/bin/env python3
"""
NodeByte 客户端桥（bridge）。

用途
----
在「用户自己的电脑 / 手机」上跑一个很小的本地程序，它做的事只有三件：

1. 问你要服务端地址、账号、密码；
2. 用账号密码向服务端换一个登录令牌（数据全部在服务端，本地不存任何业务数据）；
3. 在本机 127.0.0.1 上开一个端口，把浏览器的请求原样转给服务端，并把令牌以
   Cookie 形式塞回浏览器 —— 于是你打开 http://127.0.0.1:PORT 看到的就是
   服务端那一整套页面，且已经登录，不用手输密码。

为什么不是「自带界面」
----------------------
自带界面就要把前端打包进客户端，改一次界面要发一次客户端。这里刻意做成
「桥」：页面永远来自服务端，客户端只负责认证与转发，升级服务端即升级客户端。

为什么 WebSocket 也要转发
-------------------------
实时画面（Selkies）、对话流式输出、通知都走 WebSocket。桥在握手时把连接交给
原始 socket 双向对拷，因此不需要额外依赖、也不需要 UDP。

只依赖标准库，Python 3.10+。

用法
----
    python3 bridge.py                 # 交互式：问地址/账号/密码，然后开桥
    python3 bridge.py --server https://ws.example.com --email a@b.c
    python3 bridge.py --port 8790 --no-browser
    python3 bridge.py --logout        # 清掉本地保存的令牌

本地只保存「服务端地址 + 账号 + 令牌」，存在 ~/.nodebyte/bridge.json（权限 600）。
"""

from __future__ import annotations

import argparse
import http.server
import json
import os
import socket
import ssl
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path

CONFIG_PATH = Path(os.environ.get('NODEBYTE_BRIDGE_CONFIG', Path.home() / '.nodebyte' / 'bridge.json'))
HOP_HEADERS = {
    'connection',
    'keep-alive',
    'proxy-authenticate',
    'proxy-authorization',
    'te',
    'trailers',
    'transfer-encoding',
    'upgrade',
}
# 这些头必须改写或删除，否则上游看到的是 127.0.0.1，可能拒绝请求
REWRITE_HEADERS = {'host', 'origin', 'referer', 'cookie'}


# ---------------------------------------------------------------- 配置与登录


def load_config() -> dict:
    try:
        return json.loads(CONFIG_PATH.read_text())
    except (OSError, ValueError):
        return {}


def save_config(data: dict) -> None:
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2))
    try:
        CONFIG_PATH.chmod(0o600)
    except OSError:
        pass


def login(server: str, email: str, password: str) -> str:
    """用账号密码换令牌。失败抛 RuntimeError，带上服务端给的原因。"""
    url = server.rstrip('/') + '/api/v1/auths/signin'
    body = json.dumps({'email': email, 'password': password}).encode()
    req = urllib.request.Request(
        url,
        data=body,
        headers={'Content-Type': 'application/json', 'Accept': 'application/json'},
        method='POST',
    )
    ctx = ssl.create_default_context()
    try:
        with urllib.request.urlopen(req, timeout=20, context=ctx) as resp:
            payload = json.loads(resp.read() or b'{}')
    except urllib.error.HTTPError as exc:
        detail = ''
        try:
            detail = json.loads(exc.read() or b'{}').get('detail', '')
        except Exception:
            pass
        raise RuntimeError(f'登录失败（HTTP {exc.code}）{("：" + str(detail)) if detail else ""}') from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise RuntimeError(f'连不上服务端：{exc}') from exc

    token = payload.get('token')
    if not token:
        raise RuntimeError('服务端没有返回令牌，检查地址是否正确')
    return token


# ---------------------------------------------------------------- 反向代理


class Bridge:
    """把本地请求转到上游，并在响应里注入登录 Cookie。"""

    def __init__(self, server: str, token: str):
        self.server = server.rstrip('/')
        parsed = urllib.parse.urlsplit(self.server)
        self.upstream_host = parsed.hostname or ''
        self.upstream_port = parsed.port or (443 if parsed.scheme == 'https' else 80)
        self.upstream_netloc = parsed.netloc
        self.https = parsed.scheme == 'https'
        self.token = token

    # -- 请求改写 ---------------------------------------------------
    def rewrite_request_headers(self, headers: list[tuple[str, str]]) -> list[tuple[str, str]]:
        out: list[tuple[str, str]] = []
        for key, value in headers:
            low = key.lower()
            if low in HOP_HEADERS:
                continue
            if low in REWRITE_HEADERS:
                continue
            out.append((key, value))
        out.append(('Host', self.upstream_netloc))
        out.append(('Origin', self.server))
        out.append(('Accept-Encoding', 'identity'))  # 不压缩，省掉解压逻辑，也便于注入
        out.append(('Cookie', f'token={self.token}'))
        out.append(('X-Forwarded-Host', '127.0.0.1'))
        out.append(('X-Forwarded-Proto', 'http'))
        return out

    def rewrite_response_headers(self, headers: list[tuple[str, str]]) -> list[tuple[str, str]]:
        out: list[tuple[str, str]] = []
        for key, value in headers:
            low = key.lower()
            if low in HOP_HEADERS or low == 'content-length':
                continue
            if low == 'location':
                # 上游的绝对跳转改写成本地相对路径，否则浏览器会跳出桥。
                # 只改「指向上游自己」的地址；指向别的域（例如独立资源域）保持原样。
                if value.startswith(self.server):
                    value = value[len(self.server) :] or '/'
                else:
                    parsed = urllib.parse.urlsplit(value)
                    if parsed.scheme and parsed.netloc and parsed.hostname in (
                        self.upstream_host,
                        '127.0.0.1',
                        'localhost',
                    ):
                        value = urllib.parse.urlunsplit(
                            ('', '', parsed.path or '/', parsed.query, parsed.fragment)
                        )
            if low == 'set-cookie':
                # 上游的 Cookie 带 Domain/Secure，落到 127.0.0.1 会被浏览器丢弃，
                # 我们只保留 key=value，域交给浏览器按本地域处理。
                value = value.split(';', 1)[0]
            out.append((key, value))
        out.append(('Set-Cookie', f'token={self.token}; Path=/; HttpOnly; SameSite=Lax'))
        return out

    # -- 普通 HTTP --------------------------------------------------
    def forward(self, method: str, path: str, headers, body: bytes) -> tuple[int, list, bytes]:
        url = self.server + path
        req = urllib.request.Request(url, data=body if body else None, method=method)
        for key, value in self.rewrite_request_headers(headers):
            req.add_header(key, value)
        ctx = ssl.create_default_context()
        try:
            with self._opener(ctx).open(req, timeout=120) as resp:
                return resp.status, list(resp.getheaders()), resp.read()
        except urllib.error.HTTPError as exc:
            return exc.code, list(exc.headers.items()), exc.read()

    def _opener(self, ctx) -> urllib.request.OpenerDirector:
        """不跟随跳转：3xx 必须原样交给浏览器，由浏览器走本地地址再回来。"""
        if getattr(self, '_cached_opener', None) is not None:
            return self._cached_opener

        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D401
                return None

        opener = urllib.request.build_opener(
            NoRedirect(), urllib.request.HTTPSHandler(context=ctx)
        )
        self._cached_opener = opener
        return opener

    # -- WebSocket 透传 ---------------------------------------------
    def tunnel_websocket(self, handler: http.server.BaseHTTPRequestHandler) -> None:
        """
        握手后把两个 socket 对接。这里不做帧解析：WebSocket 是全双工字节流，
        原样搬运即可，也就天然支持二进制帧（画面、音频）。
        """
        raw = handler.connection
        try:
            upstream = socket.create_connection((self.upstream_host, self.upstream_port), timeout=30)
        except OSError:
            handler.send_error(502, 'upstream unreachable')
            return
        if self.https:
            ctx = ssl.create_default_context()
            upstream = ctx.wrap_socket(upstream, server_hostname=self.upstream_host)

        lines = [f'GET {handler.path} HTTP/1.1']
        for key, value in self.rewrite_request_headers(list(handler.headers.items())):
            lines.append(f'{key}: {value}')
        lines.append('Connection: Upgrade')
        lines.append('Upgrade: websocket')
        upstream.sendall(('\r\n'.join(lines) + '\r\n\r\n').encode())

        # 先把上游的握手响应（可能分多段）完整转给浏览器
        head = b''
        while b'\r\n\r\n' not in head:
            chunk = upstream.recv(4096)
            if not chunk:
                break
            head += chunk
        raw.sendall(head)

        def pump(src, dst):
            try:
                while True:
                    data = src.recv(65536)
                    if not data:
                        break
                    dst.sendall(data)
            except OSError:
                pass
            finally:
                try:
                    dst.shutdown(socket.SHUT_WR)
                except OSError:
                    pass

        t = threading.Thread(target=pump, args=(raw, upstream), daemon=True)
        t.start()
        pump(upstream, raw)
        t.join(timeout=5)
        try:
            upstream.close()
        except OSError:
            pass


class Handler(http.server.BaseHTTPRequestHandler):
    bridge: Bridge  # 由 make_server 注入
    protocol_version = 'HTTP/1.1'

    def log_message(self, fmt, *args):  # 静音，避免刷屏
        if os.environ.get('NODEBYTE_BRIDGE_VERBOSE'):
            sys.stderr.write('%s - %s\n' % (self.address_string(), fmt % args))

    def _handle(self):
        length = int(self.headers.get('Content-Length') or 0)
        body = self.rfile.read(length) if length else b''

        upgrade = (self.headers.get('Upgrade') or '').lower()
        if upgrade == 'websocket':
            self.bridge.tunnel_websocket(self)
            return

        status, headers, payload = self.bridge.forward(
            self.command, self.path, list(self.headers.items()), body
        )
        self.send_response(status)
        for key, value in self.bridge.rewrite_response_headers(headers):
            self.send_header(key, value)
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(payload)

    do_GET = _handle
    do_POST = _handle
    do_PUT = _handle
    do_PATCH = _handle
    do_DELETE = _handle
    do_HEAD = _handle
    do_OPTIONS = _handle


def serve(bridge: Bridge, port: int, host: str = '127.0.0.1') -> http.server.ThreadingHTTPServer:
    Handler.bridge = bridge
    httpd = http.server.ThreadingHTTPServer((host, port), Handler)
    httpd.daemon_threads = True
    return httpd


# ---------------------------------------------------------------- 入口


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description='NodeByte 客户端桥')
    ap.add_argument('--server', help='服务端地址，例如 https://ws.example.com')
    ap.add_argument('--email', help='账号')
    ap.add_argument('--password', help='密码（不推荐写在命令行，会进 shell 历史）')
    ap.add_argument('--port', type=int, default=0, help='本地端口，默认随机')
    ap.add_argument('--host', default='127.0.0.1', help='监听地址，默认仅本机')
    ap.add_argument('--no-browser', action='store_true', help='不自动打开浏览器')
    ap.add_argument('--logout', action='store_true', help='删除本地保存的令牌')
    args = ap.parse_args(argv)

    if args.logout:
        cfg = load_config()
        cfg.pop('token', None)
        save_config(cfg)
        print('已清除本地令牌')
        return 0

    cfg = load_config()
    server = args.server or cfg.get('server') or input('服务端地址：').strip()
    if not server.startswith(('http://', 'https://')):
        server = 'https://' + server
    email = args.email or cfg.get('email') or input('账号：').strip()
    password = args.password or os.environ.get('NODEBYTE_BRIDGE_PASSWORD') or ''
    if not password:
        import getpass

        password = getpass.getpass('密码：')

    try:
        token = login(server, email, password)
    except RuntimeError as exc:
        print(exc, file=sys.stderr)
        return 2

    save_config({'server': server, 'email': email, 'token': token})

    httpd = serve(Bridge(server, token), args.port, args.host)
    port = httpd.server_address[1]
    url = f'http://{args.host}:{port}/'
    print(f'桥已就绪：{url}  ->  {server}')
    print('关闭这个窗口即断开；数据始终在服务端。')
    if not args.no_browser:
        webbrowser.open(url)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print('\n已停止')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
