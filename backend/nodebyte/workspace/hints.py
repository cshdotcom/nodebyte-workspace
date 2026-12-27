"""文件可读性判定：哪些文件能直接读，哪些必须用工具或转换。

为什么系统要主动说这件事：

* 模型对 ``.docx``/``.pdf``/``.xlsx`` 直接"读"出来的往往是压缩包里的
  二进制乱码，然后开始编内容——比报错更糟；
* 图片给文本模型读也是同类问题，它看不到像素却会描述；
* 所以工作区里每个文件都附带一条"怎么读"的说明，并且在提示词里显式列出
  "禁止直接读"的清单。

判定只依赖扩展名与少量魔数，不做内容解析，保证零依赖、可离线单测。
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Iterable, Optional

# 读取方式
DIRECT = 'direct'  # 纯文本，直接读
CONVERT = 'convert'  # 需要转换后再读
TOOL = 'tool'  # 需要专用工具
VISION = 'vision'  # 需要视觉/多模态能力
ARCHIVE = 'archive'  # 先解包


@dataclass(frozen=True)
class Hint:
    mode: str
    reader: str  # 建议调用的工具/技能名，空表示直接读
    note: str

    @property
    def readable_directly(self) -> bool:
        return self.mode == DIRECT

    def as_dict(self) -> dict:
        return {
            'mode': self.mode,
            'reader': self.reader,
            'note': self.note,
            'readable_directly': self.readable_directly,
        }


_DIRECT_EXT = {
    '.txt', '.md', '.markdown', '.rst', '.log', '.csv', '.tsv', '.json', '.jsonl',
    '.yaml', '.yml', '.toml', '.ini', '.cfg', '.conf', '.env', '.xml', '.html',
    '.htm', '.css', '.scss', '.js', '.jsx', '.ts', '.tsx', '.vue', '.svelte',
    '.py', '.rb', '.go', '.rs', '.java', '.kt', '.kts', '.c', '.h', '.cpp', '.hpp',
    '.cs', '.php', '.swift', '.m', '.sh', '.bash', '.zsh', '.ps1', '.sql', '.graphql',
    '.gitignore', '.dockerignore', '.editorconfig', '.patch', '.diff', '.srt', '.vtt',
}

# 扩展名 → (mode, reader, note)
_SPECIAL: dict[str, tuple[str, str, str]] = {
    # 办公文档：本质是 zip + XML
    '.pdf': (CONVERT, 'pdf', 'PDF 不能直接读，先用 PDF 技能抽正文/按页取图'),
    '.docx': (CONVERT, 'word', 'docx 是压缩包，用 Word 技能或 docx 转文本后再读'),
    '.doc': (CONVERT, 'word', '老版 doc 需先转换（libreoffice --convert-to docx）'),
    '.xlsx': (CONVERT, 'sheet', 'xlsx 用表格技能读取，别当二进制读'),
    '.xls': (CONVERT, 'sheet', '老版 xls 需先转换再读'),
    '.pptx': (CONVERT, 'ppt', 'pptx 用幻灯片技能读取，逐页文本/备注'),
    '.ppt': (CONVERT, 'ppt', '老版 ppt 需先转换再读'),
    '.odt': (CONVERT, 'word', 'ODF 文档需转换后读'),
    '.ods': (CONVERT, 'sheet', 'ODF 表格需转换后读'),
    '.epub': (CONVERT, 'convert', 'epub 先解包或转文本'),
    '.rtf': (CONVERT, 'convert', 'RTF 先转纯文本'),
    # 图片/音视频：需要视觉或媒体能力
    '.png': (VISION, 'vision', '图片需要视觉能力查看，不要用文本读'),
    '.jpg': (VISION, 'vision', '图片需要视觉能力查看，不要用文本读'),
    '.jpeg': (VISION, 'vision', '图片需要视觉能力查看，不要用文本读'),
    '.gif': (VISION, 'vision', '动图需要视觉能力，或用抽帧工具'),
    '.webp': (VISION, 'vision', '图片需要视觉能力查看'),
    '.bmp': (VISION, 'vision', '图片需要视觉能力查看'),
    '.svg': (DIRECT, '', 'SVG 是文本，可直接读；要看效果需渲染'),
    '.heic': (VISION, 'vision', 'HEIC 需先转码为 png/jpg 再查看'),
    '.mp3': (TOOL, 'audio', '音频需转写工具出文字，不能直接读'),
    '.wav': (TOOL, 'audio', '音频需转写工具出文字'),
    '.m4a': (TOOL, 'audio', '音频需转写工具出文字'),
    '.flac': (TOOL, 'audio', '音频需转写工具出文字'),
    '.mp4': (TOOL, 'video', '视频需抽帧或转写，不能直接读'),
    '.mov': (TOOL, 'video', '视频需抽帧或转写'),
    '.mkv': (TOOL, 'video', '视频需抽帧或转写'),
    # 压缩包：先解再读
    '.zip': (ARCHIVE, 'unzip', '先解包，再逐个按类型读'),
    '.tar': (ARCHIVE, 'tar', '先解包，再逐个按类型读'),
    '.gz': (ARCHIVE, 'gzip', '先解压，再按类型读'),
    '.tgz': (ARCHIVE, 'tar', '先解包，再按类型读'),
    '.bz2': (ARCHIVE, 'bzip2', '先解压'),
    '.xz': (ARCHIVE, 'xz', '先解压'),
    '.7z': (ARCHIVE, '7z', '需 7z 解包后读'),
    '.rar': (ARCHIVE, 'unrar', '需 unrar 解包后读'),
    '.apk': (ARCHIVE, 'unzip', 'APK 是 zip，解包后看 AndroidManifest 等'),
    '.jar': (ARCHIVE, 'unzip', 'JAR 是 zip，解包后读'),
    '.whl': (ARCHIVE, 'unzip', 'wheel 是 zip，解包后读'),
    # 数据库与二进制
    '.db': (TOOL, 'sqlite', '用 sqlite 工具查表和行，不要按文本读'),
    '.sqlite': (TOOL, 'sqlite', '用 sqlite 工具查询'),
    '.sqlite3': (TOOL, 'sqlite', '用 sqlite 工具查询'),
    '.parquet': (TOOL, 'sheet', 'Parquet 需用表格/数据工具读取'),
    '.pkl': (TOOL, 'convert', 'pickle 需在受控环境反序列化，不要直接读'),
    '.pt': (TOOL, 'convert', '模型权重是二进制，需框架加载'),
    '.onnx': (TOOL, 'convert', '模型权重是二进制，需推理框架'),
    '.so': (TOOL, 'hexdump', '动态库是二进制，需 objdump/readelf'),
    '.dll': (TOOL, 'hexdump', '二进制，需专用工具'),
    '.exe': (TOOL, 'hexdump', '二进制，需专用工具'),
    '.class': (TOOL, 'hexdump', '字节码，需 javap 反编译'),
    '.dex': (TOOL, 'hexdump', 'DEX 字节码，需 baksmali/jadx'),
    '.wasm': (TOOL, 'hexdump', 'WASM 二进制，需 wasm2wat 等工具'),
    '.ttf': (TOOL, 'fonttools', '字体文件需字体工具解析'),
    '.otf': (TOOL, 'fonttools', '字体文件需字体工具解析'),
    '.woff': (TOOL, 'fonttools', '字体文件需字体工具解析'),
    '.woff2': (TOOL, 'fonttools', '字体文件需字体工具解析'),
    '.iso': (TOOL, 'mount', '镜像需挂载或解包'),
    '.img': (TOOL, 'mount', '镜像需挂载或解包'),
}

_BINARY_MAGIC = (
    b'\x7fELF',
    b'MZ',
    b'\x89PNG',
    b'\xff\xd8\xff',
    b'PK\x03\x04',
    b'%PDF',
    b'\x1f\x8b',
    b'GIF8',
    b'RIFF',
    b'\x00asm',
)

_DEFAULT_HINT = Hint(TOOL, 'file', '未知类型，先用 file 命令判断，再决定读取方式')


def extension(name: str) -> str:
    return os.path.splitext(name)[1].lower()


def classify(name: str) -> Hint:
    """按文件名判定读取方式。大小写不敏感。"""

    ext = extension(name)
    if ext in _SPECIAL:
        mode, reader, note = _SPECIAL[ext]
        return Hint(mode, reader, note)
    if ext in _DIRECT_EXT:
        return Hint(DIRECT, '', '文本文件，可直接读')
    return _DEFAULT_HINT


def looks_binary(head: bytes) -> bool:
    """用魔数兜底：扩展名骗人时（.txt 里塞了 PDF）也能认出来。"""

    return any(head.startswith(magic) for magic in _BINARY_MAGIC)


def classify_with_content(name: str, head: Optional[bytes] = None) -> Hint:
    hint = classify(name)
    if head and hint.readable_directly and looks_binary(head):
        return Hint(TOOL, 'file', '扩展名像文本但内容是二进制，先用 file/转换工具确认')
    return hint


def annotate(paths: Iterable[str], sizes: Optional[dict[str, int]] = None) -> list[dict]:
    """给一批文件附上读取方式，供界面与 AI 共用。"""

    result = []
    for path in paths:
        hint = classify(path)
        item = {'path': path, **hint.as_dict()}
        if sizes and path in sizes:
            item['size'] = sizes[path]
        result.append(item)
    return result


def unreadable(paths: Iterable[str]) -> list[dict]:
    """筛出"禁止直接读"的文件，提示词里只列这些，避免噪音。"""

    return [item for item in annotate(paths) if not item['readable_directly']]


def prompt_block(items: list[dict], limit: int = 40) -> str:
    """生成一段可直接塞进系统提示的说明。

    写法上刻意给出"用什么读"，而不是只说"不能读"——后者会让模型干脆跳过文件。
    """

    blocked = [item for item in items if not item['readable_directly']]
    if not blocked:
        return ''

    lines = [
        '以下文件不能直接用读文本的方式打开，必须按标注的方式处理：',
    ]
    for item in blocked[:limit]:
        reader = f'用「{item["reader"]}」' if item['reader'] else ''
        lines.append(f'- {item["path"]}：{reader}（{item["note"]}）')
    if len(blocked) > limit:
        lines.append(f'- 另有 {len(blocked) - limit} 个同类文件未列出，按扩展名同理处理。')
    lines.append('未按标注方式读取所得的内容一律视为不可信，不要据此编造原文。')
    return '\n'.join(lines)


def manifest(paths: Iterable[str], sizes: Optional[dict[str, int]] = None) -> dict:
    """一次给出：全部文件、禁止直读清单、提示词块。"""

    items = annotate(paths, sizes)
    blocked = [item for item in items if not item['readable_directly']]
    return {
        'total': len(items),
        'direct': len(items) - len(blocked),
        'blocked': len(blocked),
        'items': items,
        'unreadable': blocked,
        'prompt_block': prompt_block(items),
    }
