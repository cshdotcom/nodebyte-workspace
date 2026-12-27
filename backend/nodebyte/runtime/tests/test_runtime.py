"""运行时编排的单元测试：容器参数、隧道配置、编排顺序。

没有 docker 守护进程也能测的部分，全部在这里钉死：
安全参数有没有真的写进去、域名规则对不对、编排顺序是不是先建卷再起容器。
真实起容器属于集成测试，需要宿主有 Docker，不在此文件伪造。
"""

from __future__ import annotations

import json
import unittest

from nodebyte.runtime.orchestrator import (
    LaunchRequest,
    Orchestrator,
    build_spec,
    container_name,
    volume_name,
)
from nodebyte.runtime.spec import PhoneSpec, PortBinding, SandboxSpec, SpecError
from nodebyte.runtime.tunnel import (
    Route,
    TunnelConfig,
    TunnelError,
    build_ingress,
    service_for_container,
)
from nodebyte.sandbox.lifecycle import Action, Policy


class TestSandboxSpec(unittest.TestCase):
    def _spec(self, **kwargs) -> SandboxSpec:
        base = dict(name='nb-ws-1', image='img:1', workspace_volume='vol-1')
        base.update(kwargs)
        return SandboxSpec(**base)

    def test_requires_volume(self):
        with self.assertRaises(SpecError):
            SandboxSpec(name='n', image='i')

    def test_privileged_rejected_for_workspace(self):
        with self.assertRaises(SpecError):
            self._spec(privileged=True)

    def test_security_options_present(self):
        body = self._spec().to_create_kwargs()['body']
        host = body['HostConfig']
        self.assertIn('no-new-privileges:true', host['SecurityOpt'])
        self.assertTrue(body['ReadonlyRootfs'])
        self.assertIn('no-new-privileges', str(host['SecurityOpt']))
        # 不允许把宿主 docker.sock 挂进去
        self.assertFalse(any('docker.sock' in bind for bind in host['Binds']))

    def test_memory_limits(self):
        host = self._spec(mem_mb=2048).to_create_kwargs()['body']['HostConfig']
        self.assertEqual(host['Memory'], 2048 * 1024 * 1024)
        # swap 与内存相等 = 关闭 swap，避免绕过限制
        self.assertEqual(host['MemorySwap'], host['Memory'])

    def test_cpu_conversion(self):
        host = self._spec(cpu=1.5).to_create_kwargs()['body']['HostConfig']
        self.assertEqual(host['NanoCpus'], 1_500_000_000)

    def test_ports_mapping(self):
        spec = self._spec(ports=(PortBinding(3000, 8080),))
        payload = spec.to_create_kwargs()['body']
        self.assertIn('3000/tcp', payload['ExposedPorts'])
        self.assertEqual(payload['HostConfig']['PortBindings']['3000/tcp'][0]['HostPort'], '8080')

    def test_workspace_mount(self):
        host = self._spec(workspace_volume='vol-x').to_create_kwargs()['body']['HostConfig']
        self.assertIn('vol-x:/workspace', host['Binds'])

    def test_tmpfs_size_parsing(self):
        spec = self._spec(tmpfs={'/tmp': '512m'})
        self.assertEqual(spec.to_create_kwargs()['body']['HostConfig']['Tmpfs']['/tmp'], '512m')
        self.assertEqual(spec._parse_size('512m'), 512 * 1024 * 1024)

    def test_bad_cpu(self):
        with self.assertRaises(SpecError):
            self._spec(cpu=0)

    def test_small_memory_rejected(self):
        with self.assertRaises(SpecError):
            self._spec(mem_mb=64)


class TestPhoneSpec(unittest.TestCase):
    def _phone(self) -> PhoneSpec:
        return PhoneSpec(
            name='nb-phone-1',
            image='redroid/redroid:14.0.0_64only',
            workspace_volume='vol-phone',
            mem_mb=3072,
            android_id='nodebyte-abc',
        )

    def test_privileged_allowed(self):
        body = self._phone().to_create_kwargs()['body']
        self.assertTrue(body['HostConfig']['Privileged'])

    def test_binder_mounts(self):
        binds = self._phone().to_create_kwargs()['body']['HostConfig']['Binds']
        self.assertIn('vol-phone:/data', binds)
        self.assertIn('vol-phone-binderfs:/dev/binderfs', binds)

    def test_android_id_env(self):
        env = self._phone().to_create_kwargs()['body']['Env']
        self.assertTrue(any(item.startswith('androidboot.redroid_android_id=') for item in env))

    def test_requires_volume(self):
        with self.assertRaises(SpecError):
            PhoneSpec(name='p', image='i', mem_mb=2048)


class TestNaming(unittest.TestCase):
    def test_container_name_shape(self):
        name = container_name('owner-uuid', 'conv-uuid', 'workspace')
        self.assertTrue(name.startswith('nb-workspace-'))
        self.assertLessEqual(len(name), 40)

    def test_volume_matches_container_scope(self):
        self.assertTrue(volume_name('o', 'c', 'phone').endswith('-vol'))

    def test_shared_conversation(self):
        self.assertIn('shared', container_name('o', None, 'workspace'))


