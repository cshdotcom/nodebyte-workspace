"""外部知识库的通用接口。

这里定义"一个外部知识库长什么样"，具体怎么连由各适配器决定
（Trilium 走 ETAPI，以后接 Outline / Confluence / WebDAV 只要再写一个
适配器，权限与界面层完全不用改）。

设计上只要求外部系统提供四件事：列子节点、读节点、读正文、回溯祖先路径。
祖先路径是权限判断的基础——"这个知识库覆盖哪一段"必须能沿树向上验证。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Protocol, Sequence


class ExternalKbError(RuntimeError):
    """外部系统不可用、未配置或返回非预期结构。"""


@dataclass(frozen=True)
class Item:
    """裁剪过的节点结构，只保留本项目会用到的字段。

    ``ref`` 是该外部系统内部的稳定标识：
    Trilium 是 noteId，Confluence 是 pageId，WebDAV 是相对路径。
    """

    ref: str
    title: str
    parent_ref: Optional[str] = None
    kind: str = ''
    is_protected: bool = False
    labels: tuple[str, ...] = ()

    @property
    def is_text(self) -> bool:
        """能否作为可读文档喂给检索。"""

        return self.kind in ('text', 'code', 'markdown', 'html', 'page', 'file')


class Provider(Protocol):
    """适配器契约。所有方法都是异步的，因为外部调用一律走网络。"""

    kind: str

    async def app_info(self) -> dict:
        """连通性探测，返回版本等元信息。"""

    async def get_item(self, ref: str, include_labels: bool = True) -> Item:
        """读单个节点。"""

    async def children(self, ref: str) -> list[Item]:
        """列直接子节点。"""

    async def content(self, ref: str) -> str:
        """读节点正文。"""

    async def path_of(self, ref: str, max_depth: int = 64) -> list[str]:
        """从根到该节点的 ref 链（含自身）。"""

    async def walk(
        self,
        root_ref: str,
        *,
        recursive: bool = True,
        limit: int = 500,
        concurrency: int = 4,
    ) -> list[Item]:
        """遍历子树，必须有上限。"""


def in_path(path: Sequence[str], root_ref: str, recursive: bool) -> bool:
    """通用范围判断：递归看链上是否出现根，非递归只认直接子节点。"""

    if not path:
        return False
    if recursive:
        return root_ref in path
    if path[-1] == root_ref:
        return True
    return len(path) >= 2 and path[-2] == root_ref
