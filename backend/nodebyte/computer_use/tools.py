"""工具面：把驱动包装成模型可调用的动作集合。

设计原则——**每个动作都要能自己验证**。所以所有动作返回统一结构：
    {ok, message, geometry, changed, changed_bbox, screenshot_b64}
其中 changed 是相对上一次动作后的帧对比结果，模型据此判断"有没有点中"，
而不是靠猜。这也是把"看一眼 → 点一下 → 再看一眼"闭环起来的关键。
"""

from __future__ import annotations

import base64
from dataclasses import dataclass, field
from typing import Any, Callable

from nodebyte.computer_use import perceive
from nodebyte.computer_use.coords import Geometry, to_logical
from nodebyte.computer_use.driver import DriverError, X11Driver
from nodebyte.computer_use.guard import ActionGuard


TOOL_SPECS: list[dict[str, Any]] = [
    {
        "name": "ui_screenshot",
        "description": "截取当前屏幕，返回 base64 PNG 与尺寸。模型先看再动。",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "ui_click",
        "description": "在指定坐标单击。坐标默认为截图像素，可传 normalized=true 用 0~1 比例。",
        "parameters": {
            "type": "object",
            "properties": {
                "x": {"type": "number"},
                "y": {"type": "number"},
                "normalized": {"type": "boolean", "default": False},
                "button": {"type": "integer", "enum": [1, 2, 3], "default": 1},
                "confirmed": {"type": "boolean", "default": False},
            },
            "required": ["x", "y"],
        },
    },
    {
        "name": "ui_double_click",
        "description": "双击。",
        "parameters": {
            "type": "object",
            "properties": {
                "x": {"type": "number"},
                "y": {"type": "number"},
                "normalized": {"type": "boolean", "default": False},
                "confirmed": {"type": "boolean", "default": False},
            },
            "required": ["x", "y"],
        },
    },
    {
        "name": "ui_hover",
        "description": "移动指针但不点击，用于展开悬停菜单。",
        "parameters": {
            "type": "object",
            "properties": {
                "x": {"type": "number"},
                "y": {"type": "number"},
                "normalized": {"type": "boolean", "default": False},
            },
            "required": ["x", "y"],
        },
    },
    {
        "name": "ui_drag",
        "description": "从起点拖到终点（按住左键）。",
        "parameters": {
            "type": "object",
            "properties": {
                "x1": {"type": "number"},
                "y1": {"type": "number"},
                "x2": {"type": "number"},
                "y2": {"type": "number"},
                "normalized": {"type": "boolean", "default": False},
                "duration_ms": {"type": "integer", "default": 300},
                "confirmed": {"type": "boolean", "default": False},
            },
            "required": ["x1", "y1", "x2", "y2"],
        },
    },
    {
        "name": "ui_scroll",
        "description": "在指定位置滚动。amount 正数为向下/向右。",
        "parameters": {
            "type": "object",
            "properties": {
                "x": {"type": "number"},
                "y": {"type": "number"},
                "amount": {"type": "integer", "default": 3},
                "vertical": {"type": "boolean", "default": True},
                "normalized": {"type": "boolean", "default": False},
            },
            "required": ["x", "y"],
        },
    },
    {
        "name": "ui_type",
        "description": "输入文本（支持中文，走 xdotool type）。",
        "parameters": {
            "type": "object",
            "properties": {"text": {"type": "string"}},
            "required": ["text"],
        },
    },
    {
        "name": "ui_key",
        "description": "按键或组合键，如 Return、ctrl+c、alt+Tab。",
        "parameters": {
            "type": "object",
            "properties": {"combo": {"type": "string"}},
            "required": ["combo"],
        },
    },
    {
        "name": "ui_wait_change",
        "description": "等待画面发生足够变化（点击后确认生效）。超时返回 changed=false。",
        "parameters": {
            "type": "object",
            "properties": {
                "timeout_ms": {"type": "integer", "default": 2000},
                "min_ratio": {"type": "number", "default": 0.002},
            },
            "required": [],
        },
    },
]

_ACTION_KINDS = {"ui_click", "ui_double_click", "ui_drag", "ui_scroll", "ui_hover", "ui_type", "ui_key"}


