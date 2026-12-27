"""云盘的纯逻辑：权限、配额、树操作约束。

这些规则如果不单独立出来，就会散落在路由的 if 里，
最后变成"某个入口忘了检查配额"这类漏洞。所以这里只写判断，不碰数据库。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Optional, Sequence

# 权限从低到高：读 < 写 < 管理
PERMISSIONS: tuple[str, ...] = ('read', 'write', 'manage')

_IMPLIED: dict[str, frozenset[str]] = {
    'read': frozenset({'read'}),
    'write': frozenset({'read', 'write'}),
    'manage': frozenset({'read', 'write', 'manage'}),
}

PRINCIPAL_TYPES: tuple[str, ...] = ('user', 'group', 'anyone')

# 名称里禁止出现分隔符与上跳，避免构造出越界路径
_RESERVED = {'', '.', '..'}


class DriveError(ValueError):
    """云盘操作被规则拒绝（对上层表现为 400/403）。"""


class QuotaExceeded(DriveError):
    """超出容量配额。"""

    def __init__(self, used: int, limit: int, incoming: int) -> None:
        super().__init__('容量不足')
        self.used = used
        self.limit = limit
        self.incoming = incoming

    @property
    def remaining(self) -> int:
        return max(0, self.limit - self.used)


def expand(permission: str) -> frozenset[str]:
    try:
        return _IMPLIED[permission]
    except KeyError:
        raise DriveError(f'未知权限: {permission}') from None


@dataclass(frozen=True)
class Grant:
    """一条共享记录。``node_id`` 是共享起点，权限向子树继承。"""

    node_id: str
    principal_type: str
    principal_id: Optional[str]
    permission: str
    expires_at: Optional[int] = None

    def __post_init__(self) -> None:
        if self.principal_type not in PRINCIPAL_TYPES:
            raise DriveError(f'未知主体类型: {self.principal_type}')
        if self.principal_type != 'anyone' and not self.principal_id:
            raise DriveError('user/group 共享必须带主体 id')
        expand(self.permission)

    def active(self, now: int) -> bool:
        return self.expires_at is None or self.expires_at > now

    def matches(self, user_id: str, group_ids: Iterable[str]) -> bool:
        if self.principal_type == 'anyone':
            return True
        if self.principal_type == 'user':
            return self.principal_id == user_id
        return self.principal_id in set(group_ids)


def effective_permissions(
    grants: Sequence[Grant],
    ancestors: Sequence[str],
    user_id: str,
    group_ids: Iterable[str] = (),
    *,
    owner_id: Optional[str] = None,
    is_admin: bool = False,
    now: int = 0,
) -> frozenset[str]:
    """某人对自己可见范围内某节点的最终权限。

    ``ancestors`` 是从根到该节点的 id 链（含自身）：共享放在某一层，
    它下面的整棵子树都继承——这正是"共享一个文件夹"应有的语义。
    """

    if is_admin:
        return frozenset(PERMISSIONS)
    if owner_id is not None and owner_id == user_id:
        return frozenset(PERMISSIONS)

    chain = set(ancestors)
    groups = set(group_ids)
    result: set[str] = set()
    for grant in grants:
        if grant.node_id not in chain:
            continue
        if not grant.active(now):
            continue
        if grant.matches(user_id, groups):
            result |= expand(grant.permission)
    return frozenset(result)


def require(permissions: frozenset[str], need: str) -> None:
    if need not in permissions:
        raise DriveError(f'需要 {need} 权限')


def check_quota(used: int, incoming: int, limit: int) -> None:
    """写入前必须调用：``limit <= 0`` 视为不限额。"""

    if incoming < 0:
        raise DriveError('写入大小不能为负')
    if limit > 0 and used + incoming > limit:
        raise QuotaExceeded(used, limit, incoming)


def resolve_quota(*candidates: Optional[int], default: int) -> int:
    """配额继承：多层都设了取最小，未设则用默认值。"""

    values = [value for value in candidates if value is not None]
    if not values:
        return default
    return min(values)


def sanitize_name(name: str) -> str:
    """校验并归一化节点名。

    只去首尾空白，不做字符替换——替换会让人以为"存进去了"，
    实际上名字已经变了。不合规就直接拒绝。
    """

    cleaned = (name or '').strip()
    if cleaned in _RESERVED:
        raise DriveError('名称不能为空')
    if '/' in cleaned or '\\' in cleaned or '\x00' in cleaned:
        raise DriveError('名称不能包含路径分隔符')
    if len(cleaned) > 255:
        raise DriveError('名称过长（最多 255 字符）')
    return cleaned


def would_cycle(node_id: str, new_parent_id: Optional[str], parent_chain: Sequence[str]) -> bool:
    """把节点移动到自己的子树里会造成环，必须拦住。

    ``parent_chain`` 是目标父节点的祖先链（含自身）。
    """

    if new_parent_id is None:
        return False
    if new_parent_id == node_id:
        return True
    return node_id in parent_chain


def normalize_sort(sort: str) -> str:
    """只允许白名单字段排序，避免拼接出任意 SQL。"""

    allowed = {'name', 'size', 'created_at', 'updated_at'}
    key = (sort or '').lstrip('-')
    if key not in allowed:
        raise DriveError(f'不支持的排序字段: {sort}')
    return f'-{key}' if (sort or '').startswith('-') else key
