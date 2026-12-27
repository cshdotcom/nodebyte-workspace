"""computer use 子系统的单元测试。

刻意只测**不需要真实屏幕**的部分：坐标换算、动作闸门、工具分派。
这三处错了，症状都是"点了没反应"或"点偏了"，在真机上极难定位，
所以必须在这里钉死。
"""

from __future__ import annotations

import unittest

from nodebyte.computer_use.coords import Geometry, region_geometry, to_logical
from nodebyte.computer_use.guard import ActionGuard, GuardPolicy
from nodebyte.computer_use.tools import TOOL_SPECS, Session


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class CoordsTest(unittest.TestCase):
    def test_scale_two_halves_coordinates(self) -> None:
        geo = Geometry(width=3840, height=2160, scale=2.0)
        # 模型在 4K 截图里数到 (200, 100)，实际应点到逻辑坐标 (100, 50)
        self.assertEqual(to_logical(200, 100, geo), (100, 50))

    def test_region_offset_is_added_back(self) -> None:
        full = Geometry(width=1920, height=1080, scale=1.0)
        region = region_geometry(full, (100, 200, 400, 300))
        # 区域截图内 (10, 20) 应对应整屏 (110, 220)
        self.assertEqual(to_logical(10, 20, region), (110, 220))

    def test_normalized_uses_full_screen(self) -> None:
        geo = Geometry(width=1000, height=500, scale=1.0)
        self.assertEqual(to_logical(0.5, 0.5, geo, normalized=True), (500, 250))

    def test_out_of_range_is_clamped(self) -> None:
        geo = Geometry(width=100, height=100, scale=1.0)
        self.assertEqual(to_logical(-50, 500, geo), (0, 99))

    def test_strict_raises(self) -> None:
        geo = Geometry(width=100, height=100, scale=1.0)
        with self.assertRaises(ValueError):
            to_logical(200, 10, geo, strict=True)

    def test_invalid_geometry_rejected(self) -> None:
        with self.assertRaises(ValueError):
            Geometry(width=0, height=10)


class GuardTest(unittest.TestCase):
    def test_rate_limit_blocks_burst(self) -> None:
        clock = FakeClock()
        guard = ActionGuard(GuardPolicy(max_per_second=2, max_actions=100), clock=clock)
        self.assertTrue(guard.check('click', 1, 1).allow)
        guard.commit()
        self.assertTrue(guard.check('click', 1, 1).allow)
        guard.commit()
        # 令牌耗尽，同一时刻第三次应被拦
        self.assertFalse(guard.check('click', 1, 1).allow)

    def test_tokens_refill_over_time(self) -> None:
        clock = FakeClock()
        guard = ActionGuard(GuardPolicy(max_per_second=2, max_actions=100), clock=clock)
        guard.commit()
        guard.commit()
        clock.advance(0.5)
        self.assertTrue(guard.check('click', 1, 1).allow)

    def test_action_budget_is_finite(self) -> None:
        clock = FakeClock()
        guard = ActionGuard(GuardPolicy(max_per_second=100, max_actions=3), clock=clock)
        for _ in range(3):
            self.assertTrue(guard.check('click', 1, 1).allow)
            guard.commit()
        self.assertFalse(guard.check('click', 1, 1).allow)

    def test_forbidden_region_needs_confirmation(self) -> None:
        guard = ActionGuard(GuardPolicy(forbidden=((10, 10, 50, 50),)))
        decision = guard.check('click', 20, 20)
        self.assertTrue(decision.allow)
        self.assertTrue(decision.need_confirm)

    def test_outside_forbidden_region_ok(self) -> None:
        guard = ActionGuard(GuardPolicy(forbidden=((10, 10, 50, 50),)))
        self.assertFalse(guard.check('click', 200, 200).need_confirm)


class _StubDriver:
    """只记录调用，不碰真实显示。"""

    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def available(self) -> bool:
        return True

    def geometry(self) -> Geometry:
        return Geometry(width=800, height=600, scale=1.0)

    def click(self, x: int, y: int, *, button: int = 1, clicks: int = 1) -> None:
        self.calls.append(('click', x, y, button, clicks))

    def hover(self, x: int, y: int) -> None:
        self.calls.append(('hover', x, y))

    def drag(self, x1, y1, x2, y2, *, duration_ms: int = 300) -> None:
        self.calls.append(('drag', x1, y1, x2, y2, duration_ms))

    def scroll(self, x, y, *, amount: int = 3, vertical: bool = True) -> None:
        self.calls.append(('scroll', x, y, amount, vertical))

    def type_text(self, text: str) -> None:
        self.calls.append(('type', text))

    def key(self, combo: str) -> None:
        self.calls.append(('key', combo))

    def screenshot(self):
        raise RuntimeError('no display')


class ToolDispatchTest(unittest.TestCase):
    def setUp(self) -> None:
        self.driver = _StubDriver()
        self.session = Session(self.driver)

    def test_unknown_tool_rejected(self) -> None:
        result = self.session.call('ui_nope', {})
        self.assertFalse(result['ok'])

    def test_click_converts_coordinates(self) -> None:
        result = self.session.call('ui_click', {'x': 400, 'y': 300})
        self.assertTrue(result['ok'])
        self.assertEqual(self.driver.calls[0], ('click', 400, 300, 1, 1))

    def test_double_click_sets_clicks_two(self) -> None:
        self.session.call('ui_double_click', {'x': 10, 'y': 20})
        self.assertEqual(self.driver.calls[0], ('click', 10, 20, 1, 2))

    def test_empty_text_rejected(self) -> None:
        result = self.session.call('ui_type', {'text': ''})
        self.assertFalse(result['ok'])

    def test_specs_cover_every_handler(self) -> None:
        names = {spec['name'] for spec in TOOL_SPECS}
        for name in names:
            handler = getattr(self.session, f'_tool_{name.removeprefix("ui_")}', None)
            self.assertIsNotNone(handler, f'{name} 没有对应实现')


if __name__ == '__main__':
    unittest.main()
