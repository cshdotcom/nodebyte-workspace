"""Cloudflare 凭据与发布守卫测试（不联网，用 MockTransport）。"""

import unittest

import httpx

from nodebyte.runtime.cf_settings import CfConfigError, CfSettings, mask, verify


class SettingsTest(unittest.TestCase):
    def test_空配置不算就绪(self):
        self.assertFalse(CfSettings().configured)
        self.assertTrue(CfSettings(token='t', zone_id='z').configured)

    def test_掩码不泄露(self):
        masked = CfSettings(token='abcdefghijklmnop').as_dict()
        self.assertEqual(masked['token'], '已配置')
        self.assertNotIn('abcdefghijklmnop', str(masked))
        self.assertEqual(mask('abcdefghijklmnop'), 'abcd****mnop')
        self.assertEqual(mask('short'), '****')

    def test_回传掩码不覆盖原值(self):
        settings = CfSettings.from_dict({'token': '已配置', 'zone_id': 'z'})
        self.assertEqual(settings.token, '')
        self.assertEqual(settings.zone_id, 'z')

    def test_域名不许带协议(self):
        with self.assertRaises(CfConfigError):
            CfSettings(base_domain='https://nodebyte.cn')


class VerifyTest(unittest.IsolatedAsyncioTestCase):
    def transport(self, handler):
        return httpx.MockTransport(handler)

    async def test_全部通过(self):
        def handler(request):
            if request.url.path.endswith('/user/tokens/verify'):
                return httpx.Response(200, json={'success': True, 'result': {'status': 'active'}})
            if '/zones/' in request.url.path:
                return httpx.Response(200, json={'success': True, 'result': {'name': 'nodebyte.cn'}})
            return httpx.Response(200, json={'success': True, 'result': {'name': 'nb', 'status': 'healthy'}})

        result = await verify(
            CfSettings(token='t', zone_id='z', account_id='a', tunnel_id='tun'),
            transport=self.transport(handler),
        )
        self.assertTrue(result['ok'])
        self.assertEqual(result['zone_name'], 'nodebyte.cn')
        self.assertEqual(result['tunnel_status'], 'healthy')

    async def test_token_失效(self):
        def handler(request):
            return httpx.Response(200, json={'success': False, 'errors': [{'message': 'bad'}]})

        result = await verify(CfSettings(token='t'), transport=self.transport(handler))
        self.assertFalse(result['token'])
        self.assertFalse(result['ok'])
        self.assertTrue(result['details'])

    async def test_未填_token_直接报错(self):
        with self.assertRaises(CfConfigError):
            await verify(CfSettings())


if __name__ == '__main__':
    unittest.main()
