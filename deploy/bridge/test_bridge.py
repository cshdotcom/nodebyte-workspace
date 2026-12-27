"""桥的自检：本地起一个假上游，验证转发、Cookie 注入、跳转改写、WebSocket 握手。

不依赖 docker / 真实服务端，可在无网环境跑：
    cd deploy/bridge && python3 -m unittest -v test_bridge
"""

from __future__ import annotations

import http.server
import json
import socket
import sys
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bridge as bridge_mod  # noqa: E402


class FakeUpstream(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path == '/redirect':
            # 真实上游返回的是自己的公网地址，这里用自身监听地址模拟
            origin = f'http://127.0.0.1:{self.server.server_address[1]}'
            self.send_response(302)
            self.send_header('Location', origin + '/landing')
            self.send_header('Content-Length', '0')
            self.end_headers()
            return
        if self.path == '/echo':
            body = json.dumps(
                {
                    'path': self.path,
                    'host': self.headers.get('Host'),
                    'cookie': self.headers.get('Cookie'),
                    'origin': self.headers.get('Origin'),
                }
            ).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Set-Cookie', 'token=old; Domain=upstream.test; Secure; HttpOnly')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self.send_response(404)
        self.send_header('Content-Length', '0')
        self.end_headers()


class FakeWsUpstream(http.server.BaseHTTPRequestHandler):
    """只验握手：收到 Upgrade 就回 101，然后回一段字节。"""

    protocol_version = 'HTTP/1.1'

    def log_message(self, *a):
        pass

    def do_GET(self):
        if (self.headers.get('Upgrade') or '').lower() != 'websocket':
            self.send_response(400)
            self.send_header('Content-Length', '0')
            self.end_headers()
            return
        self.wfile.write(b'HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\n\r\n')
        self.wfile.flush()
        self.wfile.write(b'PING')
        self.wfile.flush()


def free_port() -> int:
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


class BridgeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.up_port = free_port()
        cls.up = http.server.ThreadingHTTPServer(('127.0.0.1', cls.up_port), FakeUpstream)
        threading.Thread(target=cls.up.serve_forever, daemon=True).start()

        cls.bridge_port = free_port()
        b = bridge_mod.Bridge(f'http://127.0.0.1:{cls.up_port}', 'tok-123')
        cls.httpd = bridge_mod.serve(b, cls.bridge_port)
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        for srv in (cls.httpd, cls.up):
            srv.shutdown()

    def get(self, path):
        import urllib.error
        import urllib.request

        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *a, **kw):
                return None

        opener = urllib.request.build_opener(NoRedirect())
        req = urllib.request.Request(f'http://127.0.0.1:{self.bridge_port}{path}')
        try:
            with opener.open(req, timeout=10) as resp:
                return resp.status, resp.headers, resp.read()
        except urllib.error.HTTPError as exc:  # 302/404 也当结果
            return exc.code, exc.headers, exc.read()

    def test_forwards_and_injects_cookie(self):
        status, headers, body = self.get('/echo')
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertEqual(data['cookie'], 'token=tok-123')
        self.assertEqual(data['host'], f'127.0.0.1:{self.up_port}')
        # 上游的 Domain/Secure Cookie 被剥壳，再统一注入本地 Cookie
        cookies = ' | '.join(headers.get_all('Set-Cookie') or [])
        self.assertIn('token=tok-123', cookies)
        self.assertNotIn('Domain=', cookies)

    def test_rewrites_absolute_redirect(self):
        status, headers, _ = self.get('/redirect')
        self.assertEqual(status, 302)
        self.assertEqual(headers.get('Location'), '/landing')

    def test_bridge_defaults(self):
        # 默认只监听本机，端口随机
        b = bridge_mod.Bridge('https://example.test', 'x')
        self.assertEqual(b.upstream_port, 443)
        self.assertTrue(b.https)
        b2 = bridge_mod.Bridge('http://example.test:8080', 'x')
        self.assertEqual(b2.upstream_port, 8080)
        self.assertFalse(b2.https)

    def test_websocket_tunnel_bytes(self):
        # 起一个只回 101 的假 WS 上游，验证桥把字节双向搬运
        ws_port = free_port()
        ws = http.server.ThreadingHTTPServer(('127.0.0.1', ws_port), FakeWsUpstream)
        threading.Thread(target=ws.serve_forever, daemon=True).start()
        port = free_port()
        httpd = bridge_mod.serve(bridge_mod.Bridge(f'http://127.0.0.1:{ws_port}', 't'), port)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        try:
            with socket.create_connection(('127.0.0.1', port), timeout=10) as s:
                s.sendall(
                    b'GET /ws HTTP/1.1\r\nHost: x\r\nConnection: Upgrade\r\n'
                    b'Upgrade: websocket\r\nSec-WebSocket-Version: 13\r\n'
                    b'Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\n\r\n'
                )
                buf = b''
                while b'PING' not in buf:
                    chunk = s.recv(4096)
                    if not chunk:
                        break
                    buf += chunk
                self.assertIn(b'101', buf)
                self.assertIn(b'PING', buf)
        finally:
            httpd.shutdown()
            ws.shutdown()


if __name__ == '__main__':
    unittest.main()
