"""外部知识库的范围与权限模型（与具体后端无关）。

这一层是纯逻辑，不碰网络也不碰数据库，便于把"谁能看哪一段树"
写成可测的规则。它要解决三个问题：

1. **范围**：知识库绑定的不是"整个外部系统"，而是某个节点及其子树，
   可以只取一层，也可以按标签过滤；
2. **权限**：授权发生在知识库这一层，但判断时要能回答"这条笔记在不在
   我的可读范围里"，所以先算权限，再用路径判断归属；
3. **继承**：上级授权自动覆盖子级，写权限隐含读权限，避免给一棵树逐条
   打授权。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Optional, Sequence

# 权限从低到高：ai_read 允许喂给模型，read 允许人读，write 允许改绑定与授权
PERMISSIONS: tuple[str, ...] = ('read', 'write', 'ai_read', 'admin')

# 蕴含关系：write 者必然能 read；admin 拥有一切
_IMPLIED: dict[str, frozenset[str]] = {
    'read': frozenset({'read'}),
    'write': frozenset({'read', 'write'}),
    'ai_read': frozenset({'read', 'ai_read'}),
    'admin': frozenset({'read', 'write', 'ai_read', 'admin'}),
}

PRINCIPAL_TYPES: tuple[str, ...] = ('user', 'group', 'anyone')


def expand(permission: str) -> frozenset[str]:
    """把单个权限展开成它蕴含的权限集合。未知权限直接报错，避免静默失效。"""

    try:
        return _IMPLIED[permission]
    except KeyError:
        raise ValueError(f'未知权限: {permission}') from None


@dataclass(frozen=True)
class Grant:
    """一条授权记录：谁、对哪个知识库、拿到什么权限。"""

    principal_type: str
    principal_id: Optional[str]
    permission: str

    def __post_init__(self) -> None:
        if self.principal_type not in PRINCIPAL_TYPES:
            raise ValueError(f'未知主体类型: {self.principal_type}')
        if self.principal_type != 'anyone' and not self.principal_id:
            raise ValueError('user/group 授权必须带主体 id')
        expand(self.permission)

    def matches(self, user_id: str, group_ids: Iterable[str]) -> bool:
        if self.principal_type == 'anyone':
            return True
        if self.principal_type == 'user':
            return self.principal_id == user_id
        return self.principal_id in set(group_ids)


def effective_permissions(
    grants: Sequence[Grant],
    user_id: str,
    group_ids: Iterable[str] = (),
    *,
    is_admin: bool = False,
) -> frozenset[str]:
    """算出某人对一个知识库的最终权限。

    全局管理员不受绑定限制；其余人按命中授权的并集展开。
    """

    if is_admin:
        return frozenset(PERMISSIONS)

    result: set[str] = set()
    groups = set(group_ids)
    for grant in grants:
        if grant.matches(user_id, groups):
            result |= expand(grant.permission)
    return frozenset(result)


@dataclass(frozen=True)
class Scope:
    """知识库绑定的根范围（Trilium 是 noteId，别家是各自的节点 id）。"""

    root_ref: str
    recursive: bool = True
    include_labels: tuple[str, ...] = ()
    exclude_labels: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.root_ref:
            raise ValueError('知识库必须绑定一个 root_ref')
        overlap = set(self.include_labels) & set(self.exclude_labels)
        if overlap:
            raise ValueError(f'标签不能同时出现在包含与排除里: {sorted(overlap)}')

    def accepts_labels(self, labels: Iterable[str]) -> bool:
        """按标签过滤：包含项要求全中，排除项命中即淘汰。"""

        own = set(labels)
        if any(label not in own for label in self.include_labels):
            return False
        if any(label in own for label in self.exclude_labels):
            return False
        return True


def in_scope(ancestor_ids: Sequence[str], scope: Scope) -> bool:
    """判断一条笔记是否落在范围内。

    ``ancestor_ids`` 是从根到该笔记的 noteId 链（含自身）。
    - 递归范围：scope.root_ref 出现在链上即可；
    - 非递归范围：必须是 scope.root_ref 的直接子节点或它本身。
    """

    if not ancestor_ids:
        return False
    if scope.recursive:
        return scope.root_ref in ancestor_ids

    if ancestor_ids[-1] == scope.root_ref:
        return True
    return len(ancestor_ids) >= 2 and ancestor_ids[-2] == scope.root_ref


@dataclass
class ScopeView:
    """给前端的"这个知识库覆盖了什么"摘要。"""

    scope: Scope
    note_count: int = 0
    sample_titles: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            'root_ref': self.scope.root_ref,
            'recursive': self.scope.recursive,
            'include_labels': list(self.scope.include_labels),
            'exclude_labels': list(self.scope.exclude_labels),
            'note_count': self.note_count,
            'sample_titles': list(self.sample_titles),
        }


def can_manage(permissions: frozenset[str]) -> bool:
    """能改绑定/发授权的人：admin 或 write。"""

    return 'admin' in permissions or 'write' in permissions


def can_ai_read(permissions: frozenset[str]) -> bool:
    """能被模型检索的条件：显式 ai_read 或 admin。"""

    return 'admin' in permissions or 'ai_read' in permissions
