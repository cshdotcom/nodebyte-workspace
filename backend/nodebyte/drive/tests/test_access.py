"""云盘规则单测：权限继承、配额、移动成环、名称校验。

这几条都是"写错就出事"的地方——权限错是越权，配额错是撑爆盘，
环检测错会把目录树变成死循环。
"""

from __future__ import annotations

import unittest

from nodebyte.drive.access import (
    DriveError,
    Grant,
    QuotaExceeded,
    check_quota,
    effective_permissions,
    normalize_sort,
    require,
    resolve_quota,
    sanitize_name,
    would_cycle,
)


class TestGrant(unittest.TestCase):
    def test_user_requires_id(self):
        with self.assertRaises(DriveError):
            Grant('node-1', 'user', None, 'read')

    def test_anyone_needs_no_id(self):
        grant = Grant('node-1', 'anyone', None, 'read')
        self.assertTrue(grant.matches('u1', []))

    def test_group_matches_membership(self):
        grant = Grant('node-1', 'group', 'g1', 'read')
        self.assertTrue(grant.matches('u1', ['g1']))
        self.assertFalse(grant.matches('u1', ['g2']))

    def test_unknown_permission_rejected(self):
        with self.assertRaises(DriveError):
            Grant('node-1', 'user', 'u1', 'root')

    def test_expired_grant_inactive(self):
        grant = Grant('node-1', 'user', 'u1', 'read', expires_at=100)
        self.assertFalse(grant.active(200))
        self.assertTrue(grant.active(50))


class TestEffectivePermissions(unittest.TestCase):
    def test_owner_always_full(self):
        perms = effective_permissions([], ['n1'], 'u1', owner_id='u1')
        self.assertEqual(perms, frozenset({'read', 'write', 'manage'}))

    def test_admin_override(self):
        perms = effective_permissions([], ['n1'], 'u1', is_admin=True)
        self.assertIn('manage', perms)

    def test_inherits_from_ancestor_share(self):
        # 共享挂在父目录上，子文件应当继承
        grants = [Grant('folder', 'user', 'u1', 'read')]
        perms = effective_permissions(grants, ['root', 'folder', 'file'], 'u1', now=10)
        self.assertIn('read', perms)

    def test_share_on_unrelated_branch_ignored(self):
        grants = [Grant('other', 'user', 'u1', 'read')]
        perms = effective_permissions(grants, ['root', 'folder', 'file'], 'u1', now=10)
        self.assertEqual(perms, frozenset())

    def test_write_implies_read(self):
        grants = [Grant('n1', 'user', 'u1', 'write')]
        perms = effective_permissions(grants, ['n1'], 'u1', now=10)
        self.assertEqual(perms, frozenset({'read', 'write'}))

    def test_expired_share_ignored(self):
        grants = [Grant('n1', 'user', 'u1', 'read', expires_at=5)]
        self.assertEqual(effective_permissions(grants, ['n1'], 'u1', now=10), frozenset())

    def test_group_share(self):
        grants = [Grant('n1', 'group', 'g1', 'manage')]
        perms = effective_permissions(grants, ['n1'], 'u1', ['g1'], now=10)
        self.assertIn('manage', perms)


class TestRequire(unittest.TestCase):
    def test_missing_permission_raises(self):
        with self.assertRaises(DriveError):
            require(frozenset({'read'}), 'write')

    def test_present_permission_passes(self):
        require(frozenset({'read', 'write'}), 'write')


class TestQuota(unittest.TestCase):
    def test_within_limit(self):
        check_quota(100, 50, 1000)

    def test_exceeding_raises(self):
        with self.assertRaises(QuotaExceeded) as ctx:
            check_quota(900, 200, 1000)
        self.assertEqual(ctx.exception.remaining, 100)

    def test_zero_limit_means_unlimited(self):
        check_quota(10**12, 10**12, 0)

    def test_negative_incoming_rejected(self):
        with self.assertRaises(DriveError):
            check_quota(0, -1, 100)

    def test_resolve_quota_takes_strictest(self):
        self.assertEqual(resolve_quota(1000, 500, None, default=2000), 500)

    def test_resolve_quota_falls_back_to_default(self):
        self.assertEqual(resolve_quota(None, None, default=777), 777)


class TestNames(unittest.TestCase):
    def test_trims_whitespace(self):
        self.assertEqual(sanitize_name('  报告.pdf '), '报告.pdf')

    def test_rejects_separators(self):
        for bad in ['a/b', 'a\\b', 'a\x00b']:
            with self.assertRaises(DriveError):
                sanitize_name(bad)

    def test_rejects_dots_only(self):
        for bad in ['', '   ', '.', '..']:
            with self.assertRaises(DriveError):
                sanitize_name(bad)

    def test_rejects_too_long(self):
        with self.assertRaises(DriveError):
            sanitize_name('a' * 256)


class TestCycle(unittest.TestCase):
    def test_move_into_self(self):
        self.assertTrue(would_cycle('n1', 'n1', ['n1']))

    def test_move_into_descendant(self):
        self.assertTrue(would_cycle('n1', 'child', ['root', 'n1', 'child']))

    def test_move_to_unrelated_ok(self):
        self.assertFalse(would_cycle('n1', 'other', ['root', 'other']))

    def test_move_to_root_ok(self):
        self.assertFalse(would_cycle('n1', None, []))


class TestSort(unittest.TestCase):
    def test_ascending(self):
        self.assertEqual(normalize_sort('name'), 'name')

    def test_descending(self):
        self.assertEqual(normalize_sort('-size'), '-size')

    def test_unknown_rejected(self):
        with self.assertRaises(DriveError):
            normalize_sort('password')


if __name__ == '__main__':
    unittest.main()
