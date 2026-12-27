"""分享策略、OAuth 逻辑与进程白名单测试。"""

import base64
import hashlib
import unittest
from urllib.parse import parse_qs, urlparse

from nodebyte.oauth_server.logic import (
    ClientSpec,
    OAuthError,
    build_redirect,
    hash_token,
    match_redirect,
    new_client_secret,
    select_scopes,
    sign_id_token,
    token_expired,
    validate_redirect_uri,
    verify_client_secret,
    verify_pkce,
)
from nodebyte.sandbox.processes import inspect, should_stop
from nodebyte.sandbox.shares import (
    ShareError,
    SharePolicy,
    can_join,
    clamp_controllers,
    describe,
    expired,
    resolve_role,
)


class PkceTest(unittest.TestCase):
    def test_s256_标准向量(self):
        # RFC 7636 附录 B 的示例
        verifier = 'dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk'
        challenge = 'E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM'
        self.assertTrue(verify_pkce(verifier, challenge, 'S256'))

    def test_错误校验值被拒(self):
        self.assertFalse(verify_pkce('abc', 'wrong', 'S256'))

    def test_plain_模式(self):
        self.assertTrue(verify_pkce('abc', 'abc', 'plain'))
        self.assertFalse(verify_pkce('abc', 'abd', 'plain'))

    def test_未知方法被拒(self):
        self.assertFalse(verify_pkce('abc', 'abc', 'MD5'))


class ClientTest(unittest.TestCase):
    def test_回调必须完全相等(self):
        self.assertEqual(
            match_redirect(['https://a.cn/cb'], 'https://a.cn/cb'), 'https://a.cn/cb'
        )
        with self.assertRaises(OAuthError):
            match_redirect(['https://a.cn/cb'], 'https://a.cn/cb/evil')

    def test_只允许_https_或本机_http(self):
        validate_redirect_uri('https://a.cn/cb')
        validate_redirect_uri('http://localhost:3000/cb')
        for bad in ('http://evil.cn/cb', 'https://a.cn/cb#frag', 'ftp://a.cn/cb'):
            with self.assertRaises(OAuthError):
                validate_redirect_uri(bad)

    def test_scope_必须是子集(self):
        self.assertEqual(select_scopes('openid profile', ['openid', 'profile']), ('openid', 'profile'))
        with self.assertRaises(OAuthError):
            select_scopes('openid admin', ['openid'])

    def test_自动补_openid(self):
        self.assertEqual(select_scopes('profile', ['openid', 'profile'])[0], 'openid')

    def test_客户端名校验(self):
        with self.assertRaises(OAuthError):
            ClientSpec(name='  ', redirect_uris=('https://a.cn/cb',))
        ClientSpec(name='my app', redirect_uris=('https://a.cn/cb',))

    def test_密钥只比对哈希(self):
        secret, digest = new_client_secret()
        self.assertTrue(verify_client_secret(secret, digest))
        self.assertFalse(verify_client_secret('other', digest))
        self.assertNotIn(secret, digest)

    def test_id_token_claims(self):
        import jwt

        token = sign_id_token(
            secret='s3cret',
            issuer='https://x/api/v1/oauth',
            client_id='nb_1',
            user_id='u1',
            email='a@b.c',
            name='张三',
            scopes=('openid', 'profile', 'email'),
        )
        claims = jwt.decode(token, 's3cret', algorithms=['HS256'], audience='nb_1')
        self.assertEqual(claims['sub'], 'u1')
        self.assertEqual(claims['name'], '张三')
        self.assertTrue(claims['email_verified'])

    def test_过期判断(self):
        self.assertTrue(token_expired(100, now=100))
        self.assertFalse(token_expired(101, now=100))

    def test_令牌哈希稳定(self):
        self.assertEqual(hash_token('abc'), hashlib.sha256(b'abc').hexdigest())

    def test_回调拼接保留_state(self):
        url = build_redirect('https://a.cn/cb', {'code': 'c1', 'state': 'xyz'})
        query = parse_qs(urlparse(url).query)
        self.assertEqual(query['code'], ['c1'])
        self.assertEqual(query['state'], ['xyz'])


