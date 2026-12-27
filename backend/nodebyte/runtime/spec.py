"""沙箱容器规格：把"要一个什么样的沙箱"变成 Docker 的创建参数。

隔离要求都体现在这里，而不是散落在调用处：

* 不挂宿主 docker.sock（挂了等于把宿主交出去）；
* 工作目录用命名卷，不用 bind mount 宿主路径；
* ``no-new-privileges`` + 只读根文件系统（可写部分单独挂 tmpfs）；
* 网络默认进入项目内网，不出网由网络策略决定，而不是靠容器自觉。

写成纯函数是为了能直接断言"参数里到底有没有那几条安全设置"。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


class SpecError(ValueError):
    """规格不合法。"""


@dataclass(frozen=True)
class PortBinding:
    container_port: int
    host_port: Optional[int] = None  # None 表示由 Docker 随机分配

    def to_docker(self) -> tuple:
        return (self.container_port, self.host_port)


@dataclass(frozen=True)
class SandboxSpec:
    """一个沙箱容器的全部创建参数。"""

    name: str
    image: str
    cpu: float = 2.0
    mem_mb: int = 4096
    workspace_volume: str = ''
    env: dict[str, str] = field(default_factory=dict)
    labels: dict[str, str] = field(default_factory=dict)
    ports: tuple[PortBinding, ...] = ()
    network: str = ''
    command: tuple[str, ...] = ()
    read_only_root: bool = True
    tmpfs: dict[str, str] = field(default_factory=lambda: {'/tmp': 'size=512m', '/run': 'size=64m'})
    user: str = '1000:1000'
    shm_size: str = '256m'
    pids_limit: int = 4096
    privileged: bool = False

    def __post_init__(self) -> None:
        if not self.name or not self.image:
            raise SpecError('沙箱必须有名称与镜像')
        if self.cpu <= 0 or self.mem_mb < 128:
            raise SpecError('CPU/内存规格不合法')
        if not self.workspace_volume:
            raise SpecError('沙箱必须挂一个工作区卷（禁止用宿主路径）')
        if self.privileged:
            raise SpecError('普通沙箱不允许 privileged，云手机走单独规格')

    # -- 输出 ---------------------------------------------------------

    def to_create_kwargs(self) -> dict:
        """转成 ``POST /containers/create`` 的请求体。"""

        nano_cpus = int(self.cpu * 1_000_000_000)
        mem_bytes = self.mem_mb * 1024 * 1024

        host_config: dict = {
            'NanoCpus': nano_cpus,
            'Memory': mem_bytes,
            'MemorySwap': mem_bytes,  # 关闭 swap，避免用 swap 绕过内存上限
            'Binds': [f'{self.workspace_volume}:/workspace'],
            'Tmpfs': dict(self.tmpfs),
            'SecurityOpt': ['no-new-privileges:true'],
            'PidsLimit': self.pids_limit,
            'ShmSize': self._parse_size(self.shm_size),
            'AutoRemove': False,  # 交给编排层显式删除，便于保留现场排查
        }
        if self.ports:
            host_config['PortBindings'] = {
                f'{binding.container_port}/tcp': [
                    {'HostPort': str(binding.host_port or '')}
                ]
                for binding in self.ports
            }
        if self.network:
            host_config['NetworkMode'] = self.network

        return {
            'name': self.name,
            'body': {
                'Image': self.image,
                'Env': [f'{key}={value}' for key, value in sorted(self.env.items())],
                'Labels': dict(self.labels),
                'Cmd': list(self.command),
                'WorkingDir': '/workspace',
                'User': self.user,
                'HostConfig': host_config,
                'ExposedPorts': {
                    f'{binding.container_port}/tcp': {} for binding in self.ports
                },
                'AttachStdin': False,
                'AttachStdout': False,
                'AttachStderr': False,
                'Tty': False,
                # 只读根：工作区与 tmpfs 之外不可写，降低被写坏镜像的风险
                'ReadonlyRootfs': self.read_only_root,
            },
        }

    @staticmethod
    def _parse_size(value: str) -> int:
        text = (value or '').strip().lower()
        units = {'k': 1024, 'm': 1024**2, 'g': 1024**3}
        if text and text[-1] in units:
            return int(float(text[:-1]) * units[text[-1]])
        return int(text or 0)


@dataclass(frozen=True)
class PhoneSpec(SandboxSpec):
    """云手机规格：需要 privileged 与 binder，单独成类，避免污染普通沙箱。"""

    privileged: bool = True
    read_only_root: bool = False
    user: str = '0:0'
    android_id: str = ''

    def __post_init__(self) -> None:
        # 跳过父类对 privileged 的禁止，其余校验继续
        if not self.name or not self.image:
            raise SpecError('云手机必须有名称与镜像')
        if not self.workspace_volume:
            raise SpecError('云手机必须挂数据卷')
        if self.mem_mb < 512:
            raise SpecError('云手机内存过低')

    def to_create_kwargs(self) -> dict:
        payload = super().to_create_kwargs()
        host_config = payload['body']['HostConfig']
        host_config['Privileged'] = True
        host_config['SecurityOpt'] = []  # binder 与 no-new-privileges 不兼容
        # 云手机的数据与 binderfs 分成两个卷：binderfs 必须独立，否则重启会报设备忙
        host_config['Binds'] = [
            f'{self.workspace_volume}:/data',
            f'{self.workspace_volume}-binderfs:/dev/binderfs',
        ]
        if self.android_id:
            payload['body']['Env'].append(f'androidboot.redroid_android_id={self.android_id}')
        return payload


def sandbox_network(project: str = 'nodebyte', isolated: bool = True) -> str:
    """沙箱网络名。

    隔离网络下容器之间互通、但不接宿主默认 bridge；需要出网时由 tunnel 侧
    单独加一条规则，而不是把沙箱直接放到公网网桥上。
    """

    suffix = 'isolated' if isolated else 'shared'
    return f'{project}-{suffix}'
