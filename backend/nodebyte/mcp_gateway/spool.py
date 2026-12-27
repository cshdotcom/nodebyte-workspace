"""把第三方 MCP 的大结果落到工作区，上下文里只留摘要。

规则：

* 超过内联预算 → 写到 ``<user_workspace>/mcp/<server>/<YYYY-MM-DD>/<hash8>-<name>``；
* 图片/音频/视频/PDF 不管大小，一律落盘（base64 比原文更占上下文）；
* 文件名来自内容哈希，同样的结果重复出现不会写第二份；
* 返回给模型的是"文件路径 + 大小 + 预览"，并明确告诉它用读文件工具按需读。

这样"防止大文件吃掉上下文"就成了一条默认行为，而不是指望每个工具守规矩。
"""

from __future__ import annotations

import base64
import hashlib
import os
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from nodebyte.mcp_gateway.policy import McpDefaults

_SAFE = re.compile(r'[^A-Za-z0-9._-]+')
_MEDIA_SUFFIX = {
    'image': '.png',
    'audio': '.wav',
    'video': '.mp4',
    'pdf': '.pdf',
}


class SpoolError(RuntimeError):
    """落盘失败（权限、磁盘满、超上限）。"""


def safe_name(name: str, limit: int = 60) -> str:
    cleaned = _SAFE.sub('-', (name or '').strip()).strip('-._') or 'result'
    return cleaned[:limit]


def sniff_kind(declared: str, payload: str | bytes) -> str:
    """确定结果类型：优先用调用方声明的，其次按内容认。"""

    if declared:
        return declared
    if isinstance(payload, bytes):
        return 'binary'
    text = payload[:200].lstrip()
    if text.startswith('data:image/'):
        return 'image'
    if text.startswith('{') or text.startswith('['):
        return 'json'
    return 'text'


@dataclass
class Spooled:
    path: str  # 绝对路径
    rel_path: str  # 相对用户工作区
    size: int
    kind: str
    preview: str
    offloaded: bool = True

    def as_stub(self) -> str:
        """给模型看的说明，故意写清"别猜内容，去读文件"。"""

        return (
            f'[工具结果已落盘] 类型 {self.kind}，大小 {human_size(self.size)}，'
            f'路径 {self.rel_path}。内容没有放进上下文：需要时用读取文件的工具打开它，'
            f'不要凭猜测复述内容。'
            + (f'\n预览（截断）：{self.preview}' if self.preview else '')
        )

    def as_dict(self) -> dict:
        return {
            'offloaded': True,
            'kind': self.kind,
            'path': self.rel_path,
            'abs_path': self.path,
            'size': self.size,
            'preview': self.preview,
            'stub': self.as_stub(),
        }


def human_size(size: int) -> str:
    units = ('B', 'KB', 'MB', 'GB')
    value = float(size)
    for unit in units:
        if value < 1024 or unit == units[-1]:
            return f'{value:.0f}{unit}' if unit == 'B' else f'{value:.1f}{unit}'
        value /= 1024
    return f'{size}B'


def decode_media(text: str) -> Optional[bytes]:
    """``data:image/png;base64,....`` → 原始字节；不是 data URL 返回 None。"""

    if not text.startswith('data:'):
        return None
    try:
        head, payload = text.split(',', 1)
    except ValueError:
        return None
    if ';base64' not in head:
        return None
    try:
        return base64.b64decode(payload, validate=False)
    except Exception:
        return None


def _suffix_from_data_url(text: str) -> str:
    head = text[:64].split(',', 1)[0]
    if '/' in head:
        subtype = head.split('/', 1)[1].split(';', 1)[0]
        if subtype in ('png', 'jpeg', 'jpg', 'webp', 'gif'):
            return '.jpg' if subtype == 'jpeg' else f'.{subtype}'
    return '.bin'


def should_offload(kind: str, payload: str | bytes, policy: McpDefaults) -> bool:
    budget = policy.inline_budget(kind)
    if budget == 0:
        return True
    size = len(payload.encode('utf-8')) if isinstance(payload, str) else len(payload)
    return size > budget


