"""发布策略测试：敏感词合并、配额、域名前缀。"""

import unittest

from nodebyte.sandbox import naming
from nodebyte.sandbox.publish_policy import (
    DEFAULT_SENSITIVE,
    PublishDenied,
    PublishQuota,
    TrafficState,
    assert_container_size,
    assert_site_slot,
    assert_slug_allowed,
    assert_traffic,
    effective_blocklist,
    normalize_word,
    remaining,
)


class PrefixTest(unittest.TestCase):
    def test_三类前缀(self):
        self.assertEqual(naming.prefix_for('publish'), 'chat-')
        self.assertEqual(naming.prefix_for('preview'), 'chat-preview-')
        self.assertEqual(naming.prefix_for('profile'), 'profile-')

    def test_未知用途报错(self):
        with self.assertRaises(naming.DomainError):
            naming.prefix_for('whatever')

    def test_长前缀优先(self):
        host = naming.build_hostname('demo', 'nodebyte.cn', purpose='preview')
        self.assertEqual(host.fqdn, 'chat-preview-demo.nodebyte.cn')
        self.assertEqual(host.label, 'chat-preview-demo')

    def test_预览也不能占用保留词(self):
        with self.assertRaises(naming.DomainError):
            naming.build_hostname('admin', 'nodebyte.cn', purpose='preview')


class WordTest(unittest.TestCase):
    def test_默认词一直在(self):
        words = effective_blocklist([])
        self.assertIn('admin', words)
        self.assertTrue(DEFAULT_SENSITIVE.issubset(set(words)))

    def test_管理员只能追加(self):
        words = effective_blocklist(['MyBrand', 'chat-test'])
        self.assertIn('mybrand', words)
        self.assertIn('test', words)

    def test_去前缀归一化(self):
        self.assertEqual(normalize_word('chat-preview-Foo'), 'foo')
        self.assertEqual(normalize_word('profile-bar'), 'bar')

    def test_关闭默认词只用于内部场景(self):
        self.assertEqual(effective_blocklist(['x'], use_defaults=False), ('x',))


class QuotaTest(unittest.TestCase):
    def test_站点上限(self):
        quota = PublishQuota(max_sites=2)
        assert_site_slot(1, quota)
        with self.assertRaises(PublishDenied) as ctx:
            assert_site_slot(2, quota)
        self.assertEqual(ctx.exception.reason, 'sites_exhausted')

    def test_零表示不限(self):
        quota = PublishQuota(
            max_sites=0, max_upload_bytes_per_day=0, max_download_bytes_per_day=0
        )
        assert_site_slot(999, quota)
        assert_traffic(10**12, 10**12, quota)
        self.assertEqual(remaining(5, 0), -1)

    def test_流量上限分开算(self):
        quota = PublishQuota(max_upload_bytes_per_day=100, max_download_bytes_per_day=1000)
        with self.assertRaises(PublishDenied) as ctx:
            assert_traffic(101, 0, quota)
        self.assertEqual(ctx.exception.reason, 'upload_exceeded')
        with self.assertRaises(PublishDenied) as ctx:
            assert_traffic(0, 1001, quota)
        self.assertEqual(ctx.exception.reason, 'download_exceeded')

    def test_容器体积(self):
        with self.assertRaises(PublishDenied):
            assert_container_size(4096, PublishQuota(max_container_mb=2048))

    def test_敏感词拒绝(self):
        with self.assertRaises(PublishDenied) as ctx:
            assert_slug_allowed('login', PublishQuota())
        self.assertEqual(ctx.exception.reason, 'sensitive_word')

    def test_非法策略被拒(self):
        with self.assertRaises(PublishDenied):
            PublishQuota(max_sites=-1)
        with self.assertRaises(PublishDenied):
            PublishQuota(max_site_slug_length=2)
        with self.assertRaises(PublishDenied):
            PublishQuota.from_dict({'max_sites': 'many'})
        with self.assertRaises(PublishDenied):
            PublishQuota.from_dict({'sensitive_words': 'abc'})

    def test_往返序列化(self):
        quota = PublishQuota(max_sites=5, sensitive_words=('foo', 'bar'))
        back = PublishQuota.from_dict(quota.as_dict())
        self.assertEqual(back.max_sites, 5)
        self.assertEqual(back.sensitive_words, ('foo', 'bar'))
        self.assertTrue(back.use_default_sensitive)

    def test_状态汇总(self):
        state = TrafficState(uploaded=10, downloaded=20, sites=1, quota=PublishQuota(max_sites=3))
        data = state.as_dict()
        self.assertEqual(data['sites_remaining'], 2)
        self.assertEqual(data['quota']['max_sites'], 3)
        state.check_all(adding_site=True)


if __name__ == '__main__':
    unittest.main()
