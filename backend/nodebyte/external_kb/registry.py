"""外部知识库适配器注册表。

新增一个后端 = 写一个满足 ``Provider`` 的类 + 在这里注册一行，
权限、界面、路由都不用动。

凭据不落库：库里只存 ``credential`` 名字，真实 token 从环境变量取。
``EXTERNAL_KB_CREDENTIALS`` 是一个 JSON：``{"名字": {"endpoint": "...", "token": "..."}}``。
好处是备份数据库不会把 token 一起带走。
"""

from __future__ import annotations

import json
from typing import Any, Callable

from nodebyte.env import (
    EXTERNAL_KB_CREDENTIALS,
    EXTERNAL_KB_DEFAULT_PROVIDER,
    TRILIUM_API_TOKEN,
    TRILIUM_BASE_URL,
)
from nodebyte.external_kb.base import ExternalKbError, Provider
from nodebyte.external_kb.trilium import TriliumProvider

# 已支持的适配器：kind -> 构造函数
_FACTORIES: dict[str, Callable[..., Provider]] = {
    'trilium': TriliumProvider,
}


def supported() -> list[str]:
    return sorted(_FACTORIES)


def _credentials() -> dict[str, dict[str, Any]]:
    raw = (EXTERNAL_KB_CREDENTIALS or '').strip()
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ExternalKbError(f'EXTERNAL_KB_CREDENTIALS 不是合法 JSON: {exc}') from exc
    if not isinstance(parsed, dict):
        raise ExternalKbError('EXTERNAL_KB_CREDENTIALS 必须是对象')
    return {str(k): (v if isinstance(v, dict) else {}) for k, v in parsed.items()}


def build(
    provider: str = '',
    *,
    endpoint: str = '',
    credential: str = '',
    **kwargs: Any,
) -> Provider:
    """按名字造一个适配器。

    参数优先级：显式 endpoint/credential > 环境变量里的凭据 > 全局默认。
    """

    kind = (provider or EXTERNAL_KB_DEFAULT_PROVIDER or 'trilium').strip().lower()
    factory = _FACTORIES.get(kind)
    if factory is None:
        raise ExternalKbError(f'不支持的外部知识库类型: {kind}（可用: {", ".join(supported())}）')

    creds = _credentials().get(credential, {}) if credential else {}
    resolved_endpoint = endpoint or creds.get('endpoint') or TRILIUM_BASE_URL
    resolved_token = creds.get('token') or TRILIUM_API_TOKEN

    return factory(base_url=resolved_endpoint, token=resolved_token, **kwargs)
