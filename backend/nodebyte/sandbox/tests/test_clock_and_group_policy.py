"""时间服务与分组配额测试。"""

import unittest

from nodebyte.runtime.clock import ClockError, TimeSettings, describe, offset_label, validate_timezone
from nodebyte.sandbox.publish_policy import (
    PublishDenied,
    PublishQuota,
    addresses,
    assert_hostname_in_base,
    merge_quotas,
    resolve_for_user,
    validate_base_domain,
    validate_override,
)


class ClockTest(unittest.TestCase):
    def test_默认北京时间(self):
        settings = TimeSettings()
        self.assertEqual(settings.timezone, 'Asia/Shanghai')
        self.assertEqual(offset_label('Asia/Shanghai'), 'UTC+08:00')

    def test_描述含可用句子(self):
        data = describe(TimeSettings(timezone='Asia/Shanghai'))
        self.assertIn('当前时间', data['sentence'])
        self.assertIn('UTC+08:00', data['sentence'])
        self.assertIn('唯一时间基准', data['for_ai'])
        # iso 里带 +08:00 偏移，所以是 25 个字符
        self.assertEqual(len(data['iso']), len('2026-12-27T15:04:05+08:00'))

    def test_格式切换(self):
        short = describe(TimeSettings(format='short'))
        self.assertEqual(len(short['human']), len('12-27 15:04'))
        iso = describe(TimeSettings(format='iso'))
        self.assertIn('T', iso['human'])

    def test_未知时区被拒(self):
        with self.assertRaises(ClockError):
            validate_timezone('Mars/Olympus')

    def test_非法格式被拒(self):
        with self.assertRaises(ClockError):
            TimeSettings(format='weird')

    def test_可关闭指令句(self):
        data = describe(TimeSettings(instruct_ai=False))
        self.assertNotIn('唯一时间基准', data['for_ai'])


class DomainTest(unittest.TestCase):
    def test_合法域名(self):
        self.assertEqual(validate_base_domain('NodeByte.CN'), 'nodebyte.cn')

    def test_协议与路径被拒(self):
        for bad in ('https://nodebyte.cn', 'nodebyte.cn/x', 'nodebyte.cn:8443', '*.nodebyte.cn'):
            with self.assertRaises(PublishDenied):
                validate_base_domain(bad)

    def test_单级域名被拒(self):
        with self.assertRaises(PublishDenied):
            validate_base_domain('localhost')

    def test_主机名必须在基础域下(self):
        self.assertEqual(
            assert_hostname_in_base('chat-demo.nodebyte.cn', 'nodebyte.cn'),
            'chat-demo.nodebyte.cn',
        )

    def test_后缀伪装被拒(self):
        with self.assertRaises(PublishDenied):
            assert_hostname_in_base('chat-evilnodebyte.cn', 'nodebyte.cn')

    def test_多层子域被拒(self):
        with self.assertRaises(PublishDenied):
            assert_hostname_in_base('a.b.nodebyte.cn', 'nodebyte.cn')

    def test_三地址(self):
        urls = addresses('nodebyte.cn', 'demo')
        self.assertEqual(urls['publish_url'], 'https://chat-demo.nodebyte.cn')
        self.assertEqual(urls['preview_url'], 'https://chat-preview-demo.nodebyte.cn')
        self.assertEqual(urls['profile_url'], 'https://profile-demo.nodebyte.cn')


class MergeTest(unittest.TestCase):
    def test_分组取最严(self):
        base = PublishQuota(max_sites=5, max_upload_bytes_per_day=1000)
        merged = merge_quotas(base, [{'max_sites': 3}, {'max_sites': 4}])
        self.assertEqual(merged.max_sites, 3)

    def test_零表示不限不参与比较(self):
        base = PublishQuota(max_sites=0)
        merged = merge_quotas(base, [{'max_sites': 0}, {'max_sites': 2}])
        self.assertEqual(merged.max_sites, 2)

    def test_放宽被拒(self):
        base = PublishQuota(max_sites=3)
        with self.assertRaises(PublishDenied) as ctx:
            validate_override(base, {'max_sites': 0})
        self.assertEqual(ctx.exception.reason, 'looser_than_base')
        with self.assertRaises(PublishDenied):
            validate_override(base, {'max_sites': 9})

    def test_不得关闭默认敏感词(self):
        with self.assertRaises(PublishDenied):
            validate_override(PublishQuota(), {'use_default_sensitive': False})

    def test_不得改基础域名(self):
        with self.assertRaises(PublishDenied):
            validate_override(PublishQuota(base_domain='nodebyte.cn'), {'base_domain': 'evil.cn'})

    def test_敏感词并集(self):
        base = PublishQuota(sensitive_words=('a',))
        merged = merge_quotas(base, [{'sensitive_words': ['B']}])
        self.assertIn('a', merged.sensitive_words)
        self.assertIn('b', merged.sensitive_words)

    def test_按分组与个人解析(self):
        base = PublishQuota(max_sites=5, sensitive_words=(), base_domain='nodebyte.cn')
        quota = resolve_for_user(
            base,
            {'g1': {'max_sites': 2}, 'g2': {'max_sites': 4}},
            ['g1', 'g2'],
            {'max_sites': 1},
        )
        self.assertEqual(quota.max_sites, 1)
        # 个人没有覆盖的字段沿用分组
        quota2 = resolve_for_user(base, {'g1': {'max_sites': 2}}, ['g1'], None)
        self.assertEqual(quota2.max_sites, 2)
        self.assertEqual(quota2.base_domain, 'nodebyte.cn')

    def test_未知分组忽略(self):
        base = PublishQuota(max_sites=5)
        self.assertEqual(resolve_for_user(base, {}, ['ghost'], None).max_sites, 5)


if __name__ == '__main__':
    unittest.main()