def spool(
    payload: str | bytes,
    *,
    workspace: str | Path,
    policy: Optional[McpDefaults] = None,
    server: str = 'mcp',
    tool: str = 'result',
    kind: str = '',
) -> Spooled:
    """把结果写进工作区，返回可用于回填给模型的摘要。"""

    policy = policy or McpDefaults()
    kind = sniff_kind(kind, payload)

    raw: bytes
    if isinstance(payload, str):
        decoded = decode_media(payload)
        if decoded is not None:
            raw = decoded
            suffix = _suffix_from_data_url(payload)
        else:
            raw = payload.encode('utf-8')
            suffix = '.json' if kind == 'json' else '.txt'
    else:
        raw = payload
        suffix = _MEDIA_SUFFIX.get(kind, '.bin')

    if len(raw) > policy.max_file_mb * 1024 * 1024:
        raise SpoolError(f'结果 {human_size(len(raw))} 超过单文件上限 {policy.max_file_mb}MB')

    digest = hashlib.sha256(raw).hexdigest()[:12]
    day = time.strftime('%Y-%m-%d', time.gmtime())
    folder = Path(workspace) / policy.workspace_dir / safe_name(server, 40) / day
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise SpoolError(f'无法创建工作区目录: {exc}') from exc

    filename = f'{digest}-{safe_name(tool, 40)}{suffix}'
    path = folder / filename
    if not path.exists():
        try:
            path.write_bytes(raw)
        except OSError as exc:
            raise SpoolError(f'写入失败: {exc}') from exc

    preview = ''
    if policy.preview_chars and kind not in ('image', 'audio', 'video'):
        try:
            text = raw.decode('utf-8', errors='replace')
        except Exception:
            text = ''
        preview = text[: policy.preview_chars]

    rel = os.path.relpath(path, Path(workspace))
    return Spooled(
        path=str(path),
        rel_path=rel.replace(os.sep, '/'),
        size=len(raw),
        kind=kind,
        preview=preview,
    )


def wrap_result(
    payload: str | bytes,
    *,
    workspace: str | Path,
    policy: Optional[McpDefaults] = None,
    server: str = 'mcp',
    tool: str = 'result',
    kind: str = '',
) -> dict:
    """统一入口：该内联就内联，该落盘就落盘，返回给上层一个 dict。

    小结果原样返回（``offloaded=False``），大结果返回摘要；调用方不用自己判断。
    """

    policy = policy or McpDefaults()
    resolved = sniff_kind(kind, payload)
    if not should_offload(resolved, payload, policy):
        text = payload if isinstance(payload, str) else payload.decode('utf-8', errors='replace')
        return {'offloaded': False, 'kind': resolved, 'content': text, 'size': len(text)}

    spooled = spool(
        payload,
        workspace=workspace,
        policy=policy,
        server=server,
        tool=tool,
        kind=resolved,
    )
    return spooled.as_dict()


def cleanup(workspace: str | Path, policy: Optional[McpDefaults] = None) -> int:
    """按保留天数清理过期落盘文件，返回删除数量。``retention_days=0`` 不清理。"""

    policy = policy or McpDefaults()
    if policy.retention_days <= 0:
        return 0
    root = Path(workspace) / policy.workspace_dir
    if not root.exists():
        return 0
    cutoff = time.time() - policy.retention_days * 86400
    removed = 0
    for path in root.rglob('*'):
        if not path.is_file():
            continue
        try:
            if path.stat().st_mtime < cutoff:
                path.unlink()
                removed += 1
        except OSError:
            continue
    return removed


def list_spooled(workspace: str | Path, policy: Optional[McpDefaults] = None) -> list[dict]:
    """给界面用的落盘清单，按时间倒序。"""

    policy = policy or McpDefaults()
    root = Path(workspace) / policy.workspace_dir
    if not root.exists():
        return []
    items = []
    for path in root.rglob('*'):
        if not path.is_file():
            continue
        try:
            stat = path.stat()
        except OSError:
            continue
        items.append(
            {
                'path': os.path.relpath(path, Path(workspace)).replace(os.sep, '/'),
                'size': stat.st_size,
                'modified': int(stat.st_mtime),
                'server': path.parent.parent.name,
            }
        )
    items.sort(key=lambda item: item['modified'], reverse=True)
    return items
