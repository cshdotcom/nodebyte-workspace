"""Docker Engine HTTP API 的最小客户端。

**为什么不用 docker-py**：编排只需要六七个接口，引一个大依赖会把镜像
撑大，而且它的抽象会把"到底发了什么请求"藏起来，排查时反而更慢。
直连 HTTP 后，每个动作都能在日志里看到具体路径与请求体。

连接方式：Unix socket（``httpx.AsyncHTTPTransport(uds=...)``）。
调用方可以注入 transport，测试里就能用假的 transport 断言请求。
"""

from __future__ import annotations

import json
from typing import Any, Optional

import httpx

from nodebyte.env import DOCKER_API_VERSION, DOCKER_SOCKET


class DockerError(RuntimeError):
    """Docker 侧不可用或返回错误。"""

    def __init__(self, message: str, status: int = 0) -> None:
        super().__init__(message)
        self.status = status


class DockerClient:
    """只封装本项目用到的接口，其余一律不加。"""

    def __init__(
        self,
        socket_path: str = '',
        api_version: str = '',
        transport: Optional[httpx.AsyncBaseTransport] = None,
        base_url: Optional[str] = None,
    ) -> None:
        self.socket_path = socket_path or DOCKER_SOCKET
        self.api_version = api_version or DOCKER_API_VERSION
        self._transport = transport
        self._base_url = base_url or 'http://docker'

    def _client(self) -> httpx.AsyncClient:
        if self._transport is not None:
            transport = self._transport
        else:
            transport = httpx.AsyncHTTPTransport(uds=self.socket_path)
        return httpx.AsyncClient(base_url=self._base_url, transport=transport, timeout=30)

    async def _request(self, method: str, path: str, payload: Any = None) -> Any:
        url = f'/{self.api_version}{path}'
        try:
            async with self._client() as client:
                response = await client.request(method, url, json=payload)
        except httpx.HTTPError as exc:
            raise DockerError(f'Docker 不可达: {exc}') from exc

        if response.status_code >= 400:
            detail = response.text
            try:
                detail = response.json().get('message') or detail
            except json.JSONDecodeError:
                pass
            raise DockerError(f'Docker {response.status_code}: {detail}', response.status_code)

        if not response.content:
            return None
        try:
            return response.json()
        except json.JSONDecodeError:
            return response.text

    # -- 探测 ---------------------------------------------------------

    async def ping(self) -> bool:
        try:
            await self._request('GET', '/_ping')
            return True
        except DockerError:
            return False

    async def version(self) -> dict:
        return await self._request('GET', '/version')

    # -- 容器 ---------------------------------------------------------

    async def create_container(self, name: str, body: dict) -> str:
        # name 走 query string，body 保持纯创建参数，避免把 name 混进配置里
        data = await self._request('POST', f'/containers/create?name={name}', body)
        container_id = (data or {}).get('Id')
        if not container_id:
            raise DockerError('创建容器未返回 Id')
        return container_id

    async def start_container(self, container_id: str) -> None:
        await self._request('POST', f'/containers/{container_id}/start')

    async def stop_container(self, container_id: str, timeout: int = 10) -> None:
        try:
            await self._request('POST', f'/containers/{container_id}/stop?t={timeout}')
        except DockerError as exc:
            # 已经停了的容器再停会返回 304，视为成功
            if exc.status not in (304, 404):
                raise

    async def remove_container(self, container_id: str, force: bool = True) -> None:
        try:
            await self._request('DELETE', f'/containers/{container_id}?force={str(force).lower()}&v=true')
        except DockerError as exc:
            if exc.status != 404:
                raise

    async def inspect_container(self, container_id: str) -> dict:
        return await self._request('GET', f'/containers/{container_id}/json')

    async def list_containers(self, labels: Optional[dict[str, str]] = None) -> list[dict]:
        filters = ''
        if labels:
            encoded = json.dumps({'label': [f'{k}={v}' for k, v in labels.items()]})
            filters = f'&filters={httpx.QueryParams({"filters": encoded})["filters"]}'
        return await self._request('GET', f'/containers/json?all=true{filters}') or []

    # -- 卷 -----------------------------------------------------------

    async def create_volume(self, name: str, labels: Optional[dict[str, str]] = None) -> str:
        data = await self._request('POST', '/volumes/create', {'Name': name, 'Labels': labels or {}})
        return (data or {}).get('Name') or name

    async def remove_volume(self, name: str) -> None:
        try:
            await self._request('DELETE', f'/volumes/{name}?force=true')
        except DockerError as exc:
            if exc.status != 404:
                raise

    async def list_volumes(self, labels: Optional[dict[str, str]] = None) -> list[dict]:
        filters = ''
        if labels:
            encoded = json.dumps({'label': [f'{k}={v}' for k, v in labels.items()]})
            filters = f'?filters={httpx.QueryParams({"filters": encoded})["filters"]}'
        data = await self._request('GET', f'/volumes{filters}')
        return (data or {}).get('Volumes') or []

    # -- 网络 ---------------------------------------------------------

    async def ensure_network(self, name: str, internal: bool = True) -> str:
        """内部网络：容器之间通，但默认不出网。已存在则直接返回。"""

        try:
            data = await self._request('GET', f'/networks/{name}')
            return (data or {}).get('Id') or name
        except DockerError as exc:
            if exc.status != 404:
                raise

        data = await self._request(
            'POST',
            '/networks/create',
            {
                'Name': name,
                'Driver': 'bridge',
                'Internal': internal,
                'CheckDuplicate': True,
            },
        )
        return (data or {}).get('Id') or name
