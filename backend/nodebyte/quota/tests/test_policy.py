"""配额继承规则的单元测试。

重点验证三类合并语义（数量取 min、开关取 and、白名单取交集），
以及"用户级只能更严"这条闸门。规则写错会直接导致越权，所以逐条钉死。
"""

from __future__ import annotations

import unittest

from nodebyte.quota.policy import (
    Effective,
    PolicyLayer,
    known_fields,
    resolve,
    validate_user_override,
)


def _policy(**kwargs) -> PolicyLayer:
    """按需构造一层策略，默认 system 层。"""

    scope = kwargs.pop('scope', 'system')
    scope_id = kwargs.pop('scope_id', None)
    return PolicyLayer(scope=scope, scope_id=scope_id, **kwargs)


class TestLayerValidation(unittest.TestCase):
    def test_unknown_scope_rejected(self):
        with self.assertRaises(ValueError):
            _policy(scope='galaxy')

    def test_duplicate_scope_rejected(self):
        with self.assertRaises(ValueError):
            resolve([_policy(mem_mb=1024), _policy(mem_mb=2048)])


class TestNumericResolution(unittest.TestCase):
    def test_takes_strictest_of_all_layers(self):
        eff = resolve([
            _policy(scope='system', mem_mb=8192),
            _policy(scope='group', scope_id='g1', mem_mb=4096),
            _policy(scope='user', scope_id='u1', mem_mb=6144),
        ])
        self.assertEqual(eff['mem_mb'].value, 4096)
        # 来源必须指向真正生效的那一层
        self.assertEqual(eff['mem_mb'].source, 'group')
        self.assertEqual(eff['mem_mb'].source_id, 'g1')

    def test_more_specific_cannot_exceed_upper_bound(self):
        eff = resolve([
            _policy(scope='system', ttl_minutes=240),
            _policy(scope='user', scope_id='u1', ttl_minutes=720),
        ])
        self.assertEqual(eff['ttl_minutes'].value, 240)

    def test_zero_is_not_none(self):
        """显式 0 与"未设置"必须区分开：0 表示禁止。"""

        eff = resolve([
            _policy(scope='system', max_phones=3),
            _policy(scope='user', scope_id='u1', max_phones=0),
        ])
        self.assertEqual(eff['max_phones'].value, 0)

    def test_unset_everywhere_is_absent(self):
        eff = resolve([_policy(scope='system', mem_mb=1024)])
        self.assertNotIn('gpu_count', eff)

    def test_float_resolution(self):
        eff = resolve([
            _policy(scope='system', cpu_cores=8),
            _policy(scope='group', scope_id='g', cpu_cores=2.5),
        ])
        self.assertEqual(eff['cpu_cores'].value, 2.5)


class TestBooleanResolution(unittest.TestCase):
    def test_any_false_wins(self):
        eff = resolve([
            _policy(scope='system', allow_microphone=True),
            _policy(scope='group', scope_id='g', allow_microphone=False),
            _policy(scope='user', scope_id='u', allow_microphone=True),
        ])
        self.assertFalse(eff['allow_microphone'].value)
        self.assertEqual(eff['allow_microphone'].source, 'group')

    def test_all_true_stays_true(self):
        eff = resolve([
            _policy(scope='system', allow_anonymous_share=True),
            _policy(scope='user', scope_id='u', allow_anonymous_share=True),
        ])
        self.assertTrue(eff['allow_anonymous_share'].value)
        self.assertEqual(eff['allow_anonymous_share'].source, 'user')


class TestListResolution(unittest.TestCase):
    def test_intersection(self):
        eff = resolve([
            _policy(scope='system', allowed_templates=('a', 'b', 'c')),
            _policy(scope='group', scope_id='g', allowed_templates=('b', 'c', 'd')),
            _policy(scope='user', scope_id='u', allowed_templates=('c',)),
        ])
        self.assertEqual(eff['allowed_templates'].value, ('c',))

    def test_unlimited_layer_is_ignored(self):
        eff = resolve([
            _policy(scope='system', allowed_templates=('a', 'b')),
            _policy(scope='user', scope_id='u'),
        ])
        self.assertEqual(eff['allowed_templates'].value, ('a', 'b'))

    def test_disjoint_becomes_empty(self):
        eff = resolve([
            _policy(scope='system', allowed_templates=('a',)),
            _policy(scope='group', scope_id='g', allowed_templates=('b',)),
        ])
        self.assertEqual(eff['allowed_templates'].value, ())


class TestUserOverride(unittest.TestCase):
    def setUp(self):
        self.base = resolve([_policy(scope='group', scope_id='g', mem_mb=4096, allow_microphone=False)])

    def test_cannot_raise_numeric(self):
        with self.assertRaises(ValueError):
            validate_user_override(self.base.get('mem_mb'), 8192, 'mem_mb')

    def test_can_lower_numeric(self):
        validate_user_override(self.base.get('mem_mb'), 1024, 'mem_mb')

    def test_cannot_enable_disabled_bool(self):
        with self.assertRaises(ValueError):
            validate_user_override(self.base.get('allow_microphone'), True, 'allow_microphone')

    def test_can_disable_enabled_bool(self):
        validate_user_override(Effective('allow_microphone', True, 'system'), False, 'allow_microphone')

    def test_no_base_allows_anything(self):
        validate_user_override(None, 99999, 'mem_mb')


class TestSchema(unittest.TestCase):
    def test_known_fields_match_columns(self):
        fields = known_fields()
        self.assertIn('mem_mb', fields)
        self.assertIn('scope', fields)
        self.assertIn('allowed_templates', fields)

    def test_effective_as_dict(self):
        payload = Effective('mem_mb', 1024, 'user', 'u1').as_dict()
        self.assertEqual(payload['source'], 'user')
        self.assertEqual(payload['value'], 1024)


if __name__ == '__main__':
    unittest.main()