@dataclass
class Session:
    driver: X11Driver
    guard: ActionGuard | None = None
    sleep: Callable[[float], None] = field(default=lambda _s: None)
    _last_frame: bytes | None = field(default=None, init=False, repr=False)

    def specs(self) -> list[dict[str, Any]]:
        return TOOL_SPECS

    # -- 内部 ---------------------------------------------------------
    def _geometry(self) -> Geometry:
        return self.driver.geometry()

    def _confirm_blocked(self, args: dict[str, Any], need: bool) -> dict[str, Any] | None:
        if need and not args.get("confirmed", False):
            return {
                "ok": False,
                "message": "目标位于受保护区，请带上 confirmed=true 再执行",
                "need_confirm": True,
            }
        return None

    def _gate(self, kind: str, args: dict[str, Any]) -> tuple[dict[str, Any] | None, Geometry | None]:
        if self.guard is None or kind not in _ACTION_KINDS:
            return None, None

        geo = None
        x = y = None
        if "x" in args and "y" in args:
            geo = self._geometry()
            x, y = to_logical(
                float(args["x"]), float(args["y"]), geo, normalized=bool(args.get("normalized"))
            )
        decision = self.guard.check(kind.split("_", 1)[1], x, y)
        if not decision.allow:
            return {"ok": False, "message": decision.reason}, geo
        blocked = self._confirm_blocked(args, decision.need_confirm)
        if blocked:
            return blocked, geo
        return None, geo

    def _finish(self, message: str) -> dict[str, Any]:
        """动作完成后抓一帧做对比，把"变没变"告诉模型。"""

        try:
            frame, geo = self.driver.screenshot()
        except Exception:
            # 截图失败只影响"能不能自检"，不该把已经注入成功的动作判为失败
            return {"ok": True, "message": message}

        changed = None
        bbox = None
        if self._last_frame is not None:
            changed = perceive.looks_changed(self._last_frame, frame)
            bbox = perceive.changed_bbox(self._last_frame, frame)
        self._last_frame = frame
        if self.guard is not None:
            self.guard.commit()
        return {
            "ok": True,
            "message": message,
            "geometry": {"width": geo.width, "height": geo.height, "scale": geo.scale},
            "changed": changed,
            "changed_bbox": list(bbox) if bbox else None,
        }

    # -- 对外 ---------------------------------------------------------
    def call(self, name: str, args: dict[str, Any] | None = None) -> dict[str, Any]:
        args = args or {}
        handler = getattr(self, f"_tool_{name.removeprefix('ui_')}", None)
        if handler is None:
            return {"ok": False, "message": f"未知工具: {name}"}

        blocked, _geo = self._gate(name, args)
        if blocked:
            return blocked

        try:
            return handler(args)
        except ValueError as exc:
            return {"ok": False, "message": f"参数错误: {exc}"}
        except DriverError as exc:
            return {"ok": False, "message": f"执行失败: {exc}"}

    def _tool_screenshot(self, args: dict[str, Any]) -> dict[str, Any]:
        frame, geo = self.driver.screenshot()
        self._last_frame = frame
        return {
            "ok": True,
            "message": "已截图",
            "geometry": {"width": geo.width, "height": geo.height, "scale": geo.scale},
            "image_base64": base64.b64encode(frame).decode("ascii"),
        }

    def _tool_click(self, args: dict[str, Any]) -> dict[str, Any]:
        geo = self._geometry()
        x, y = to_logical(float(args["x"]), float(args["y"]), geo, normalized=bool(args.get("normalized")))
        button = int(args.get("button", 1))
        self.driver.click(x, y, button=button)
        label = "左键" if button == 1 else ("中键" if button == 2 else "右键")
        return self._finish(f"已在 ({x}, {y}) 点击{label}")

    def _tool_double_click(self, args: dict[str, Any]) -> dict[str, Any]:
        geo = self._geometry()
        x, y = to_logical(float(args["x"]), float(args["y"]), geo, normalized=bool(args.get("normalized")))
        self.driver.click(x, y, button=1, clicks=2)
        return self._finish(f"已在 ({x}, {y}) 双击")

    def _tool_hover(self, args: dict[str, Any]) -> dict[str, Any]:
        geo = self._geometry()
        x, y = to_logical(float(args["x"]), float(args["y"]), geo, normalized=bool(args.get("normalized")))
        self.driver.hover(x, y)
        return self._finish(f"指针已移到 ({x}, {y})")

    def _tool_drag(self, args: dict[str, Any]) -> dict[str, Any]:
        geo = self._geometry()
        norm = bool(args.get("normalized"))
        x1, y1 = to_logical(float(args["x1"]), float(args["y1"]), geo, normalized=norm)
        x2, y2 = to_logical(float(args["x2"]), float(args["y2"]), geo, normalized=norm)
        self.driver.drag(x1, y1, x2, y2, duration_ms=int(args.get("duration_ms", 300)))
        return self._finish(f"已从 ({x1}, {y1}) 拖到 ({x2}, {y2})")

    def _tool_scroll(self, args: dict[str, Any]) -> dict[str, Any]:
        geo = self._geometry()
        x, y = to_logical(float(args["x"]), float(args["y"]), geo, normalized=bool(args.get("normalized")))
        amount = int(args.get("amount", 3))
        self.driver.scroll(x, y, amount=amount, vertical=bool(args.get("vertical", True)))
        return self._finish(f"已在 ({x}, {y}) 滚动 {amount}")

    def _tool_type(self, args: dict[str, Any]) -> dict[str, Any]:
        text = str(args["text"])
        if not text:
            raise ValueError("text 不能为空")
        self.driver.type_text(text)
        return self._finish(f"已输入 {len(text)} 个字符")

    def _tool_key(self, args: dict[str, Any]) -> dict[str, Any]:
        combo = str(args["combo"]).strip()
        if not combo:
            raise ValueError("combo 不能为空")
        self.driver.key(combo)
        return self._finish(f"已发送按键 {combo}")

    def _tool_wait_change(self, args: dict[str, Any]) -> dict[str, Any]:
        """轮询等待画面变化；用于点击后确认。"""

        timeout_ms = int(args.get("timeout_ms", 2000))
        min_ratio = float(args.get("min_ratio", 0.002))
        baseline = self._last_frame
        if baseline is None:
            baseline, _ = self.driver.screenshot()

        waited = 0
        step = 120
        while waited < timeout_ms:
            self.sleep(step / 1000)
            waited += step
            frame, _ = self.driver.screenshot()
            if perceive.changed_ratio(baseline, frame) >= min_ratio:
                self._last_frame = frame
                return {"ok": True, "changed": True, "message": f"画面在 {waited}ms 内发生了变化"}
        return {"ok": True, "changed": False, "message": f"等待 {timeout_ms}ms 画面未出现明显变化"}
