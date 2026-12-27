"""坐标换算：模型看到的像素 → X11 注入用的逻辑坐标。

这里集中处理三个容易错的地方：

1. **设备像素比**。截图在高分屏上可能是 2 倍尺寸，模型数出来的是物理像素，
   而 xdotool 要的是逻辑像素。少了除法，点击会整体偏到右下角一半。
2. **裁剪区域偏移**。模型看的是局部截图时，坐标相对裁剪框，必须加回左上角。
3. **归一化坐标**。部分模型习惯给 0~1 的相对位置，需要按整屏而非裁剪区换算。
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Geometry:
    """一次截图的几何信息。

    width/height 是**截图本身的像素尺寸**，scale 是设备像素比，
    origin_x/origin_y 是截图左上角在逻辑屏幕中的位置（整屏截图时为 0）。
    """

    width: int
    height: int
    scale: float = 1.0
    origin_x: int = 0
    origin_y: int = 0

    def __post_init__(self) -> None:
        if self.width <= 0 or self.height <= 0:
            raise ValueError("截图尺寸必须为正")
        if self.scale <= 0:
            raise ValueError("scale 必须为正")

    @property
    def logical_width(self) -> float:
        return self.width / self.scale

    @property
    def logical_height(self) -> float:
        return self.height / self.scale


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def to_logical(
    x: float,
    y: float,
    geo: Geometry,
    *,
    normalized: bool = False,
    strict: bool = False,
) -> tuple[int, int]:
    """把模型给出的坐标换算成屏幕逻辑坐标。

    normalized=True 时 x/y 视作相对**整屏**的比例（0~1），否则视作截图内的像素。
    strict=True 时越界直接报错；默认按边界截断，避免模型给小负数就整条任务失败。
    """

    if geo is None:
        raise ValueError("缺少几何信息")

    if normalized:
        if strict and not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0):
            raise ValueError(f"归一化坐标越界: ({x}, {y})")
        ax = geo.origin_x + _clamp(x, 0.0, 1.0) * geo.logical_width
        ay = geo.origin_y + _clamp(y, 0.0, 1.0) * geo.logical_height
    else:
        if strict and not (0 <= x < geo.width and 0 <= y < geo.height):
            raise ValueError(f"像素坐标越界: ({x}, {y}) 不在 {geo.width}x{geo.height} 内")
        ax = geo.origin_x + _clamp(x, 0.0, geo.width - 1) / geo.scale
        ay = geo.origin_y + _clamp(y, 0.0, geo.height - 1) / geo.scale

    hi_x = geo.origin_x + geo.logical_width - 1
    hi_y = geo.origin_y + geo.logical_height - 1
    return int(round(_clamp(ax, geo.origin_x, hi_x))), int(round(_clamp(ay, geo.origin_y, hi_y)))


def region_geometry(
    full: Geometry, region: tuple[int, int, int, int]
) -> Geometry:
    """由整屏几何推导某个裁剪区域的几何（region 为逻辑坐标 x,y,w,h）。"""

    rx, ry, rw, rh = region
    if rw <= 0 or rh <= 0:
        raise ValueError("region 宽高必须为正")
    return Geometry(
        width=int(rw * full.scale),
        height=int(rh * full.scale),
        scale=full.scale,
        origin_x=rx,
        origin_y=ry,
    )