class ShareTest(unittest.TestCase):
    def test_免登录不能同时允许控制(self):
        with self.assertRaises(ShareError):
            SharePolicy(allow_anonymous=True, allow_control=True)

    def test_未登录默认被拦(self):
        policy = SharePolicy()
        allowed, reason = can_join(policy, logged_in=False)
        self.assertFalse(allowed)
        self.assertIn('登录', reason)

    def test_免登录只读可进(self):
        policy = SharePolicy(allow_anonymous=True, allow_control=False)
        allowed, _ = can_join(policy, logged_in=False)
        self.assertTrue(allowed)

    def test_控制位满时降级(self):
        policy = SharePolicy(max_controllers=1, allow_preempt=False)
        role, note = resolve_role(policy, logged_in=True, owner=False, requested='controller', current_controllers=1)
        self.assertEqual(role, 'viewer')
        self.assertIn('已满', note)

    def test_允许抢占时接管(self):
        policy = SharePolicy(max_controllers=1, allow_preempt=True)
        role, note = resolve_role(policy, logged_in=True, owner=False, requested='controller', current_controllers=1)
        self.assertEqual(role, 'controller')
        self.assertIn('接管', note)

    def test_房主恒为控制者(self):
        policy = SharePolicy(allow_control=False, max_controllers=0)
        role, _ = resolve_role(policy, logged_in=True, owner=True, requested='controller')
        self.assertEqual(role, 'controller')

    def test_关闭控制后只能看(self):
        policy = SharePolicy(allow_control=False, max_controllers=3)
        role, _ = resolve_role(policy, logged_in=True, owner=False, requested='controller', current_controllers=0)
        self.assertEqual(role, 'viewer')

    def test_控制器数受管理员上限(self):
        self.assertEqual(clamp_controllers(5, 2), 2)
        self.assertEqual(clamp_controllers(5, 0), 0)

    def test_说明文字(self):
        policy = SharePolicy(allow_anonymous=False, max_controllers=2)
        self.assertIn('需登录', describe(policy)['summary'])
        self.assertIn('2 人', describe(policy)['summary'])

    def test_过期(self):
        self.assertTrue(expired(10, now=11))
        self.assertFalse(expired(10, now=9))

    def test_非法模式(self):
        with self.assertRaises(ShareError):
            SharePolicy(mode='telepathy')

    def test_往返序列化(self):
        policy = SharePolicy(mode='conversation', max_controllers=2)
        back = SharePolicy.from_dict(policy.as_dict())
        self.assertEqual(back.mode, 'conversation')
        self.assertEqual(back.max_controllers, 2)


class ProcessTest(unittest.TestCase):
    def test_正常进程健康(self):
        report = inspect(['tini', 'Xvfb', 'xfwm4', 'selkies'], required=('tini', 'Xvfb'))
        self.assertTrue(report.healthy)
        self.assertFalse(should_stop(report))

    def test_高危进程必须停(self):
        report = inspect(['tini', 'Xvfb', 'xmrig'], required=('tini', 'Xvfb'))
        self.assertIn('xmrig', report.forbidden)
        self.assertTrue(should_stop(report))

    def test_缺必备进程算失活(self):
        report = inspect(['tini'], required=('tini', 'Xvfb'))
        self.assertIn('xvfb', report.missing)
        self.assertTrue(should_stop(report))

    def test_多余进程可配置是否停(self):
        report = inspect(['tini', 'Xvfb', 'weird'], required=('tini', 'Xvfb'))
        self.assertIn('weird', report.unexpected)
        self.assertFalse(should_stop(report))
        self.assertTrue(should_stop(report, stop_on_unexpected=True))

    def test_空进程表算失活(self):
        report = inspect([], required=('tini',))
        self.assertFalse(report.alive)
        self.assertTrue(should_stop(report))

    def test_云手机白名单(self):
        report = inspect(['init', 'surfaceflinger', 'zygote'], kind='phone', required=('init',))
        self.assertTrue(report.healthy)


if __name__ == '__main__':
    unittest.main()
