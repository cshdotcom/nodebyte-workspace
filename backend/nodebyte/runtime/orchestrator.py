"""多镜像编排：把"用户的一句话"翻译成"该起哪个容器"。

编排层只做决策与调用顺序，不含业务细节：

    ensure()  → 判断复用还是新建（多实例策略）
    start()   → 建卷 → 建容器 → 启动 → 记录 → 生成域名
    stop()    → 停容器，按策略决定卷去留
    purge()   → 删容器 + 删卷 + 记录置为 deleted

所有对外调用都可以注入 ``DockerClient``，测试里用假实现断言顺序。
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Optional

from nodebyte.env import (
    BASE_DOMAIN,
    SANDBOX_BLOCKED_SLUGS,
    SANDBOX_CPU,
    SANDBOX_IMAGE,
    SANDBOX_LABEL_PREFIX,
    SANDBOX_MEM_MB,
    SANDBOX_PHONE_IMAGE,
)
from nodebyte.runtime.docker import DockerClient, DockerError
from nodebyte.runtime.spec import PhoneSpec, PortBinding, SandboxSpec, sandbox_network
from nodebyte.sandbox.lifecycle import Policy, plan_cleanup
from nodebyte.sandbox.naming import DomainError, build_hostname, preview_slug


class OrchestrationError(RuntimeError):
    """编排失败（镜像不存在、容器起不来等）。"""


@dataclass(frozen=True)
class LaunchRequest:
    """一次开箱请求。"""

    owner_id: str
    conversation_id: Optional[str] = None
    kind: str = 'workspace'  # workspace | phone
    slug: str = ''
    cpu: float = 0.0
    mem_mb: int = 0
    env: Optional[dict[str, str]] = None
    port: int = 3000


def container_name(owner_id: str, conversation_id: Optional[str], kind: str) -> str:
    """容器名带 owner 与对话片段，便于 ``docker ps`` 一眼看出归属。"""

    owner = (owner_id or 'anon').replace('-', '')[:8]
    conv = (conversation_id or 'shared').replace('-', '')[:8]
    return f'nb-{kind}-{owner}-{conv}'


def volume_name(owner_id: str, conversation_id: Optional[str], kind: str) -> str:
    owner = (owner_id or 'anon').replace('-', '')[:8]
    conv = (conversation_id or 'shared').replace('-', '')[:8]
    return f'nb-{kind}-{owner}-{conv}-vol'


def build_spec(request: LaunchRequest, project: str = 'nodebyte') -> SandboxSpec:
    """按类型产出容器规格。工作区与云手机走不同类，安全参数不会互相污染。"""

    name = container_name(request.owner_id, request.conversation_id, request.kind)
    volume = volume_name(request.owner_id, request.conversation_id, request.kind)
    labels = {
        f'{SANDBOX_LABEL_PREFIX}.owner': request.owner_id,
        f'{SANDBOX_LABEL_PREFIX}.kind': request.kind,
        f'{SANDBOX_LABEL_PREFIX}.conversation': request.conversation_id or 'shared',
    }
    env = dict(request.env or {})

    if request.kind == 'phone':
        env.setdefault('androidboot.redroid_width', '720')
        env.setdefault('androidboot.redroid_height', '1280')
        return PhoneSpec(
            name=name,
            image=SANDBOX_PHONE_IMAGE,
            cpu=request.cpu or 2.0,
            mem_mb=request.mem_mb or 3072,
            workspace_volume=volume,
            env=env,
            labels=labels,
            ports=(PortBinding(5555, None),),
            network=sandbox_network(project),
            android_id=f'nodebyte-{request.conversation_id or request.owner_id}'[:32],
        )

    env.setdefault('NODEBYTE_SANDBOX', '1')
    env.setdefault('NODEBYTE_OWNER', request.owner_id)
    return SandboxSpec(
        name=name,
        image=SANDBOX_IMAGE,
        cpu=request.cpu or SANDBOX_CPU,
        mem_mb=request.mem_mb or SANDBOX_MEM_MB,
        workspace_volume=volume,
        env=env,
        labels=labels,
        ports=(PortBinding(request.port, None),),
        network=sandbox_network(project),
    )


def hostname_for(request: LaunchRequest) -> Optional[str]:
    """生成 ``chat-<slug>.<base>``；没配基础域名就不给域名，只用容器网络访问。"""

    if not BASE_DOMAIN:
        return None
    slug = request.slug or preview_slug(request.conversation_id or request.owner_id)
    blocked = [item for item in (SANDBOX_BLOCKED_SLUGS or '').split(',') if item.strip()]
    try:
        return build_hostname(slug, BASE_DOMAIN, blocked=blocked).fqdn
    except DomainError as exc:
        raise OrchestrationError(str(exc)) from exc


class Orchestrator:
    """把 Docker 调用按正确顺序串起来。"""

    def __init__(self, docker: Optional[DockerClient] = None, project: str = 'nodebyte') -> None:
        self.docker = docker or DockerClient()
        self.project = project

    async def launch(self, request: LaunchRequest) -> dict:
        """建卷 → 建容器 → 启动。返回足以写库与回显的信息。"""

        spec = build_spec(request, self.project)
        hostname = hostname_for(request)
        network = sandbox_network(self.project)
        labels = dict(spec.labels)

        try:
            await self.docker.ensure_network(network, internal=True)
            await self.docker.create_volume(spec.workspace_volume, labels)
            if isinstance(spec, PhoneSpec):
                await self.docker.create_volume(f'{spec.workspace_volume}-binderfs', labels)

            payload = spec.to_create_kwargs()
            container_id = await self.docker.create_container(spec.name, payload['body'])
            await self.docker.start_container(container_id)
        except DockerError as exc:
            raise OrchestrationError(str(exc)) from exc

        return {
            'container_id': container_id,
            'container_name': spec.name,
            'volume_name': spec.workspace_volume,
            'hostname': hostname,
            'kind': request.kind,
            'image': spec.image,
            'state': 'running',
            'created_at': int(time.time()),
            'last_active_at': int(time.time()),
            'meta': {
                'cpu': spec.cpu,
                'mem_mb': spec.mem_mb,
                'network': network,
                'port': request.port,
            },
        }

    async def stop(self, container_id: str, volume: str, policy: Policy) -> dict:
        """停容器，并按策略决定是否删卷。

        卷名必须由调用方显式传入：编排层不猜卷名，
        避免"按策略删卷"变成"删掉不知道哪个卷"。
        """

        plan = plan_cleanup(policy)
        try:
            await self.docker.stop_container(container_id)
            if plan.remove_volume and volume:
                await self.docker.remove_volume(volume)
        except DockerError as exc:
            raise OrchestrationError(str(exc)) from exc

        return {
            'state': 'stopped',
            'stopped_at': int(time.time()),
            'action': plan.action.value,
            'volume_removed': plan.remove_volume,
        }

    async def purge(self, container_id: str, volumes: list[str]) -> dict:
        """彻底清理：先删容器，再删卷，最后删网络（网络是共享的，不删）。"""

        removed_volumes = 0
        try:
            await self.docker.remove_container(container_id, force=True)
            for volume in volumes:
                if volume:
                    await self.docker.remove_volume(volume)
                    removed_volumes += 1
        except DockerError as exc:
            raise OrchestrationError(str(exc)) from exc

        return {'state': 'deleted', 'removed_volumes': removed_volumes}


