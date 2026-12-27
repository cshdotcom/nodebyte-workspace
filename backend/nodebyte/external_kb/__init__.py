"""外部知识库：把外部系统的一段子树挂成知识库。

当前内置 Trilium（ETAPI）适配器；新增后端只需实现 ``Provider`` 契约
并在 ``registry`` 里注册，路由与权限层不用改。
"""

from nodebyte.external_kb.base import ExternalKbError, Item, Provider, in_path
from nodebyte.external_kb.scopes import (
    PERMISSIONS,
    Grant,
    Scope,
    can_ai_read,
    can_manage,
    effective_permissions,
    expand,
    in_scope,
)

__all__ = [
    'PERMISSIONS',
    'ExternalKbError',
    'Grant',
    'Item',
    'Provider',
    'Scope',
    'can_ai_read',
    'can_manage',
    'effective_permissions',
    'expand',
    'in_path',
    'in_scope',
]
