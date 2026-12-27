"""外部知识库权限与范围规则的单元测试。

这些规则决定"谁能让 AI 读哪一段外部笔记"，写错就是越权，
所以每条语义都单独钉死。
"""

from __future__ import annotations

import unittest

from nodebyte.external_kb.base import Item, in_path
from nodebyte.external_kb.scopes import (
    Grant,
    Scope,
    can_ai_read,
    can_manage,
    effective_permissions,
    expand,
    in_scope,
)


class TestExpand(unittest.TestCase):
    def test_write_implies_read(self):
        self.assertEqual(expand('write'), frozenset({'read', 'write'}))

    def test_admin_implies_everything(self):
        self.assertEqual(expand('admin'), frozenset({'read', 'write', 'ai_read', 'admin'}))

    def test_unknown_permission_rejected(self):
        with self.assertRaises(ValueError):
            expand('superuser')


class TestGrant(unittest.TestCase):
    def test_user_grant_needs_id(self):
        with self.assertRaises(ValueError):
            Grant('user', None, 'read')

    def test_anyone_needs_no_id(self):
        self.assertTrue(Grant('anyone', None, 'read').matches('u1', []))

    def test_group_grant_matches_membership(self):
        grant = Grant('group', 'g1', 'read')
        self.assertTrue(grant.matches('u1', ['g1', 'g2']))
        self.assertFalse(grant.matches('u1', ['g9']))


class TestEffectivePermissions(unittest.TestCase):
    def test_union_of_matching_grants(self):
        grants = [Grant('user', 'u1', 'read'), Grant('group', 'g1', 'write')]
        permissions = effective_permissions(grants, 'u1', ['g1'])
        self.assertEqual(permissions, frozenset({'read', 'write'}))

    def test_unrelated_grants_ignored(self):
        self.assertEqual(effective_permissions([Grant('user', 'u2', 'read')], 'u1', []), frozenset())

    def test_admin_override(self):
        self.assertIn('admin', effective_permissions([], 'u1', [], is_admin=True))

    def test_ai_read_implies_read(self):
        permissions = effective_permissions([Grant('anyone', None, 'ai_read')], 'u1', [])
        self.assertTrue(can_ai_read(permissions))
        self.assertIn('read', permissions)
        self.assertFalse(can_manage(permissions))


class TestScope(unittest.TestCase):
    def test_requires_root(self):
        with self.assertRaises(ValueError):
            Scope('')

    def test_label_conflict_rejected(self):
        with self.assertRaises(ValueError):
            Scope('n1', include_labels=('kb',), exclude_labels=('kb',))

    def test_include_requires_all(self):
        scope = Scope('n1', include_labels=('kb', 'public'))
        self.assertTrue(scope.accepts_labels(['kb', 'public', 'extra']))
        self.assertFalse(scope.accepts_labels(['kb']))

    def test_exclude_wins(self):
        scope = Scope('n1', exclude_labels=('draft',))
        self.assertFalse(scope.accepts_labels(['draft']))
        self.assertTrue(scope.accepts_labels(['final']))

    def test_no_filter_accepts_all(self):
        self.assertTrue(Scope('n1').accepts_labels([]))


class TestInScope(unittest.TestCase):
    def test_recursive_descendant(self):
        scope = Scope('root', recursive=True)
        self.assertTrue(in_scope(['top', 'root', 'child', 'grand'], scope))

    def test_recursive_rejects_sibling(self):
        self.assertFalse(in_scope(['top', 'other', 'child'], Scope('root', recursive=True)))

    def test_non_recursive_child_ok(self):
        self.assertTrue(in_scope(['top', 'root', 'child'], Scope('root', recursive=False)))

    def test_non_recursive_grandchild_rejected(self):
        self.assertFalse(in_scope(['top', 'root', 'child', 'grand'], Scope('root', recursive=False)))

    def test_empty_path(self):
        self.assertFalse(in_scope([], Scope('root')))

    def test_generic_path_helper_agrees(self):
        self.assertTrue(in_path(['a', 'root', 'b'], 'root', True))
        self.assertFalse(in_path(['a', 'root', 'b', 'c'], 'root', False))


class TestItem(unittest.TestCase):
    def test_text_kinds(self):
        self.assertTrue(Item('n1', '标题', kind='text').is_text)
        self.assertTrue(Item('n1', '标题', kind='markdown').is_text)
        self.assertFalse(Item('n1', '图片', kind='image').is_text)


if __name__ == '__main__':
    unittest.main()
