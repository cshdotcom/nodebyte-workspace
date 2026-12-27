"""应用内 OTA：版本检查与升级指令。

版本源固定为本项目自己的仓库 Releases，不查询任何上游。
容器部署的升级动作交给 `docker compose pull && up -d`；
非容器部署返回源码重建指引。
"""

import os
import time

import aiohttp
from fastapi import APIRouter, Depends

from nodebyte.env import VERSION
from nodebyte.utils.auth import get_admin_user

router = APIRouter()

OTA_REPO = os.getenv('OTA_REPO', 'cshdotcom/nodebyte-workspace')
OTA_API = f'https://api.github.com/repos/{OTA_REPO}/releases/latest'
CACHE_TTL = 300
_cache: dict = {'at': 0.0, 'payload': None}


def _normalize(tag: str) -> tuple:
    """把 v0.14.3-nodebyte.1 转成可比较的键：((0,14,3), 'nodebyte.1')。"""
    raw = (tag or '').strip().lstrip('vV')
    core, _, suffix = raw.partition('-')
    nums = []
    for part in core.split('.'):
        try:
            nums.append(int(part))
        except ValueError:
            nums.append(0)
    while len(nums) < 3:
        nums.append(0)
    return (tuple(nums[:3]), suffix)


def _is_newer(latest: str, current: str) -> bool:
    return _normalize(latest) > _normalize(current)


async def _fetch_latest() -> dict | None:
    now = time.time()
    if _cache['payload'] and now - _cache['at'] < CACHE_TTL:
        return _cache['payload']

    headers = {
        'Accept': 'application/vnd.github+json',
        'User-Agent': 'nodebyte-workspace',
    }
    token = os.getenv('OTA_TOKEN')
    if token:
        headers['Authorization'] = f'Bearer {token}'

    try:
        timeout = aiohttp.ClientTimeout(total=8)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(OTA_API, headers=headers) as resp:
                if resp.status != 200:
                    return None
                data = await resp.json()
    except Exception:
        return None

    payload = {
        'tag': data.get('tag_name'),
        'name': data.get('name'),
        'url': data.get('html_url'),
        'published_at': data.get('published_at'),
        'assets': [
            {'name': asset.get('name'), 'url': asset.get('browser_download_url')}
            for asset in data.get('assets', [])
        ],
    }
    _cache.update(at=now, payload=payload)
    return payload


@router.get('/check')
async def ota_check():
    """返回当前版本与最新可用版本，无需登录。"""
    latest = await _fetch_latest()
    if not latest:
        return {
            'current': VERSION,
            'latest': None,
            'update_available': False,
            'source': OTA_REPO,
            'error': 'upstream_unreachable',
        }
    return {
        'current': VERSION,
        'latest': latest.get('tag'),
        'update_available': _is_newer(latest.get('tag') or '', VERSION),
        'published_at': latest.get('published_at'),
        'release_url': latest.get('url'),
        'assets': latest.get('assets', []),
        'source': OTA_REPO,
    }


@router.post('/apply')
async def ota_apply(user=Depends(get_admin_user)):
    """管理员触发：确认有新版后返回升级指令，不直接替换运行中的进程。"""
    latest = await _fetch_latest()
    if not latest:
        return {'ok': False, 'reason': 'upstream_unreachable', 'source': OTA_REPO}

    target = latest.get('tag') or ''
    if not _is_newer(target, VERSION):
        return {'ok': False, 'reason': 'already_latest', 'current': VERSION}

    return {
        'ok': True,
        'current': VERSION,
        'target': target,
        'release_url': latest.get('url'),
        'commands': ['docker compose pull', 'docker compose up -d'],
        'note': '容器部署走镜像升级；非容器部署请拉取对应 tag 源码后重建前端。',
    }
