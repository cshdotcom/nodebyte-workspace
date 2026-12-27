"""Cloudflare 凭据：管理员在后台填写，存库，接口里现取现用。

为什么不只靠环境变量：自用场景下换 token、换隧道是常事，改一次就要重启
容器不现实。这里把凭据放进 ``sandbox_setting`` 一行 JSON，保存即可生效；
环境变量仍作为兜底，方便首次部署。

官方接口（都走 ``/client/v4``）：

* ``GET /user/tokens/verify`` 校验 token 是否有效；
* ``GET /zones?name=`` 找 zone_id；
* ``GET /accounts/{account}/cfd_tunnel`` 列隧道；
* ``PUT /accounts/{account}/cfd_tunnel/{tunnel}/configurations`` 推 ingress。

只在用户点"测试连接"时调用读接口，保存本身不发网络请求。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import httpx

from nodebyte.runtime.tunnel import CF_API_BASE, CloudflareAPI, TunnelError

KEY = 'cloudflare.settings'


class CfConfigError(ValueError):
    """凭据不合法或验证失败。"""


@dataclass(frozen=True)
class CfSettings:
    token: str = ''
    account_id: str = ''
    zone_id: str = ''
    tunnel_id: str = ''
    base_domain: str = ''

    def __post_init__(self) -> None:
        for name in ('token', 'account_id', 'zone_id', 'tunnel_id', 'base_domain'):
            value = getattr(self, name)
            if value and not isinstance(value, str):
                raise CfConfigError(f'{name} 必须是字符串')
        if self.base_domain and ('://' in self.base_domain or '/' in self.base_domain):
            raise CfConfigError('基础域名不能带协议或路径')

    @property
    def configured(self) -> bool:
        return bool(self.token and self.zone_id)

    def as_dict(self, *, reveal: bool = False) -> dict:
        return {
            'token': self.token if reveal else ('已配置' if self.token else ''),
            'account_id': self.account_id,
            'zone_id': self.zone_id,
            'tunnel_id': self.tunnel_id,
            'base_domain': self.base_domain,
            'configured': self.configured,
            'token_masked': mask(self.token),
        }

    @classmethod
    def from_dict(cls, payload: Optional[dict]) -> 'CfSettings':
        if not payload:
            return cls()
        data = {name: (payload.get(name) or '').strip() for name in
                ('token', 'account_id', 'zone_id', 'tunnel_id', 'base_domain')}
        # 前端把 token 回传成掩码时不要覆盖原值
        if data['token'] in ('', '已配置') or data['token'].startswith('****'):
            data['token'] = ''
        return cls(**data)


def mask(token: str) -> str:
    if not token:
        return ''
    if len(token) <= 8:
        return '****'
    return f'{token[:4]}****{token[-4:]}'


async def load(db) -> CfSettings:
    from nodebyte.models.sandbox_usage import SandboxSettingsTable

    payload = await SandboxSettingsTable.get(db, KEY)
    return CfSettings.from_dict(payload)


async def save(db, settings: CfSettings) -> CfSettings:
    from nodebyte.models.sandbox_usage import SandboxSettingsTable

    existing = await load(db)
    merged = CfSettings(
        token=settings.token or existing.token,
        account_id=settings.account_id or existing.account_id,
        zone_id=settings.zone_id or existing.zone_id,
        tunnel_id=settings.tunnel_id or existing.tunnel_id,
        base_domain=settings.base_domain or existing.base_domain,
    )
    await SandboxSettingsTable.put(db, merged.as_dict(reveal=True), KEY)
    return merged


def client(settings: CfSettings) -> CloudflareAPI:
    if not settings.token:
        raise CfConfigError('还没填 Cloudflare token')
    return CloudflareAPI(
        settings.token,
        settings.account_id,
        settings.zone_id,
        base_domain=settings.base_domain,
    )


async def verify(settings: CfSettings, *, transport=None) -> dict:
    """按官方接口逐项核对：token → zone → 隧道。"""

    if not settings.token:
        raise CfConfigError('还没填 Cloudflare token')

    headers = {'Authorization': f'Bearer {settings.token}'}
    result: dict = {'token': False, 'zone': False, 'tunnel': False, 'details': []}

    async with httpx.AsyncClient(
        base_url=CF_API_BASE, headers=headers, timeout=20, transport=transport
    ) as http:
        try:
            response = await http.get('/user/tokens/verify')
            body = response.json() if response.content else {}
            result['token'] = bool(body.get('success')) and (body.get('result') or {}).get('status') == 'active'
            if not result['token']:
                result['details'].append(f'token 校验失败: {body.get("errors") or response.status_code}')
        except httpx.HTTPError as exc:
            raise CfConfigError(f'Cloudflare 不可达: {exc}') from exc

        if settings.zone_id:
            try:
                response = await http.get(f'/zones/{settings.zone_id}')
                body = response.json() if response.content else {}
                zone = body.get('result') or {}
                result['zone'] = bool(body.get('success'))
                result['zone_name'] = zone.get('name', '')
                if not result['zone']:
                    result['details'].append(f'zone 读取失败: {body.get("errors") or response.status_code}')
            except httpx.HTTPError as exc:
                result['details'].append(f'zone 请求失败: {exc}')

        if settings.account_id and settings.tunnel_id:
            try:
                response = await http.get(
                    f'/accounts/{settings.account_id}/cfd_tunnel/{settings.tunnel_id}'
                )
                body = response.json() if response.content else {}
                tunnel = body.get('result') or {}
                result['tunnel'] = bool(body.get('success'))
                result['tunnel_name'] = tunnel.get('name', '')
                result['tunnel_status'] = tunnel.get('status', '')
                if not result['tunnel']:
                    result['details'].append(f'隧道读取失败: {body.get("errors") or response.status_code}')
            except httpx.HTTPError as exc:
                result['details'].append(f'隧道请求失败: {exc}')
        elif settings.account_id:
            # 没填隧道就顺手列出来，方便管理员从列表里挑
            try:
                response = await http.get(f'/accounts/{settings.account_id}/cfd_tunnel')
                body = response.json() if response.content else {}
                result['tunnels'] = [
                    {'id': item.get('id'), 'name': item.get('name'), 'status': item.get('status')}
                    for item in (body.get('result') or [])
                ]
            except httpx.HTTPError:
                pass

    result['ok'] = result['token'] and (not settings.zone_id or result['zone'])
    return result


async def ensure_dns_and_ingress(
    settings: CfSettings, hostname: str, tunnel_service: str, *, transport=None
) -> dict:
    """建 DNS 记录并推 ingress，一次性完成发布所需的远端改动。"""

    api = client(settings)
    if transport is not None:
        api._transport = transport  # 测试注入
    if not settings.tunnel_id:
        raise CfConfigError('还没填隧道 ID')
    await api.ensure_dns_record(hostname, settings.tunnel_id)
    await api.put_tunnel_config(
        settings.tunnel_id,
        [{'hostname': hostname, 'service': tunnel_service}, {'service': 'http_status:404'}],
    )
    return {'hostname': hostname, 'tunnel_id': settings.tunnel_id}


def raise_for_missing(settings: CfSettings) -> None:
    if not settings.token:
        raise TunnelError('未配置 Cloudflare token（可在管理后台填写）')
    if not settings.zone_id:
        raise TunnelError('未配置 Cloudflare zone id')
    if not settings.tunnel_id:
        raise TunnelError('未配置 Cloudflare 隧道 id')
