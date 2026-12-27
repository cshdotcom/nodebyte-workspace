"""沙箱域名与生命周期规则单测。

核心是两个"不能错"：
1. 域名不能被人拿去做成冒充官方的入口（保留词 / chat- 前缀 / 排除词）；
2. 到期清理不能默认删数据（删必须显式配置）。
"""

from __future__ import annotations

import unittest

from nodebyte.sandbox.lifecycle import (
    Action,
    LifecycleError,
    Policy,
    Sandbox,
    State,
    describe,
    next_state,
    plan_cleanup,
)
from nodebyte.sandbox.naming import (
    DomainError,
    build_hostname,
    normalize_slug,
    preview_slug,
    publish_slug,
    validate_blocklist,
)


class TestSlug(unittest.TestCase):
    def test_chinese_falls_back_to_stable_hash(self):
        first = normalize_slug('我的项目')
        self.assertEqual(first, normalize_slug('我的项目'))
        self.assertRegex(first, r'^[a-z0-9][a-z0-9-]*$')

    def test_spaces_and_case(self):
        self.assertEqual(normalize_slug('  My Project  '), 'my-project')

    def test_collapses_dashes(self):
        self.assertEqual(normalize_slug('a---b'), 'a-b')

    def test_truncates(self):
        self.assertEqual(len(normalize_slug('a' * 100)), 32)

    def test_empty_rejected(self):
        with self.assertRaises(DomainError):
            normalize_slug('   ')


class TestHostname(unittest.TestCase):
    def test_basic(self):
        host = build_hostname('demo', 'nodebyte.cn')
        self.assertEqual(host.fqdn, 'chat-demo.nodebyte.cn')

    def test_prefix_always_added(self):
        host = build_hostname('preview-1', 'example.com')
        self.assertTrue(host.label.startswith('chat-'))

    def test_reserved_rejected(self):
        with self.assertRaises(DomainError):
            build_hostname('admin', 'example.com')

    def test_blocked_rejected(self):
        with self.assertRaises(DomainError):
            build_hostname('secret', 'example.com', blocked=['secret'])

    def test_double_prefix_reserved(self):
        with self.assertRaises(DomainError):
            build_hostname('chat-admin', 'example.com')

    def test_missing_base(self):
        with self.assertRaises(DomainError):
            build_hostname('demo', '')

    def test_bad_base(self):
        with self.assertRaises(DomainError):
            build_hostname('demo', 'bad_domain')

    def test_label_length_guard(self):
        # 前缀占 5 个字符，slug 上限放宽到 64 后整体会超过 63，必须被拦
        with self.assertRaises(DomainError):
            build_hostname('a' * 70, 'example.com', max_length=64)


class TestPreviewPublish(unittest.TestCase):
    def test_preview_is_stable(self):
        first = preview_slug('abcdef1234567890abcdef')
        second = preview_slug('abcdef1234567890abcdef')
        self.assertEqual(first, second)

    def test_preview_missing_id(self):
        with self.assertRaises(DomainError):
            preview_slug('')

    def test_publish_requires_name(self):
        with self.assertRaises(DomainError):
            publish_slug('abc', '  ')


class TestBlocklist(unittest.TestCase):
    def test_strips_prefix_and_normalizes(self):
        self.assertEqual(validate_blocklist(['chat-test', 'TEST']), ['test'])

    def test_rejects_bad_entry(self):
        with self.assertRaises(DomainError):
            validate_blocklist(['bad_entry'])


class TestPolicy(unittest.TestCase):
    def test_negative_rejected(self):
        with self.assertRaises(LifecycleError):
            Policy(idle_grace=-1)

    def test_stop_must_follow_grace(self):
        with self.assertRaises(LifecycleError):
            Policy(idle_grace=600, stop_after_idle=300)

    def test_delete_with_keep_volume_conflict(self):
        with self.assertRaises(LifecycleError):
            Policy(on_expire=Action.DELETE, keep_volume=True)

    def test_default_does_not_destroy(self):
        policy = Policy()
        self.assertFalse(policy.destroys_data)
        plan = plan_cleanup(policy)
        self.assertTrue(plan.stop_container)
        self.assertFalse(plan.remove_volume)

    def test_stop_purge_destroys(self):
        policy = Policy(on_expire=Action.STOP_PURGE_VOLUME, keep_volume=False)
        self.assertTrue(plan_cleanup(policy).remove_volume)

    def test_archive_keeps_volume(self):
        policy = Policy(on_expire=Action.ARCHIVE)
        plan = plan_cleanup(policy)
        self.assertFalse(plan.remove_volume)
        self.assertTrue(plan.archive_volume)


class TestStateMachine(unittest.TestCase):
    def test_running_to_idle(self):
        box = Sandbox('s1', state=State.RUNNING, created_at=0, last_active_at=0)
        self.assertEqual(next_state(box, 700, Policy(idle_grace=600, stop_after_idle=1800)), State.IDLE)

    def test_idle_to_stopped(self):
        box = Sandbox('s1', state=State.IDLE, created_at=0, last_active_at=0)
        self.assertEqual(
            next_state(box, 1900, Policy(idle_grace=600, stop_after_idle=1800)), State.STOPPED
        )

    def test_hard_expiry_wins(self):
        box = Sandbox('s1', state=State.RUNNING, created_at=0, last_active_at=9999)
        policy = Policy(expire_after=3600, idle_grace=0, stop_after_idle=0)
        self.assertEqual(next_state(box, 3600, policy), State.STOPPED)

    def test_active_stays_running(self):
        box = Sandbox('s1', state=State.RUNNING, created_at=0, last_active_at=1000)
        self.assertEqual(next_state(box, 1100, Policy()), State.RUNNING)

    def test_deleted_is_terminal(self):
        box = Sandbox('s1', state=State.DELETED, created_at=0, last_active_at=0)
        self.assertEqual(next_state(box, 10**6, Policy()), State.DELETED)

    def test_illegal_transition(self):
        box = Sandbox('s1', state=State.DELETED)
        with self.assertRaises(LifecycleError):
            box.transited(State.RUNNING, 10)

    def test_stopped_records_time(self):
        box = Sandbox('s1', state=State.RUNNING)
        box.transited(State.STOPPED, 123)
        self.assertEqual(box.stopped_at, 123)

    def test_restart_allowed(self):
        box = Sandbox('s1', state=State.STOPPED)
        self.assertEqual(box.transited(State.RUNNING, 5).state, State.RUNNING)


class TestDescribe(unittest.TestCase):
    def test_summary_fields(self):
        info = describe(Policy())
        self.assertIn('action', info)
        self.assertFalse(info['destroys_data'])
        self.assertTrue(info['keeps_volume'])


if __name__ == '__main__':
    unittest.main()
