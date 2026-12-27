"""MCP 落盘与能力开关测试。"""

import base64
import tempfile
import unittest
from pathlib import Path

from nodebyte.mcp_gateway.apply import compose_text, offload_files, offload_text, workspace_root
from nodebyte.mcp_gateway.capabilities import (
    Capabilities,
    CapabilityDenied,
    assert_can_create,
    merge,
    resolve_capabilities,
    validate_override,
)
from nodebyte.mcp_gateway.policy import McpDefaults, McpPolicyError
from nodebyte.mcp_gateway.spool import (
    cleanup,
    decode_media,
    human_size,
    list_spooled,
    should_offload,
    spool,
    wrap_result,
)


class PolicyTest(unittest.TestCase):
    def test_默认预算(self):
        policy = McpDefaults()
        self.assertEqual(policy.inline_budget('text'), 16 * 1024)
        self.assertEqual(policy.inline_budget('image'), 0)

    def test_媒体预算恒为零(self):
        self.assertTrue(should_offload('image', 'x' * 10, McpDefaults()))

    def test_小文本内联(self):
        self.assertFalse(should_offload('text', 'hello', McpDefaults()))

    def test_路径不许逃逸(self):
        with self.assertRaises(McpPolicyError):
            McpDefaults(workspace_dir='../etc')
        with self.assertRaises(McpPolicyError):
            McpDefaults(workspace_dir='/abs')

    def test_非法数值被拒(self):
        with self.assertRaises(McpPolicyError):
            McpDefaults(max_file_mb=0)
        with self.assertRaises(McpPolicyError):
            McpDefaults(default_timeout=0)

    def test_往返(self):
        policy = McpDefaults(max_inline_bytes=1024, enabled_servers=('a',))
        back = McpDefaults.from_dict(policy.as_dict())
        self.assertEqual(back.max_inline_bytes, 1024)
        self.assertEqual(back.enabled_servers, ('a',))


class SpoolTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_大文本落盘(self):
        saved = spool('x' * 100, workspace=self.root, policy=McpDefaults(), tool='big')
        self.assertTrue(Path(saved.path).exists())
        self.assertEqual(saved.size, 100)
        self.assertTrue(saved.rel_path.startswith('mcp/'))
        self.assertIn('已落盘', saved.as_stub())

    def test_同内容去重(self):
        first = spool('same', workspace=self.root, tool='t')
        second = spool('same', workspace=self.root, tool='t')
        self.assertEqual(first.path, second.path)
        # 同内容只写一份文件
        self.assertEqual(len([p for p in self.root.rglob('*') if p.is_file()]), 1)
        self.assertEqual(list_spooled(self.root)[0]['size'], 4)

    def test_图片按字节写(self):
        raw = b'\x89PNG\r\n\x1a\n' + b'0' * 32
        url = 'data:image/png;base64,' + base64.b64encode(raw).decode()
        self.assertEqual(decode_media(url), raw)
        saved = spool(url, workspace=self.root, kind='image', tool='shot')
        self.assertTrue(saved.path.endswith('.png'))
        self.assertEqual(Path(saved.path).read_bytes(), raw)

    def test_超单文件上限被拒(self):
        with self.assertRaises(Exception):
            spool(b'0' * (2 * 1024 * 1024), workspace=self.root, policy=McpDefaults(max_file_mb=1))

    def test_wrap_小结果内联(self):
        wrapped = wrap_result('ok', workspace=self.root, policy=McpDefaults())
        self.assertFalse(wrapped['offloaded'])
        self.assertEqual(wrapped['content'], 'ok')

    def test_wrap_大结果落盘(self):
        wrapped = wrap_result('y' * 20000, workspace=self.root, policy=McpDefaults())
        self.assertTrue(wrapped['offloaded'])
        self.assertIn('path', wrapped)
        self.assertLessEqual(len(wrapped['preview']), McpDefaults().preview_chars)

    def test_保留天数清理(self):
        saved = spool('old', workspace=self.root, policy=McpDefaults())
        old = Path(saved.path)
        old.touch()
        import os
        import time

        past = time.time() - 40 * 86400
        os.utime(old, (past, past))
        removed = cleanup(self.root, McpDefaults(retention_days=7))
        self.assertEqual(removed, 1)
        self.assertEqual(cleanup(self.root, McpDefaults(retention_days=0)), 0)

    def test_文件命中不落盘(self):
        kept, offloaded = offload_files(
            [{'type': 'image', 'url': 'https://example.com/a.png'}],
            workspace=self.root,
            policy=McpDefaults(),
        )
        self.assertEqual(len(kept), 1)
        self.assertEqual(offloaded, [])

    def test_文本超预算落盘并拼接(self):
        text = offload_text('z' * 30000, workspace=self.root, policy=McpDefaults(), tool='t')
        self.assertIsNotNone(text)
        merged = compose_text('done', text, [])
        self.assertIn('done', merged)
        self.assertIn('已落盘', merged)

    def test_工作区根目录来自环境(self):
        self.assertTrue(str(workspace_root()).endswith('workspaces') or workspace_root().is_absolute())

    def test_人类可读大小(self):
        self.assertEqual(human_size(900), '900B')
        self.assertEqual(human_size(2048), '2.0KB')


class CapabilityTest(unittest.TestCase):
    def test_默认允许但有上限(self):
        caps = Capabilities()
        self.assertTrue(caps.allowed('mcp_server'))
        self.assertEqual(caps.limit('skill'), 20)
        assert_can_create(caps, 'skill', 19)

    def test_管理员可整体关闭(self):
        caps = Capabilities(allow_user_mcp_servers=False)
        with self.assertRaises(CapabilityDenied):
            assert_can_create(caps, 'mcp_server')

    def test_数量到顶被拦(self):
        caps = Capabilities(max_connectors_per_user=2)
        with self.assertRaises(CapabilityDenied):
            assert_can_create(caps, 'connector', 2)

    def test_未知类型报错(self):
        with self.assertRaises(CapabilityDenied):
            Capabilities().allowed('telepathy')

    def test_覆盖不能放宽为真(self):
        base = Capabilities(allow_user_skills=False)
        with self.assertRaises(ValueError):
            validate_override(base, {'allow_user_skills': True})

    def test_覆盖不能改成不限(self):
        with self.assertRaises(ValueError):
            validate_override(Capabilities(max_skills_per_user=5), {'max_skills_per_user': 0})

    def test_与合并取最严(self):
        merged = merge(Capabilities(), [{'allow_user_connectors': False}, {'max_skills_per_user': 3}])
        self.assertFalse(merged.allow_user_connectors)
        self.assertEqual(merged.max_skills_per_user, 3)

    def test_按分组个人解析(self):
        base = Capabilities(max_mcp_servers_per_user=5)
        caps = resolve_capabilities(
            base, {'g1': {'max_mcp_servers_per_user': 1}}, ['g1'], {'allow_user_skills': False}
        )
        self.assertEqual(caps.max_mcp_servers_per_user, 1)
        self.assertFalse(caps.allow_user_skills)
        self.assertTrue(caps.allow_user_connectors)


if __name__ == '__main__':
    unittest.main()
