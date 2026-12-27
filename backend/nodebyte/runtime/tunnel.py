"""Cloudflare Tunnel：把每个沙箱映射成独立子域。

只走 WebSocket 单端口，因此这里不涉及 TURN/ICE，也不需要开 UDP——
隧道本身是 cloudflared 主动外连，宿主不需要入站端口。

两件事分开：
* ``build_ingress`` / ``render_config``：生成 cloudflared 配置，纯函数，可断言；
* ``CloudflareAPI``：建 DNS 记录、拉隧道配置，走 REST。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

import httpx

from nodebyte.env import CF_API_BASE


class TunnelError(RuntimeError):
    """隧道配置或 Cloudflare 接口出错。"""


@dataclass(frozen=True)
class Route:
    """一条主机名到容器端口的映射。"""

    hostname: str
    service: str  # 形如 http://sandbox-abc:3000

    def to_ingress(self) -> dict:
        return {'hostname': self.hostname, 'service': self.service}


@dataclass
class TunnelConfig:
    """cloudflared 的运行配置。"""

    tunnel_id: str
    credentials_file: str = '/etc/cloudflared/credentials.json'
    routes: list[Route] = field(default_factory=list)
    catch_all: str = 'http_status:404'
    # 只走 WS/TCP，不启用 UDP 相关能力
    no_udp: bool = True

    def add(self, route: Route) -> 'TunnelConfig':
        if any(item.hostname == route.hostname for item in self.routes):
            raise TunnelError(f'主机名重复: {route.hostname}')
        self.routes.append(route)
        return self

    def ingress(self) -> list[dict]:
        entries = [route.to_ingress() for route in self.routes]
        entries.append({'service': self.catch_all})
        return entries

    def render(self) -> str:
        """生成 YAML 文本。

        刻意手写而不是引入 PyYAML：结构极浅，手写能保证顺序稳定，
        也让"这份配置到底长什么样"在代码里一目了然。
        """

        lines = [
            f'tunnel: {self.tunnel_id}',
            f'credentials-file: {self.credentials_file}',
            '',
            '# 只启用 WebSocket 传输：不装 TURN、不开 UDP',
            'protocol: quic' if not self.no_udp else 'protocol: http2',
            '',
            'ingress:',
        ]
        for route in self.routes:
            lines.append(f'  - hostname: {route.hostname}')
            lines.append(f'    service: {route.service}')
        lines.append(f'  - service: {self.catch_all}')
        lines.append('')
        return '\n'.join(lines)


def build_ingress(routes: list[Route], catch_all: str = 'http_status:404') -> list[dict]:
    if not routes:
        raise TunnelError('至少需要一条路由')
    return [route.to_ingress() for route in routes] + [{'service': catch_all}]


def service_for_container(container_name: str, port: int = 3000, scheme: str = 'http') -> str:
    """隧道指向"容器名:端口"，由 cloudflared 在项目网络内解析。"""

    if not container_name or not port:
        raise TunnelError('容器名与端口必填')
    return f'{scheme}://{container_name}:{port}'


class CloudflareAPI:
    """Cloudflare REST 的最小封装，只做隧道相关的四件事。"""

    def __init__(
        self,
        token: str,
        account_id: str = '',
        zone_id: str = '',
        base_url: str = '',
        base_domain: str = '',
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ) -> None:
        self.token = token
        self.account_id = account_id
        self.zone_id = zone_id
        self.base_domain = (base_domain or '').strip().lower().rstrip('.')
        self.base_url = (base_url or CF_API_BASE).rstrip('/')
        self._transport = transport

    def _client(self) -> httpx.AsyncClient:
        if not self.token:
            raise TunnelError('未配置 CF_API_TOKEN')
        return httpx.AsyncClient(
            base_url=self.base_url,
            headers={'Authorization': f'Bearer {self.token}'},
            transport=self._transport,
            timeout=20,
        )

    async def _request(self, method: str, path: str, payload: Any = None) -> Any:
        try:
            async with self._client() as client:
                response = await client.request(method, path, json=payload)
        except httpx.HTTPError as exc:
            raise TunnelError(f'Cloudflare 不可达: {exc}') from exc

        data = {}
        try:
            data = response.json()
        except Exception:
            pass

        if response.status_code >= 400 or not data.get('success', True):
            errors = data.get('errors') or [{'message': response.text}]
            raise TunnelError(f'Cloudflare 错误: {errors}')
        return data.get('result')

    async def ensure_dns_record(self, hostname: str, tunnel_id: str, proxied: bool = True) -> dict:
        """建一条 CNAME 指向隧道的记录；已存在则复用。"""

        if not self.zone_id:
            raise TunnelError('未配置 CF_ZONE_ID')
        self._guard(hostname)

        existing = await self._request(
            'GET', f'/zones/{self.zone_id}/dns_records?name={hostname}'
        )
        if existing:
            return existing[0]

        return await self._request(
            'POST',
            f'/zones/{self.zone_id}/dns_records',
            {
                'type': 'CNAME',
                'name': hostname,
                'content': f'{tunnel_id}.cfargotunnel.com',
                'proxied': proxied,
                'comment': 'nodebyte sandbox',
            },
        )

    def _guard(self, hostname: str) -> None:
        """所有 CF 调用只允许发生在一个基础域名之下。

        管理员改过基础域名后，旧域名下的记录不会被动到；反过来，任何人
        想借这个接口在别的域名下建记录都会被这里拦住。
        """

        if not self.base_domain:
            return
        host = (hostname or '').strip().lower().rstrip('.')
        if not host.endswith('.' + self.base_domain):
            raise TunnelError(f'{host} 不在基础域名 {self.base_domain} 之下')

    async def delete_dns_record(self, record_id: str) -> None:
        await self._request('DELETE', f'/zones/{self.zone_id}/dns_records/{record_id}')

    async def put_tunnel_config(self, tunnel_id: str, ingress: list[dict]) -> dict:
        """把 ingress 推到 Cloudflare 托管的隧道配置（远程管理模式）。"""

        if not self.account_id:
            raise TunnelError('未配置 CF_ACCOUNT_ID')
        return await self._request(
            'PUT',
            f'/accounts/{self.account_id}/cfd_tunnel/{tunnel_id}/configurations',
            {'config': {'ingress': ingress}},
        )

    async def list_tunnels(self) -> list[dict]:
        if not self.account_id:
            raise TunnelError('未配置 CF_ACCOUNT_ID')
        return await self._request('GET', f'/accounts/{self.account_id}/cfd_tunnel') or []
