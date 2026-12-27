"""AI 与用户共用的浏览器动作集。

一条原则：**动作只有一个入口**。
用户点画面上的按钮、AI 调工具，最终都走 `BrowserTools.call()`，因此控制权
租约、审计、坐标换算、截图缩放只需要在一个地方做对，不会出现「用户路径有校验、
AI 路径没有」这种漏洞。

坐标一律用 CSS 像素（也就是页面坐标系），设备像素比在驱动侧处理：
前端传来的坐标是「画面里的位置 / 缩放比」，AI 传来的坐标来自它看到的截图，
两者都先归一到页面坐标，才不会在 2x 屏上点偏一半。
"""

from __future__ import annotations

import base64
import io
import time
from dataclasses import dataclass, field

from .cdp import CDP, CDPCommandError, CDPError
from .frames import FrameHub
from .lease import AI, USER, AuditLog, Lease, LeaseError

try:  # 截图缩放是可选的：没有 Pillow 也能跑，只是把原图直接给出去
    from PIL import Image
except Exception:  # pragma: no cover - 环境缺 Pillow 时走直通分支
    Image = None  # type: ignore


INLINE_LIMIT = 512 * 1024  # 单张图内联上限，超过就降质重编码
MAX_WIDTH = 1280


class ToolDenied(Exception):
    """当前操作方没有控制权，或参数非法。"""


@dataclass
class ToolSpec:
    name: str
    summary: str
    input_action: bool  # 是否会移动鼠标/输入文字（需要控制权）
    schema: dict = field(default_factory=dict)


TOOLS: dict[str, ToolSpec] = {
    'navigate': ToolSpec('navigate', '打开一个网址，等待加载完成', False,
                         {'type': 'object', 'properties': {'url': {'type': 'string'}}, 'required': ['url']}),
    'click': ToolSpec('click', '在页面坐标 (x, y) 处点击左键', True,
                      {'type': 'object', 'properties': {'x': {'type': 'number'}, 'y': {'type': 'number'}},
                       'required': ['x', 'y']}),
    'type': ToolSpec('type', '向当前焦点输入文本', True,
                     {'type': 'object', 'properties': {'text': {'type': 'string'}}, 'required': ['text']}),
    'key': ToolSpec('key', '按一个键，如 Enter / Tab / Escape', True,
                    {'type': 'object', 'properties': {'name': {'type': 'string'}}, 'required': ['name']}),
    'scroll': ToolSpec('scroll', '滚动页面', True,
                       {'type': 'object', 'properties': {'dx': {'type': 'number'}, 'dy': {'type': 'number'}}}),
    'screenshot': ToolSpec('screenshot', '截当前画面，返回图片与尺寸', False, {'type': 'object', 'properties': {}}),
    'read_page': ToolSpec('read_page', '读取标题、地址、正文文本与链接列表', False, {'type': 'object', 'properties': {}}),
    'request_help': ToolSpec('request_help', 'AI 自己搞不定时，把控制权交给用户并说明原因（登录、验证码、需要人判断）', False,
                             {'type': 'object', 'properties': {'reason': {'type': 'string'}}, 'required': ['reason']}),
}

READ_PAGE_JS = """
(() => {
  const text = (document.body && document.body.innerText || '').slice(0, 8000);
  const links = Array.from(document.querySelectorAll('a[href]'))
    .slice(0, 50)
    .map(a => ({ text: (a.innerText || '').trim().slice(0, 80), href: a.href }));
  return { title: document.title, url: location.href, text, links,
           w: window.innerWidth, h: window.innerHeight };
})()
"""


def _shrink(data: bytes, fmt: str = 'jpeg') -> tuple[bytes, str]:
    """把截图压到适合给模型看的大小。无 Pillow 时原样返回。"""
    if Image is None or len(data) <= INLINE_LIMIT:
        return data, f'image/{fmt}'
    try:
        img = Image.open(io.BytesIO(data))
        if img.width > MAX_WIDTH:
            ratio = MAX_WIDTH / img.width
            img = img.resize((MAX_WIDTH, int(img.height * ratio)))
        for quality in (70, 50, 30):
            buf = io.BytesIO()
            img.convert('RGB').save(buf, format='JPEG', quality=quality, optimize=True)
            out = buf.getvalue()
            if len(out) <= INLINE_LIMIT:
                return out, 'image/jpeg'
        return out, 'image/jpeg'
    except Exception:
        return data, f'image/{fmt}'