class TestBuildSpec(unittest.TestCase):
    def test_workspace_spec(self):
        spec = build_spec(LaunchRequest(owner_id='u1', conversation_id='c1', port=3000))
        body = spec.to_create_kwargs()['body']
        self.assertEqual(body['Image'], spec.image)
        self.assertIn('NODEBYTE_SANDBOX=1', body['Env'])

    def test_phone_spec_is_phone(self):
        spec = build_spec(LaunchRequest(owner_id='u1', conversation_id='c1', kind='phone'))
        self.assertIsInstance(spec, PhoneSpec)

    def test_labels_carry_ownership(self):
        spec = build_spec(LaunchRequest(owner_id='u1', conversation_id='c1'))
        self.assertTrue(any('owner' in key for key in spec.labels))
        self.assertTrue(any('conversation' in key for key in spec.labels))


class TestTunnel(unittest.TestCase):
    def test_route_ingress(self):
        route = Route('chat-a.example.com', 'http://nb-ws:3000')
        self.assertEqual(route.to_ingress()['hostname'], 'chat-a.example.com')

    def test_config_render(self):
        config = TunnelConfig(tunnel_id='tid')
        config.add(Route('chat-a.example.com', 'http://c:3000'))
        text = config.render()
        self.assertIn('tunnel: tid', text)
        self.assertIn('chat-a.example.com', text)
        self.assertIn('http_status:404', text)
        # 明确不启用 QUIC/UDP 路径
        self.assertIn('protocol: http2', text)

    def test_duplicate_hostname_rejected(self):
        config = TunnelConfig(tunnel_id='t')
        config.add(Route('a.example.com', 'http://x:1'))
        with self.assertRaises(TunnelError):
            config.add(Route('a.example.com', 'http://y:2'))

    def test_ingress_requires_route(self):
        with self.assertRaises(TunnelError):
            build_ingress([])

    def test_service_format(self):
        self.assertEqual(service_for_container('nb-ws', 3000), 'http://nb-ws:3000')

    def test_service_requires_port(self):
        with self.assertRaises(TunnelError):
            service_for_container('nb-ws', 0)


class FakeDocker:
    """记录调用顺序的假 Docker，用来断言编排顺序。"""

    def __init__(self) -> None:
        self.calls: list[str] = []

    async def ensure_network(self, name, internal=True):
        self.calls.append(f'network:{name}')
        return name

    async def create_volume(self, name, labels=None):
        self.calls.append(f'volume:{name}')
        return name

    async def create_container(self, name, body):
        self.calls.append(f'create:{name}')
        return 'cid-1'

    async def start_container(self, container_id):
        self.calls.append(f'start:{container_id}')

    async def stop_container(self, container_id, timeout=10):
        self.calls.append(f'stop:{container_id}')

    async def remove_container(self, container_id, force=True):
        self.calls.append(f'remove:{container_id}')

    async def remove_volume(self, name):
        self.calls.append(f'rmvol:{name}')


class TestOrchestrator(unittest.IsolatedAsyncioTestCase):
    async def test_launch_order(self):
        docker = FakeDocker()
        result = await Orchestrator(docker=docker).launch(
            LaunchRequest(owner_id='u1', conversation_id='c1')
        )
        self.assertEqual(result['state'], 'running')
        self.assertEqual(result['container_id'], 'cid-1')
        kinds = [call.split(':')[0] for call in docker.calls]
        self.assertEqual(kinds[:2], ['network', 'volume'])
        self.assertEqual(kinds[-2:], ['create', 'start'])

    async def test_phone_creates_two_volumes(self):
        docker = FakeDocker()
        await Orchestrator(docker=docker).launch(
            LaunchRequest(owner_id='u1', conversation_id='c1', kind='phone')
        )
        volumes = [call for call in docker.calls if call.startswith('volume:')]
        self.assertEqual(len(volumes), 2)
        self.assertTrue(any('binderfs' in item for item in volumes))

    async def test_stop_keeps_volume_by_default(self):
        docker = FakeDocker()
        result = await Orchestrator(docker=docker).stop('cid', 'vol', Policy())
        self.assertFalse(result['volume_removed'])
        self.assertFalse(any(call.startswith('rmvol') for call in docker.calls))

    async def test_stop_purge_removes_volume(self):
        docker = FakeDocker()
        policy = Policy(on_expire=Action.STOP_PURGE_VOLUME, keep_volume=False)
        result = await Orchestrator(docker=docker).stop('cid', 'vol', policy)
        self.assertTrue(result['volume_removed'])
        self.assertIn('rmvol:vol', docker.calls)

    async def test_purge_removes_container_then_volumes(self):
        docker = FakeDocker()
        result = await Orchestrator(docker=docker).purge('cid', ['v1', 'v2'])
        self.assertEqual(result['removed_volumes'], 2)
        self.assertEqual(docker.calls[0], 'remove:cid')


if __name__ == '__main__':
    unittest.main()
