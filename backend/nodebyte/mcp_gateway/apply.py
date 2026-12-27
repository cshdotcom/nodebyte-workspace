"""把工具结果按策略"内联或落盘"，供 MCP 调用链复用。

逻辑全在纯函数里，方便单测；真正的读写只在 ``spool`` 里发生一次。
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from nodebyte.mcp_gateway.policy import McpDefaults
from nodebyte.mcp_gateway.spool import decode_media, spool, wrap_result


def workspace_root() -> Path:
    """用户工作区根目录。未配置时退到数据目录，绝不使用进程当前目录。"""

    for name in ('WORKSPACE_DIR', 'USER_WORKSPACE_DIR'):
        value = os.getenv(name, '').strip()
        if value:
            return Path(value)
    data_dir = os.getenv('DATA_DIR', '').strip()
    return Path(data_dir) / 'workspaces' if data_dir else Path('/app/backend/data/workspaces')


def offload_files(
    files: list[dict],
    *,
    workspace: Path,
    policy: McpDefaults,
    server: str = 'tool',
    tool: str = 'result',
) -> tuple[list[dict], list[dict]]:
    """把 ``data:`` 形式的图片/附件写进工作区，返回（保留的、落盘的）。

    图片不回传 base64：一个 2MB 的截图 base64 后约 2.7MB，足够把上下文
    挤掉大半；改成文件路径，模型要看再读。
    """

    kept: list[dict] = []
    offloaded: list[dict] = []
    for item in files or []:
        url = (item or {}).get('url') or ''
        if not url.startswith('data:'):
            kept.append(item)
            continue
        if not policy.offload_media:
            kept.append(item)
            continue
        raw = decode_media(url)
        if raw is None:
            kept.append(item)
            continue
        kind = 'image' if url.startswith('data:image') else 'binary'
        saved = spool(
            raw,
            workspace=workspace,
            policy=policy,
            server=server,
            tool=tool,
            kind=kind,
        )
        offloaded.append({**saved.as_dict(), 'type': kind})
    return kept, offloaded


def offload_text(
    result,
    *,
    workspace: Path,
    policy: McpDefaults,
    server: str = 'tool',
    tool: str = 'result',
) -> Optional[dict]:
    """文本/JSON 结果超预算时落盘；未超返回 None 表示照常内联。"""

    if not isinstance(result, (str, bytes)):
        return None
    payload = result if isinstance(result, bytes) else result
    wrapped = wrap_result(
        payload,
        workspace=workspace,
        policy=policy,
        server=server,
        tool=tool,
        kind='json' if isinstance(result, str) and result.lstrip().startswith(('{', '[')) else '',
    )
    return wrapped if wrapped.get('offloaded') else None


def compose_text(result, offloaded_text: Optional[dict], offloaded_media: list[dict]) -> str:
    """把结果与落盘说明拼成最终给模型的一段文字。"""

    text = result if isinstance(result, str) else str(result)
    parts = [text]
    if offloaded_text:
        parts.append(offloaded_text['stub'])
    for item in offloaded_media:
        parts.append(
            f'[附件已落盘] {item["kind"]}，{item["size"]} 字节，路径 {item["path"]}。'
            f'需要时读取该文件，不要凭猜测描述其内容。'
        )
    return '\n\n'.join(part for part in parts if part)
