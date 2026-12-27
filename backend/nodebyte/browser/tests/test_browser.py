"""共视浏览器的单元测试。

这些测试的前提是「没有浏览器也能跑」：假的驱动、假的时间、临时的录制目录，
所以它验证的是**权限、状态机、丢帧策略、录制落盘**这些真正会出错的地方，
而不是 CDP 到底有没有点到按钮（那需要真浏览器，属于联调脚本的事）。
"""

from __future__ import annotations

import os
import tempfile
import unittest

from nodebyte.browser.frames import FrameHub
from nodebyte.browser.lease import AI, USER, AuditLog, Lease, LeaseError, LeasePolicy
from nodebyte.browser.media import Consent, MediaError, MediaHub, Recorder, ffmpeg_available
from nodebyte.browser.session import FakeDriver, Registry, SessionError
from nodebyte.browser.tools import BrowserTools, ToolDenied, tool_catalog


def box(policy: LeasePolicy | None = None) -> BrowserTools:
    return BrowserTools(
        's1',
        FakeDriver(),
        FrameHub(),
        Lease(policy=policy or LeasePolicy()),
        AuditLog(),
    )


class LeaseTests(unittest.TestCase):
    def test_user_can_always_preempt_ai(self):
        lease = Lease()
        lease.acquire(AI, 10)
        lease.acquire(USER, 11)
        self.assertEqual(lease.current(11), USER)

    def test_ai_cannot_steal_from_user_without_force(self):
        lease = Lease()
        lease.acquire(USER, 10)
        with self.assertRaises(LeaseError):
            lease.acquire(AI, 11)
        lease.acquire(AI, 12, force=True)
        self.assertEqual(lease.current(12), AI)

    def test_expire_returns_to_idle_not_to_ai(self):
        lease = Lease(policy=LeasePolicy(user_idle_seconds=5))
        lease.acquire(USER, 0)
        self.assertEqual(lease.current(6), '')
        # 空闲不代表 AI 自动接管：AI 要自己申请，避免用户刚走 AI 就乱点
        self.assertEqual(lease.holder, '')

    def test_help_flow_blocks_ai_and_returns_note(self):
        lease = Lease()
        lease.acquire(AI, 1)
        lease.request_help('需要输入验证码', 2)
        self.assertTrue(lease.help_pending())
        self.assertEqual(lease.current(2), '')
        with self.assertRaises(LeaseError):
            lease.acquire(AI, 3)
        lease.accept_help(4)
        self.assertEqual(lease.current(4), USER)
        lease.handback('验证码已填', 5)
        self.assertEqual(lease.current(5), AI)
        self.assertEqual(lease.describe(5)['handback_note'], '验证码已填')
        self.assertFalse(lease.help_pending())

    def test_help_decline_gives_control_back_to_ai(self):
        lease = Lease()
        lease.acquire(AI, 1)
        lease.request_help('要不要继续', 2)
        lease.decline_help(3)
        self.assertEqual(lease.current(3), AI)
        self.assertFalse(lease.help_pending())

    def test_help_requires_reason(self):
        lease = Lease()
        lease.acquire(AI, 1)
        with self.assertRaises(LeaseError):
            lease.request_help('   ', 2)


class ToolTests(unittest.TestCase):
    def test_catalog_exposes_help_tool(self):
        names = {t['name'] for t in tool_catalog()}
        self.assertIn('request_help', names)

    def test_ai_blocked_while_help_pending_and_resumes_after(self):
        b = box()
        b.lease.acquire(AI, 1)
        b.call(AI, 'request_help', {'reason': '登录页'}, 2)
        with self.assertRaises(ToolDenied):
            b.call(AI, 'click', {'x': 1, 'y': 1}, 3)
        # 用户直接点 = 接手
        b.user_input('click', {'x': 10, 'y': 20}, 4)
        self.assertEqual(b.lease.current(4), USER)
        b.lease.handback('好了', 5)
        self.assertTrue(b.call(AI, 'click', {'x': 3, 'y': 4}, 6)['ok'])

    def test_user_coordinates_are_scaled_by_dpr(self):
        b = box()
        b.dpr = 2.0
        b.lease.acquire(USER, 1)
        calls = []
        b.driver.click = lambda x, y: calls.append((x, y))  # type: ignore[assignment]
        b.user_input('click', {'x': 100, 'y': 50}, 2)
        self.assertEqual(calls, [(50.0, 25.0)])

    def test_user_can_operate_when_idle(self):
        b = box()
        self.assertEqual(b.lease.current(1), '')
        b.user_input('key', {'key': 'Enter'}, 1)
        self.assertEqual(b.lease.current(1), USER)

    def test_unknown_tool_is_denied(self):
        b = box()
        b.lease.acquire(AI, 1)
        with self.assertRaises(ToolDenied):
            b.call(AI, 'rm_rf', {}, 2)


