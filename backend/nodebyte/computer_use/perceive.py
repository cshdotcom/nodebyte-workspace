"""感知：判断"点了一下，界面到底变了没有"。

这件事不能省。模型点完就问"好了没"，若不做前后帧对比，它只能瞎猜，
于是要么重复点击、要么在没生效时继续下一步，越走越偏。

实现刻意保持朴素：缩小到固定尺寸后逐像素比较，给出变化比例与变化框。
不引入结构化相似度库，一是少一个依赖，二是这里只需要"有没有动"。
"""

from __future__ import annotations

import io

try:  # Pillow 属于后端既有依赖，但保留降级路径以免测试环境缺包
    from PIL import Image, ImageChops

    _HAS_PIL = True
except Exception:  # pragma: no cover - 仅在缺包的环境触发
    _HAS_PIL = False


def image_size(png: bytes) -> tuple[int, int]:
    """读取 PNG 尺寸；无 Pillow 时返回 (0, 0)。"""

    if not _HAS_PIL or not png:
        return (0, 0)
    with Image.open(io.BytesIO(png)) as im:
        return im.size


def changed_ratio(prev: bytes, cur: bytes, *, work_size: tuple[int, int] = (80, 45)) -> float:
    """返回两帧的变化比例（0~1）。缺依赖或任一帧为空时保守返回 1.0。"""

    if not _HAS_PIL or not prev or not cur:
        return 1.0

    with Image.open(io.BytesIO(prev)) as a, Image.open(io.BytesIO(cur)) as b:
        a = a.convert("RGB").resize(work_size)
        b = b.convert("RGB").resize(work_size)
        diff = ImageChops.difference(a, b)

    total = work_size[0] * work_size[1]
    changed = 0
    for pixel in diff.getdata():
        # 任一通道差超过 8 才算"变了"，抵御编码噪声
        if pixel[0] > 8 or pixel[1] > 8 or pixel[2] > 8:
            changed += 1
    return changed / total


def changed_bbox(
    prev: bytes, cur: bytes, *, threshold: int = 8
) -> tuple[int, int, int, int] | None:
    """返回发生变化的包围盒（换算回原图像素坐标），无变化返回 None。"""

    if not _HAS_PIL or not prev or not cur:
        return None

    with Image.open(io.BytesIO(prev)) as a_img, Image.open(io.BytesIO(cur)) as b_img:
        a = a_img.convert("RGB")
        b = b_img.convert("RGB")
        if a.size != b.size:
            return None
        diff = ImageChops.difference(a, b).convert("L")
        mask = diff.point(lambda v: 255 if v > threshold else 0)

    box = mask.getbbox()
    return box  # type: ignore[return-value]


def looks_changed(prev: bytes, cur: bytes, *, min_ratio: float = 0.002) -> bool:
    return changed_ratio(prev, cur) >= min_ratio
