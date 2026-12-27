"""traffic_guard 单测：令牌桶、跨天归零、日上限掐断、限速不杀连接。"""

from __future__ import annotations

import unittest

from nodebyte.sandbox.traffic_guard import (
    DAY_SECONDS,
    Bucket,
    ConnectionGuard,
    DailyCounter,
)


class BucketTest(unittest.TestCase):
    def test_unlimited_when_rate_zero(self):
        b = Bucket(0, 0)
        self.assertTrue(b.take(10**9, 0.0))

    def test_burst_then_refill(self):
        b = Bucket(rate=1000, burst=2000)
        self.assertTrue(b.take(2000, 0.0))
        self.assertFalse(b.take(1, 0.0))
        # 1 秒后补 1000
        self.assertTrue(b.take(900, 1.0))
        self.assertFalse(b.take(200, 1.0))

    def test_negative_amount_rejected(self):
        with self.assertRaises(ValueError):
            Bucket(1, 1).take(-1, 0.0)


class DailyCounterTest(unittest.TestCase):
    def test_reset_across_day(self):
        c = DailyCounter()
        self.assertEqual(c.add(500, 0.0), 500)
        self.assertEqual(c.add(500, 10.0), 1000)
        self.assertEqual(c.add(1, DAY_SECONDS + 1), 1)  # 跨天归零


class GuardTest(unittest.TestCase):
    def test_daily_limit_cuts_connection(self):
        g = ConnectionGuard(daily_download_limit=1000)
        self.assertTrue(g.check_download(600, 0.0))
        decision = g.check_download(600, 1.0)
        self.assertFalse(decision)
        self.assertTrue(decision.reason.endswith('额度已用尽'))
        self.assertTrue(g.closed)
        # 关掉之后任何方向都不再放行
        self.assertFalse(g.check_upload(1, 2.0))

    def test_rate_limit_does_not_close(self):
        g = ConnectionGuard(download_rate=100, burst_seconds=1, daily_download_limit=10**9)
        self.assertTrue(g.check_download(100, 0.0))
        self.assertFalse(g.check_download(100, 0.0))
        self.assertFalse(g.closed)  # 只是限速
        self.assertTrue(g.check_download(100, 1.0))

    def test_remaining_reported(self):
        g = ConnectionGuard(daily_upload_limit=1000)
        self.assertEqual(g.check_upload(400, 0.0).remaining, 600)
        self.assertEqual(g.check_upload(100, 0.0).remaining, 500)

    def test_zero_amount_ok(self):
        g = ConnectionGuard(daily_upload_limit=1)
        self.assertTrue(g.check_upload(0, 0.0))

    def test_other_day_recovers(self):
        g = ConnectionGuard(daily_download_limit=100)
        self.assertTrue(g.check_download(100, 0.0))
        self.assertTrue(g.check_download(100, DAY_SECONDS + 5))


if __name__ == '__main__':
    unittest.main()
