"""第三方 MCP 的默认策略。

这里只放"管理员能定的规则"，不碰具体 MCP 协议实现：

* 哪些服务器默认启用、工具是否要先审批；
* 单次返回多少字节以内直接进上下文，超过就落盘；
* 落盘的根目录、保留天数、单个文件上限。

为什么要设上限：一次 ``read_file`` 或一张图，base64 之后能把整个上下文
吃光，模型随后就开始丢前文。默认把大结果搬进工作区，让模型按需再读，
这是"省上下文"最有效的一刀。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


class McpPolicyError(ValueError):
    """策略非法。"""


@dataclass(frozen=True)
class McpDefaults:
    # 直接塞进上下文的上限：超过就落盘，只留摘要
    max_inline_bytes: int = 16 * 1024
    max_inline_chars: int = 8000
    # 图片、音频、PDF 一律落盘，不把 base64 塞进上下文
    offload_media: bool = True
    # 落盘目录（相对用户工作区）
    workspace_dir: str = 'mcp'
    # 单个落盘文件上限，防止一次写爆磁盘
    max_file_mb: int = 256
    # 保留天数，0 = 永久保留
    retention_days: int = 14
    # 默认启用的服务器（空表示全部走审批后启用）
    enabled_servers: tuple[str, ...] = ()
    # 新接入的第三方服务器默认要管理员审批
    require_approval: bool = True
    # 默认调用超时（秒）
    default_timeout: int = 60
    # 摘要里保留多少字符给模型做判断
    preview_chars: int = 600

    def __post_init__(self) -> None:
        if self.max_inline_bytes < 0 or self.max_inline_chars < 0:
            raise McpPolicyError('内联上限不能为负')
        if not 1 <= self.max_file_mb <= 4096:
            raise McpPolicyError('max_file_mb 需在 1–4096 之间')
        if not 0 <= self.retention_days <= 3650:
            raise McpPolicyError('retention_days 需在 0–3650 之间')
        if not 1 <= self.default_timeout <= 600:
            raise McpPolicyError('default_timeout 需在 1–600 秒之间')
        if not 0 <= self.preview_chars <= 4000:
            raise McpPolicyError('preview_chars 需在 0–4000 之间')
        if self.workspace_dir.startswith(('/', '..')) or '..' in self.workspace_dir.split('/'):
            raise McpPolicyError('workspace_dir 必须是工作区内的相对路径')

    def as_dict(self) -> dict:
        return {
            'max_inline_bytes': self.max_inline_bytes,
            'max_inline_chars': self.max_inline_chars,
            'offload_media': self.offload_media,
            'workspace_dir': self.workspace_dir,
            'max_file_mb': self.max_file_mb,
            'retention_days': self.retention_days,
            'enabled_servers': list(self.enabled_servers),
            'require_approval': self.require_approval,
            'default_timeout': self.default_timeout,
            'preview_chars': self.preview_chars,
        }

    @classmethod
    def from_dict(cls, payload: Optional[dict]) -> 'McpDefaults':
        if not payload:
            return cls()
        kwargs: dict = {}
        ints = (
            'max_inline_bytes',
            'max_inline_chars',
            'max_file_mb',
            'retention_days',
            'default_timeout',
            'preview_chars',
        )
        for name in ints:
            if name in payload:
                value = payload[name]
                if not isinstance(value, int) or isinstance(value, bool):
                    raise McpPolicyError(f'{name} 必须是整数')
                kwargs[name] = value
        for name in ('offload_media', 'require_approval'):
            if name in payload:
                kwargs[name] = bool(payload[name])
        if 'workspace_dir' in payload:
            value = payload['workspace_dir']
            if not isinstance(value, str):
                raise McpPolicyError('workspace_dir 必须是字符串')
            kwargs['workspace_dir'] = value.strip().strip('/')
        if 'enabled_servers' in payload:
            value = payload['enabled_servers']
            if not isinstance(value, list) or not all(isinstance(i, str) for i in value):
                raise McpPolicyError('enabled_servers 必须是字符串数组')
            kwargs['enabled_servers'] = tuple(value)
        return cls(**kwargs)

    def inline_budget(self, kind: str) -> int:
        """按结果类型给内联预算；媒体恒为 0（全落盘）。"""

        if kind in ('image', 'audio', 'video', 'pdf') and self.offload_media:
            return 0
        return self.max_inline_bytes
