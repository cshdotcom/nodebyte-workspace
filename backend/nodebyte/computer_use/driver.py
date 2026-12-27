"""X11 驱动：截图与事件注入。

命令层刻意只依赖系统工具（xdotool / maim / scrot / import），不引入 pyautogui：
容器里本来就跑着 X11 桌面，这些工具最轻；而且命令能原样打印出来，排查方便。

所有公开方法的坐标参数都是**逻辑坐标**，换算在 :mod:`coords` 里完成，
这样驱动本身不需要知道设备像素比。
"""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from typing import Callable, Sequence

from nodebyte.computer_use.coords import Geometry


class DriverError(RuntimeError):
    """命令执行失败或环境缺少必要工具。"""


@dataclass
class CommandResult:
    returncode: int
    stdout: bytes = b""
    stderr: bytes = b""

    @property
    def ok(self) -> bool:
        return self.returncode == 0


def _default_runner(cmd: Sequence[str], timeout: float) -> CommandResult:
    try:
        proc = subprocess.run(  # noqa: S603 - 参数为固定白名单命令，非用户拼接
            list(cmd),
            capture_output=True,
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError as exc:
        raise DriverError(f"缺少命令: {cmd[0]}") from exc
    except subprocess.TimeoutExpired as exc:
        raise DriverError(f"命令超时: {cmd[0]}") from exc
    return CommandResult(proc.returncode, proc.stdout, proc.stderr)


class X11Driver:
    def __init__(
        self,
        display: str | None = None,
        *,
        scale: float = 1.0,
        runner: Callable[[Sequence[str], float], CommandResult] | None = None,
        timeout: float = 5.0,
    ) -> None:
        self.display = display
        self.scale = scale
        self.timeout = timeout
        self._runner = runner or _default_runner

    # -- 环境 ---------------------------------------------------------
    def available(self) -> bool:
        return shutil.which("xdotool") is not None

    def _env_prefix(self) -> list[str]:
        # 不设 DISPLAY 时交给调用环境的默认显示
        return [] if not self.display else ["env", f"DISPLAY={self.display}"]

    def _run(self, *args: str) -> CommandResult:
        cmd = [*self._env_prefix(), *args]
        result = self._runner(cmd, self.timeout)
        if not result.ok:
            detail = result.stderr.decode("utf-8", "replace").strip()
            raise DriverError(f"{args[0]} 失败（{result.returncode}）: {detail}")
        return result

    # -- 观察 ---------------------------------------------------------
    def geometry(self) -> Geometry:
        """读取当前显示的逻辑尺寸。"""

        out = self._run("xdotool", "getdisplaygeometry").stdout.decode().split()
        if len(out) != 2:
            raise DriverError("无法解析显示尺寸")
        width, height = int(out[0]), int(out[1])
        return Geometry(width=int(width * self.scale), height=int(height * self.scale), scale=self.scale)

    def screenshot(self) -> tuple[bytes, Geometry]:
        """截整屏，返回 PNG 字节与几何信息。"""

        geo = self.geometry()
        for tool in ("maim", "scrot", "import"):
            if shutil.which(tool) is None:
                continue
            if tool == "maim":
                res = self._run("maim", "-u", "-f", "png", "/dev/stdout")
            elif tool == "scrot":
                res = self._run("scrot", "-o", "-")
            else:
                res = self._run("import", "-window", "root", "png:-")
            if res.stdout:
                return res.stdout, geo
        raise DriverError("缺少截图工具（maim / scrot / ImageMagick import 任一）")

    # -- 操作 ---------------------------------------------------------
    def move(self, x: int, y: int) -> None:
        self._run("xdotool", "mousemove", str(x), str(y))

    def click(self, x: int, y: int, *, button: int = 1, clicks: int = 1) -> None:
        self._run(
            "xdotool", "mousemove", str(x), str(y),
            "click", "--repeat", str(clicks), "--button", str(button),
        )

    def hover(self, x: int, y: int) -> None:
        self.move(x, y)

    def drag(self, x1: int, y1: int, x2: int, y2: int, *, duration_ms: int = 300) -> None:
        self._run(
            "xdotool",
            "mousemove",
            str(x1),
            str(y1),
            "mousedown",
            "1",
            "sleep",
            f"{max(0, duration_ms) / 1000:.3f}",
            "mousemove",
            str(x2),
            str(y2),
            "mouseup",
            "1",
        )

    def scroll(self, x: int, y: int, *, amount: int = 3, vertical: bool = True) -> None:
        button = "4" if amount > 0 else "5"
        if not vertical:
            button = "7" if amount > 0 else "6"
        self._run("xdotool", "mousemove", str(x), str(y), "click", "--repeat", str(abs(amount)), "--button", button)

    def type_text(self, text: str) -> None:
        # --clearmodifiers 避免上一动作留下的修饰键把文字变成快捷键
        self._run("xdotool", "type", "--clearmodifiers", "--delay", "12", text)

    def key(self, combo: str) -> None:
        self._run("xdotool", "key", "--clearmodifiers", combo)