@dataclass
class BrowserTools:
    session_id: str
    driver: CDP
    hub: FrameHub
    lease: Lease
    audit: AuditLog
    dpr: float = 1.0  # 设备像素比：前端画面坐标 -> 页面坐标要除以它

    # -- 入口 ------------------------------------------------------
    def call(self, actor: str, tool: str, args: dict | None = None, now: float | None = None) -> dict:
        now = now if now is not None else time.time()
        args = args or {}
        spec = TOOLS.get(tool)
        if spec is None:
            raise ToolDenied(f'未知工具：{tool}')

        if tool == 'request_help':
            if actor != AI:
                raise ToolDenied('只有 AI 能发起协助请求')
            try:
                self.lease.request_help(str(args.get('reason', '')), now)
            except LeaseError as exc:
                self.audit.add(now, actor, 'denied', f'request_help: {exc}')
                raise ToolDenied(str(exc)) from exc
            self.audit.add(now, actor, 'request_help', str(args.get('reason', ''))[:120])
            return {'ok': True, 'help': self.lease.describe(now)['help'], 'lease': self.lease.describe(now)}

        if spec.input_action:
            # 用户在看画面时直接点，等于「我接手」：不必先按接管按钮再点一下
            if actor == USER and self.lease.help_pending():
                self.lease.accept_help(now)
            try:
                self.lease.touch(actor, now)  # 顺带续期
            except LeaseError as exc:
                self.audit.add(now, actor, 'denied', f'{tool}: {exc}')
                raise ToolDenied(str(exc)) from exc

        try:
            result = self._dispatch(tool, args)
        except (CDPError, CDPCommandError) as exc:
            self.audit.add(now, actor, 'error', f'{tool}: {exc}')
            raise ToolDenied(f'浏览器无响应：{exc}') from exc

        self.audit.add(now, actor, tool, _short(args))
        result.setdefault('ok', True)
        result['lease'] = self.lease.describe(now)
        return result

    # -- 具体动作 ---------------------------------------------------
    def _dispatch(self, tool: str, args: dict) -> dict:
        if tool == 'navigate':
            url = str(args.get('url') or '')
            if not url.startswith(('http://', 'https://', 'about:')):
                raise ToolDenied('只允许 http/https 地址')
            self.driver.navigate(url)
            self._refresh_frame()
            return {'url': url}

        if tool == 'click':
            x = float(args.get('x', -1))
            y = float(args.get('y', -1))
            if x < 0 or y < 0:
                raise ToolDenied('坐标必须非负')
            self.driver.click(x, y)
            self._refresh_frame()
            return {'x': x, 'y': y}

        if tool == 'type':
            self.driver.type_text(str(args.get('text', '')))
            self._refresh_frame()
            return {'typed': len(str(args.get('text', '')))}

        if tool == 'key':
            self.driver.press_key(str(args.get('name', 'Enter')))
            self._refresh_frame()
            return {'key': args.get('name', 'Enter')}

        if tool == 'scroll':
            self.driver.scroll(float(args.get('dx', 0)), float(args.get('dy', 0)))
            self._refresh_frame()
            return {'dx': args.get('dx', 0), 'dy': args.get('dy', 0)}

        if tool == 'screenshot':
            data, mime = _shrink(self.driver.screenshot())
            self.hub.put(self.session_id, data, mime)
            return {
                'image': base64.b64encode(data).decode(),
                'mime': mime,
                'bytes': len(data),
            }

        if tool == 'read_page':
            page = self.driver.evaluate(READ_PAGE_JS) or {}
            return dict(page)

        raise ToolDenied(f'未知工具：{tool}')

    def _refresh_frame(self) -> None:
        """动作之后立刻刷一帧，让观众看到结果，而不是等下一个采样周期。"""
        try:
            data, mime = _shrink(self.driver.screenshot())
            self.hub.put(self.session_id, data, mime)
        except CDPError:
            pass

    # -- 用户输入 ---------------------------------------------------
    def user_input(self, kind: str, payload: dict, now: float | None = None) -> dict:
        """把前端点到画面上的坐标转成页面坐标后复用同一套动作。"""
        now = now if now is not None else time.time()
        # 空闲时用户直接操作 = 自然取得控制权，符合「看着就能上手」的直觉
        if not self.lease.help_pending() and self.lease.current(now) == '':
            self.lease.acquire(USER, now)
        if kind == 'click':
            scale = self.dpr or 1.0
            return self.call(USER, 'click', {'x': float(payload['x']) / scale, 'y': float(payload['y']) / scale}, now)
        if kind == 'type':
            return self.call(USER, 'type', {'text': payload.get('text', '')}, now)
        if kind == 'key':
            return self.call(USER, 'key', {'name': payload.get('name', 'Enter')}, now)
        if kind == 'scroll':
            return self.call(USER, 'scroll', {'dx': payload.get('dx', 0), 'dy': payload.get('dy', 0)}, now)
        raise ToolDenied(f'未知输入类型：{kind}')


def _short(args: dict) -> str:
    text = ', '.join(f'{k}={v}' for k, v in args.items())
    return text[:120]


def tool_catalog() -> list[dict]:
    """给模型/前端看的工具清单。"""
    return [
        {'name': s.name, 'summary': s.summary, 'input_action': s.input_action, 'schema': s.schema}
        for s in TOOLS.values()
    ]


__all__ = [
    'AI',
    'USER',
    'BrowserTools',
    'ToolDenied',
    'TOOLS',
    'tool_catalog',
    'INLINE_LIMIT',
]
