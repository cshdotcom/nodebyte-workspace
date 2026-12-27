"""AI 图形界面操作（computer use）子系统。

这条链路的职责边界很明确：
    * 只负责"看"和"点"——截图、注入鼠标/键盘事件；
    * 不做业务判断，动作的合法性由调用方与 :mod:`guard` 一起保证；
    * 不直接持有屏幕句柄，全部经由 X11 命令（xdotool / maim 等）间接操作。

之所以拆成五个小模块，是因为坐标换算和动作闸门是最容易出事故的两处，
必须能脱离真实屏幕做单元测试。
"""

from nodebyte.computer_use.coords import Geometry, to_logical
from nodebyte.computer_use.driver import DriverError, X11Driver
from nodebyte.computer_use.guard import ActionGuard, GuardPolicy
from nodebyte.computer_use.tools import TOOL_SPECS, Session

__all__ = [
    "Geometry",
    "to_logical",
    "DriverError",
    "X11Driver",
    "ActionGuard",
    "GuardPolicy",
    "TOOL_SPECS",
    "Session",
]
