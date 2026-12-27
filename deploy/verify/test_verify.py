"""verify.py 的自检：用假服务端把整条链路跑一遍，不依赖真 docker。

    cd deploy/verify && python3 -m unittest -v test_verify
"""

from __future__ import annotations

import http.server
import json
import sys
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import verify as v  # noqa: E402


class Stub(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    # 由各用例改这些开关
    enabled = True
    docker = True
    signin_status = 200
    delete_status = 200
    final_state = 'running'
    polls_before_running = 1

    def log_message(self, *a):
        pass

    def _json(self, status: int, payload: dict):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        cls = type(self)
        if self.path == '/api/v1/config':
            return self._json(200, {'name': 'NodeByte', 'ui': {'name': 'NodeByte'}})
        if self.path == '/api/v1/sandbox/status':
            return self._json(200, {'enabled': cls.enabled, 'docker': cls.docker})
        if self.path.startswith('/api/v1/sandbox/sb1/addresses'):
            return self._json(
                200, {'urls': {'publish': 'https://chat-verify.example.test', 'preview': 'https://chat-preview-a.example.test'}}
            )
        if self.path == '/api/v1/sandbox/sb1':
            state = 'creating'
            cls.polls = getattr(cls, 'polls', 0) + 1
            if cls.polls > cls.polls_before_running:
                state = cls.final_state
            return self._json(200, {'id': 'sb1', 'state': state, 'container_name': 'nb-workspace-verify'})
        return self._json(404, {'detail': 'not found'})

    def do_POST(self):
        cls = type(self)
        if self.path == '/api/v1/auths/signin':
            if cls.signin_status != 200:
                return self._json(cls.signin_status, {'detail': '密码不对'})
            return self._json(200, {'token': 'tok-abc', 'role': 'admin'})
        if self.path == '/api/v1/sandbox/':
            return self._json(200, {'id': 'sb1', 'state': 'creating', 'container_name': 'nb-workspace-verify'})
        return self._json(404, {'detail': 'not found'})

    def do_DELETE(self):
        if self.path == '/api/v1/sandbox/sb1':
            if type(self).delete_status != 200:
                return self._json(type(self).delete_status, {'detail': '容器占用中'})
            return self._json(200, {'ok': True})
        return self._json(404, {'detail': 'not found'})


class VerifyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Stub)
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def setUp(self):
        Stub.enabled = True
        Stub.signin_status = 200
        Stub.delete_status = 200
        Stub.final_state = 'running'
        Stub.polls_before_running = 0
        Stub.polls = 0

    def run_main(self, *extra):
        return v.main(
            [
                '--base-url',
                f'http://127.0.0.1:{self.port}',
                '--email',
                'a@b.c',
                '--password',
                'x',
                '--docker',
                'off',
                *extra,
            ]
        )

    def test_happy_path(self):
        self.assertEqual(self.run_main(), 0)

    def test_disabled_sandbox_fails_with_reason(self):
        Stub.enabled = False
        self.assertEqual(self.run_main(), 1)

    def test_bad_credentials_fail(self):
        Stub.signin_status = 401
        self.assertEqual(self.run_main(), 1)

    def test_cleanup_failure_reported(self):
        Stub.delete_status = 500
        self.assertEqual(self.run_main(), 1)

    def test_keep_skips_cleanup(self):
        self.assertEqual(self.run_main('--keep'), 0)

    def test_wait_running_times_out(self):
        Stub.polls_before_running = 10**6  # 永远 creating
        runner = v.Runner(base=f'http://127.0.0.1:{self.port}', timeout=0.3)
        with self.assertRaises(v.Fail) as ctx:
            runner.wait_running({'id': 'sb1', 'state': 'creating'})
        self.assertIn('仍非运行态', str(ctx.exception))

    def test_addresses_require_urls(self):
        runner = v.Runner(base=f'http://127.0.0.1:{self.port}')
        runner.addresses('sb1')
        self.assertTrue(runner.steps[-1].ok)
        self.assertIn('chat-', runner.steps[-1].detail)

    def test_report_written(self):
        import tempfile

        with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False) as fh:
            path = fh.name
        self.assertEqual(self.run_main('--report', path), 0)
        data = json.loads(Path(path).read_text())
        self.assertTrue(data['ok'])
        self.assertGreaterEqual(len(data['steps']), 4)
        Path(path).unlink()


if __name__ == '__main__':
    unittest.main()