class FrameTests(unittest.TestCase):
    def test_subscriber_gets_latest_immediately(self):
        hub = FrameHub()
        hub.put('s1', b'one')
        hub.put('s1', b'two')
        sub = hub.subscribe('s1')
        self.assertEqual(sub.queue.get_nowait().data, b'two')

    def test_slow_subscriber_drops_old_frames(self):
        hub = FrameHub(max_queue=2)
        sub = hub.subscribe('s1')
        for i in range(10):
            hub.put('s1', f'f{i}'.encode())
        self.assertEqual(sub.dropped, 8)
        self.assertEqual(sub.queue.get_nowait().data, b'f9')


class SessionTests(unittest.TestCase):
    def test_create_get_close(self):
        reg = Registry()
        s = reg.create('u1', 'c1', 'https://example.com', cdp_url='')
        self.assertEqual(getattr(s.driver, 'kind', 'cdp'), 'fake')
        self.assertEqual(len(reg.list_for('u1')), 1)
        reg.close(s.id)
        with self.assertRaises(SessionError):
            reg.get(s.id)

    def test_cdp_unreachable_falls_back_to_fake(self):
        reg = Registry()
        s = reg.create('u1', None, 'about:blank', cdp_url='ws://127.0.0.1:1/devtools/browser/x')
        self.assertIsInstance(s.driver, FakeDriver)
        self.assertEqual(getattr(s.driver, 'kind', None), 'cdp-unreachable')

    def test_owner_filter(self):
        reg = Registry()
        reg.create('u1', None)
        reg.create('u2', None)
        self.assertEqual(len(reg.list_for('u1')), 1)
        self.assertEqual(len(reg.list_for(None)), 2)


class MediaTests(unittest.TestCase):
    def test_mic_requires_consent(self):
        hub = MediaHub()
        with self.assertRaises(MediaError):
            hub.publish('mic', b'x')
        hub.consent.allow_mic = True
        self.assertEqual(hub.publish('mic', b'x'), 0)

    def test_publish_reaches_subscribers_with_backpressure(self):
        hub = MediaHub(consent=Consent(allow_mic=True))
        sub = hub.subscribe('mic')
        for i in range(12):
            hub.publish('mic', bytes([i]))
        self.assertEqual(len(sub.queue), sub.limit)
        self.assertGreater(sub.dropped, 0)
        self.assertEqual(hub.stats()['mic']['frames'], 12)

    def test_unknown_track_rejected(self):
        with self.assertRaises(MediaError):
            MediaHub().publish('screen', b'x')


class RecorderTests(unittest.TestCase):
    def test_records_without_ffmpeg_into_separate_tracks(self):
        with tempfile.TemporaryDirectory() as tmp:
            rec = Recorder(directory=__import__('pathlib').Path(tmp), session_id='s1')
            info = rec.start()
            self.assertEqual(info['ffmpeg'], ffmpeg_available())
            rec.write('video', b'v' * 10)
            rec.write('audio', b'a' * 5)
            out = rec.stop()
            self.assertEqual(out['bytes'], 15)
            for path in out['files']:
                self.assertTrue(os.path.exists(path), path)
                self.assertGreater(os.path.getsize(path), 0)

    def test_size_cap_stops_recording(self):
        with tempfile.TemporaryDirectory() as tmp:
            rec = Recorder(directory=__import__('pathlib').Path(tmp), session_id='s2', max_bytes=8)
            rec.start()
            rec.write('video', b'1234')
            with self.assertRaises(MediaError):
                rec.write("video", b"56789")
            self.assertTrue(rec.stopped)


if __name__ == '__main__':
    unittest.main()
