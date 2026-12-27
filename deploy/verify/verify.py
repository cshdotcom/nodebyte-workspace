#!/usr/bin/env python3
"""
沙箱端到端联调校验（verify）。

它回答一个问题：**这套东西在真实宿主上到底能不能把一个云电脑/云手机跑起来。**

与单测的区别
------------
单测验的是逻辑（配额、命名、状态机都对了）。这里验的是链路：
服务端在不在 → 能不能登录 → 开箱接口收不收 → 容器真的 running 了吗 →
容器里的进程是不是白名单那套 → 地址拿不拿得到 → 删得干净吗。

只用标准库，可对任意环境跑（本机 compose、家里服务器、VPS 都行）：

    python3 verify.py --base-url https://ws.example.com --email a@b.c
    python3 verify.py --base-url http://127.0.0.1:8080 --kind phone --keep
    python3 verify.py --base-url ... --token "$TOKEN"     # 不登录，直接用令牌

退出码：0 全过；1 有失败；2 用法/连接问题。
会输出逐步结果，并可选 `--report out.json` 落一份机器可读报告（给 CI 用）。
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass, field

DEFAULT_TIMEOUT = 300  # 等容器起来的耐心，单位秒
POLL_INTERVAL = 3


# ---------------------------------------------------------------- 基础设施


class Fail(Exception):
    """某一步不通过。msg 会原样打给用户，所以要说人话。"""


@dataclass
class Step:
    name: str
    ok: bool
    detail: str = ''
    skipped: bool = False

    def line(self) -> str:
        if self.skipped:
            return f'  [skip] {self.name}：{self.detail}'
        return f'  [{"ok" if self.ok else "FAIL"}] {self.name}：{self.detail}'


@dataclass
class Runner:
    base: str
    token: str = ''
    timeout: float = DEFAULT_TIMEOUT
    steps: list[Step] = field(default_factory=list)

    # -- HTTP ------------------------------------------------------
    def api(self, method: str, path: str, body: dict | None = None, timeout: float = 60):
        url = self.base.rstrip('/') + path
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, method=method)
        if data is not None:
            req.add_header('Content-Type', 'application/json')
        req.add_header('Accept', 'application/json')
        if self.token:
            req.add_header('Authorization', f'Bearer {self.token}')
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                return resp.status, (json.loads(raw) if raw else None)
        except urllib.error.HTTPError as exc:
            raw = exc.read()
            detail = ''
            try:
                parsed = json.loads(raw)
                detail = parsed.get('detail') if isinstance(parsed, dict) else str(parsed)
            except Exception:
                detail = raw[:200].decode('utf-8', 'replace')
            return exc.code, {'detail': detail}
        except urllib.error.URLError as exc:
            raise Fail(f'连不上 {url}：{exc.reason}') from exc

    # -- 步骤 ------------------------------------------------------
    def check_alive(self) -> None:
        """先确认远端是个 NodeByte 服务，别对着 404 页面开箱。"""
        status, payload = self.api('GET', '/api/v1/config', timeout=20)
        if status != 200 or not isinstance(payload, dict):
            raise Fail(f'服务端未就绪或不是 NodeByte（GET /api/v1/config -> {status}）')
        name = payload.get('name') or payload.get('ui', {}).get('name') or 'NodeByte'
        self.steps.append(Step('服务端可达', True, f'{self.base}（{name}）'))

    def login(self, email: str, password: str) -> None:
        if self.token:
            self.steps.append(Step('认证', True, '使用外部提供的令牌', skipped=False))
            return
        if not email or not password:
            raise Fail('需要 --email 与 --password，或直接给 --token')
        status, payload = self.api(
            'POST', '/api/v1/auths/signin', {'email': email, 'password': password}, timeout=30
        )
        if status != 200 or not (payload or {}).get('token'):
            detail = (payload or {}).get('detail', '未返回令牌')
            raise Fail(f'登录失败（HTTP {status}）：{detail}')
        self.token = payload['token']
        role = payload.get('role', '')
        self.steps.append(Step('认证', True, f'{email}（角色 {role or "未知"}）'))

    def sandbox_enabled(self) -> None:
        status, payload = self.api('GET', '/api/v1/sandbox/status')
        if status != 200 or not isinstance(payload, dict):
            raise Fail(f'沙箱状态接口异常（HTTP {status}）')
        if not payload.get('enabled'):
            raise Fail('沙箱功能未开启：去后端把 ENABLE_SANDBOX 打开')
        docker = payload.get('docker')
        if docker is False:
            raise Fail('服务端连不上 Docker，先把 daemon 修好')
        self.steps.append(
            Step('沙箱能力', True, f'enabled=True，docker={"可用" if docker else "未探测"}')
        )

    def create(self, kind: str) -> dict:
        conv = f'verify-{uuid.uuid4().hex[:12]}'
        status, payload = self.api(
            'POST',
            '/api/v1/sandbox/',
            {'kind': kind, 'conversation_id': conv, 'new': True},
            timeout=120,
        )
        if status not in (200, 201) or not isinstance(payload, dict) or not payload.get('id'):
            detail = (payload or {}).get('detail', '无返回')
            raise Fail(f'开箱失败（HTTP {status}）：{detail}')
        self.steps.append(
            Step(
                '开箱',
                True,
                f'{kind} id={payload["id"][:8]}… state={payload.get("state")} 容器={payload.get("container_name")}',
            )
        )
        return payload

    def wait_running(self, sandbox: dict) -> dict:
        sid = sandbox['id']
        deadline = time.time() + self.timeout
        last = sandbox
        while time.time() < deadline:
            status, payload = self.api('GET', f'/api/v1/sandbox/{sid}')
            if status == 200 and isinstance(payload, dict):
                last = payload
                state = payload.get('state')
                if state in ('running', 'idle'):
                    self.steps.append(Step('进入运行态', True, f'state={state}'))
                    return payload
                if state in ('stopped', 'deleted'):
                    raise Fail(f'容器没起来就变成 {state}，去看服务端 docker 日志')
            time.sleep(POLL_INTERVAL)
        raise Fail(f'{int(self.timeout)} 秒内仍非运行态，最后状态 {last.get("state")}')

    def addresses(self, sid: str) -> None:
        status, payload = self.api('GET', f'/api/v1/sandbox/{sid}/addresses')
        if status != 200:
            raise Fail(f'取地址失败（HTTP {status}）：{(payload or {}).get("detail", "")}')
        urls = (payload or {}).get('urls') or {}
        if not urls:
            raise Fail('地址为空：检查基础域名是否配置')
        pretty = '，'.join(f'{k}={v}' for k, v in urls.items())
        self.steps.append(Step('发布地址', True, pretty))

    def cleanup(self, sid: str) -> None:
        status, payload = self.api('DELETE', f'/api/v1/sandbox/{sid}', timeout=180)
        if status not in (200, 204):
            raise Fail(f'删除失败（HTTP {status}）：{(payload or {}).get("detail", "")}')
        self.steps.append(Step('清理', True, '容器与卷已删除'))


# ---------------------------------------------------------------- 本地进程校验


def docker_available() -> bool:
    try:
        return (
            subprocess.run(
                ['docker', 'version', '--format', '{{.Server.Version}}'],
                capture_output=True,
                timeout=10,
            ).returncode
            == 0
        )
    except (OSError, subprocess.SubprocessError):
        return False


def allowed_processes(kind: str, backend_path: str | None) -> set[str] | None:
    """从后端的进程白名单取允许名；拿不到就返回 None（表示跳过校验）。"""
    candidates = []
    if backend_path:
        candidates.append(backend_path)
    candidates.append(os.environ.get('NODEBYTE_BACKEND', ''))
    for root in candidates:
        if not root:
            continue
        sys.path.insert(0, root)
        try:
            from nodebyte.sandbox.processes import (  # type: ignore
                PHONE_ALLOWED,
                WORKSPACE_ALLOWED,
            )

            return set(PHONE_ALLOWED if kind == 'phone' else WORKSPACE_ALLOWED)
        except Exception:
            continue
        finally:
            sys.path.pop(0)
    return None


def verify_processes(container: str, kind: str, backend_path: str | None, runner: Runner) -> None:
    allowed = allowed_processes(kind, backend_path)
    if allowed is None:
        runner.steps.append(
            Step(
                '进程白名单',
                True,
                '跳过：未提供 --backend-path，拿不到白名单定义',
                skipped=True,
            )
        )
        return
    try:
        proc = subprocess.run(
            ['docker', 'exec', container, 'ps', '-eo', 'comm='],
            capture_output=True,
            text=True,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise Fail(f'进容器执行 ps 失败：{exc}') from exc
    if proc.returncode != 0:
        raise Fail(f'进容器执行 ps 失败：{proc.stderr.strip()[:200]}')

    seen = {line.strip() for line in proc.stdout.splitlines() if line.strip()}
    forbidden = {'xmrig', 'minerd', 'cpuminer', 'kdevtmpfsi', 'kinsing', 'nc', 'ncat', 'socat'}
    hits = seen & forbidden
    if hits:
        raise Fail(f'容器里出现高危进程：{", ".join(sorted(hits))}')
    # 只报告不在白名单里的进程（不判定失败：不同镜像自带进程差异正常）
    extra = sorted(x for x in seen - allowed if not x.startswith('['))
    detail = f'{len(seen)} 个进程，白名单内 {len(seen) - len(extra)} 个'
    if extra:
        detail += f'；额外：{", ".join(extra[:6])}'
    runner.steps.append(Step('进程白名单', True, detail))


# ---------------------------------------------------------------- 主流程


def run(args) -> tuple[bool, Runner]:
    runner = Runner(base=args.base_url, token=args.token or '', timeout=args.timeout)
    ok = True
    sandbox: dict | None = None
    try:
        runner.check_alive()
        runner.login(args.email, args.password)
        runner.sandbox_enabled()
        sandbox = runner.create(args.kind)
        if args.docker != 'off' and docker_available():
            running = runner.wait_running(sandbox)
            container = running.get('container_name') or sandbox.get('container_name')
            if container:
                verify_processes(container, args.kind, args.backend_path, runner)
            else:
                runner.steps.append(Step('进程白名单', True, '跳过：响应里没有容器名', skipped=True))
            runner.addresses(sandbox['id'])
        elif args.docker == 'on':
            raise Fail('指定了 --docker on，但本机没有 docker 命令')
        else:
            # 本机没 docker 时仍可验证控制面（状态、地址），容器细节只能跳过
            runner.steps.append(
                Step('容器检查', True, '跳过：本机无 docker，只验控制面', skipped=True)
            )
            runner.addresses(sandbox['id'])
    except Fail as exc:
        # 把失败挂到最后一步上，报告里能看出断在哪
        runner.steps.append(Step('失败', False, str(exc)))
        ok = False

    if sandbox and not args.keep:
        try:
            runner.cleanup(sandbox['id'])
        except Fail as exc:
            runner.steps.append(Step('清理', False, str(exc)))
            ok = False
    elif sandbox and args.keep:
        runner.steps.append(Step('清理', True, f'按要求保留 {sandbox["id"]}', skipped=True))

    return ok, runner


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description='NodeByte 沙箱端到端联调校验')
    ap.add_argument('--base-url', default=os.environ.get('NODEBYTE_URL', 'http://127.0.0.1:8080'))
    ap.add_argument('--email', default=os.environ.get('NODEBYTE_EMAIL', ''))
    ap.add_argument('--password', default=os.environ.get('NODEBYTE_PASSWORD', ''))
    ap.add_argument('--token', default=os.environ.get('NODEBYTE_TOKEN', ''))
    ap.add_argument('--kind', choices=('workspace', 'phone'), default='workspace')
    ap.add_argument('--timeout', type=float, default=DEFAULT_TIMEOUT)
    ap.add_argument('--docker', choices=('auto', 'on', 'off'), default='auto')
    ap.add_argument('--backend-path', default='', help='后端仓库 backend 目录，用于读取进程白名单')
    ap.add_argument('--keep', action='store_true', help='保留沙箱，便于手动看画面')
    ap.add_argument('--report', default='', help='把结果写成 JSON')
    args = ap.parse_args(argv)

    ok, runner = run(args)

    print(f'NodeByte 沙箱联调：{args.base_url}（{args.kind}）')
    for step in runner.steps:
        print(step.line())
    print('结论：' + ('全部通过' if ok else '存在失败项'))

    if args.report:
        payload = {
            'base_url': args.base_url,
            'kind': args.kind,
            'ok': ok,
            'steps': [
                {'name': s.name, 'ok': s.ok, 'skipped': s.skipped, 'detail': s.detail}
                for s in runner.steps
            ],
            'finished_at': int(time.time()),
        }
        with open(args.report, 'w', encoding='utf-8') as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
        print(f'报告已写入 {args.report}')

    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
