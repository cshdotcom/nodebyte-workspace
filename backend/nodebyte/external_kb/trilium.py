"""Trilium（三叶草笔记）适配器：走 ETAPI。

刻意不引入第三方 Trilium SDK —— ETAPI 面很小，自己封一层能控制超时、
错误类型和返回结构，也方便替换成 mock 做测试。

认证是 ETAPI token，直接放 ``Authorization`` 头（**不带 Bearer 前缀**），
这点和 OAuth 习惯不同，容易写错。
"""

from __future__ import annotations

import asyncio
from typing import Any, Optional

import httpx

from nodebyte.env import TRILIUM_API_TOKEN, TRILIUM_BASE_URL, TRILIUM_TIMEOUT
from nodebyte.external_kb.base import ExternalKbError, Item


class TriliumProvider:
    """Trilium ETAPI 的只读适配器。"""

    kind = 'trilium'

    def __init__(
        self,
        base_url: str = '',
        token: str = '',
        timeout: float = 0.0,
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ) -> None:
        self.base_url = (base_url or TRILIUM_BASE_URL).rstrip('/')
        self.token = token or TRILIUM_API_TOKEN
        self.timeout = timeout or TRILIUM_TIMEOUT
        self._transport = transport

    # -- 基础 ---------------------------------------------------------

    def _client(self) -> httpx.AsyncClient:
        if not self.base_url:
            raise ExternalKbError('未配置 Trilium 地址（TRILIUM_BASE_URL）')
        if not self.token:
            raise ExternalKbError('未配置 Trilium token（TRILIUM_API_TOKEN）')
        return httpx.AsyncClient(
            base_url=self.base_url,
            headers={'Authorization': self.token},
            timeout=self.timeout,
            transport=self._transport,
        )

    async def _get(self, path: str) -> Any:
        try:
            async with self._client() as client:
                response = await client.get(path)
        except httpx.HTTPError as exc:
            raise ExternalKbError(f'请求失败: {path}: {exc}') from exc

        if response.status_code == 404:
            raise ExternalKbError(f'节点不存在: {path}')
        if response.status_code != 200:
            raise ExternalKbError(f'Trilium 返回 {response.status_code}: {path}')
        return response.json()

    # -- 适配器接口 ---------------------------------------------------

    async def app_info(self) -> dict:
        payload = await self._get('/etapi/app-info')
        # ETAPI 根节点字段名在不同版本里有差异，这里统一兜底
        if not payload.get('rootNoteId'):
            payload['rootNoteId'] = payload.get('noteId') or payload.get('rootNote') or ''
        return payload

    async def get_item(self, ref: str, include_labels: bool = True) -> Item:
        payload = await self._get(f'/etapi/notes/{ref}')
        labels: tuple[str, ...] = ()
        if include_labels:
            attrs = await self._get(f'/etapi/notes/{ref}/attributes')
            labels = tuple(
                item['name']
                for item in attrs
                if item.get('type') == 'label' and item.get('name')
            )
        parents = payload.get('parentNoteIds') or [None]
        return Item(
            ref=payload['noteId'],
            title=payload.get('title') or '',
            parent_ref=parents[0],
            kind=payload.get('type') or '',
            is_protected=bool(payload.get('isProtected')),
            labels=labels,
        )

    async def children(self, ref: str) -> list[Item]:
        payload = await self._get(f'/etapi/notes/{ref}/children')
        return [
            Item(
                ref=item['noteId'],
                title=item.get('title') or '',
                parent_ref=ref,
                kind=item.get('type') or '',
                is_protected=bool(item.get('isProtected')),
            )
            for item in payload
        ]

    async def content(self, ref: str) -> str:
        try:
            async with self._client() as client:
                response = await client.get(f'/etapi/notes/{ref}/content')
        except httpx.HTTPError as exc:
            raise ExternalKbError(f'读取正文失败: {ref}: {exc}') from exc
        if response.status_code != 200:
            raise ExternalKbError(f'Trilium 返回 {response.status_code}: 正文 {ref}')
        return response.text

    async def path_of(self, ref: str, max_depth: int = 64) -> list[str]:
        chain = [ref]
        current = ref
        for _ in range(max_depth):
            item = await self.get_item(current, include_labels=False)
            parent = item.parent_ref
            if not parent or parent in chain:
                break
            chain.append(parent)
            current = parent
        chain.reverse()
        return chain

    async def walk(
        self,
        root_ref: str,
        *,
        recursive: bool = True,
        limit: int = 500,
        concurrency: int = 4,
    ) -> list[Item]:
        collected: list[Item] = []
        queue: list[str] = [root_ref]
        semaphore = asyncio.Semaphore(max(1, concurrency))

        async def fetch(parent: str) -> list[Item]:
            async with semaphore:
                return await self.children(parent)

        while queue and len(collected) < limit:
            batch, queue = queue, []
            results = await asyncio.gather(*(fetch(item) for item in batch), return_exceptions=True)
            for result in results:
                if isinstance(result, Exception):
                    # 单个子节点失败不该让整棵树失败
                    continue
                for item in result:
                    if len(collected) >= limit:
                        break
                    collected.append(item)
                    if recursive and not item.is_protected:
                        queue.append(item.ref)
        return collected[:limit]
