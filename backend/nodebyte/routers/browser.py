"""共视浏览器：HTTP 与 WebSocket 入口。

分工
----
- REST：开会话、拿控制权、执行动作、用户接管、交回、开关录制；
- WebSocket：画面（`/stream`）与音视频轨（`/media/{track}`），这两类都是「一直流」
  的东西，走请求-响应只会更别扭。

鉴权
----
HTTP 走标准 `get_verified_user`；WebSocket 在握手阶段用同一个 token 解析
（cookie 或 `?token=`），因为 WS 跑不在依赖链里。会话归属校验统一在 `_owned`。
"""

from __future__ import annotations

import asyncio
import logging
import time
from queue import Empty
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import Response
from pydantic import BaseModel, Field

from nodebyte.browser.frames import FrameHub
from nodebyte.browser.lease import AI, USER, LeaseError
from nodebyte.browser.media import Consent, MediaError, MediaHub, Recorder, recording_dir
from nodebyte.browser.session import Registry, SessionError
from nodebyte.browser.tools import BrowserTools, ToolDenied, tool_catalog
from nodebyte.utils.auth import get_admin_user, get_verified_user, get_verified_user_by_token

log = logging.getLogger(__name__)

router = APIRouter()

registry = Registry()
_tools: dict[str, BrowserTools] = {}
_media: dict[str, MediaHub] = {}
_recorders: dict[str, Recorder] = {}
_recorder_tasks: dict[str, asyncio.Task] = {}


def _session(session_id: str, user):
    try:
        session = registry.get(session_id)
    except SessionError as exc:
        raise HTTPException(404, str(exc)) from exc
    if session.owner_id != user.id:
        raise HTTPException(403, '这不是你的浏览器会话')
    return session


def _toolbox(session_id: str) -> BrowserTools:
    box = _tools.get(session_id)
    if box is None:
        raise HTTPException(404, '会话不存在或已关闭')
    return box


# --------------------------------------------------------------------------
# 表单
# --------------------------------------------------------------------------
class CreateForm(BaseModel):
    conversation_id: str | None = None
    url: str = 'about:blank'
    dpr: float = 1.0
    allow_mic: bool = False
    allow_camera: bool = False
    allow_record: bool = False


class ActorForm(BaseModel):
    actor: str = USER


class ControlForm(BaseModel):
    actor: str
    force: bool = False


class ActForm(BaseModel):
    actor: str = AI
    tool: str
    arguments: dict[str, Any] = Field(default_factory=dict)


class InputForm(BaseModel):
    kind: str
    payload: dict[str, Any] = Field(default_factory=dict)


class HelpForm(BaseModel):
    reason: str


class HandbackForm(BaseModel):
    note: str = ''


class RecordForm(BaseModel):
    directory: str | None = None


# --------------------------------------------------------------------------
# 状态
# --------------------------------------------------------------------------
@router.get('/status')
async def status(user=Depends(get_verified_user)):
    sessions = registry.list_for(user.id)
    return {
        'enabled': True,
        'tools': tool_catalog(),
        'sessions': [s.view() for s in sessions],
        'media': {sid: hub.stats() for sid, hub in _media.items() if sid in {s.id for s in sessions}},
        'recorders': {sid: {'active': not rec.stopped, 'ffmpeg': rec.using_ffmpeg} for sid, rec in _recorders.items()},
    }


# --------------------------------------------------------------------------
# 会话
# --------------------------------------------------------------------------
@router.post('/sessions')
async def create_session(form: CreateForm, user=Depends(get_verified_user)):
    session = registry.create(
        owner_id=user.id,
        conversation_id=form.conversation_id,
        url=form.url,
        dpr=form.dpr or 1.0,
    )
    _tools[session.id] = BrowserTools(session.id, session.driver, registry.hub, session.lease, session.audit, dpr=session.dpr)
    _media[session.id] = MediaHub(
        consent=Consent(
            allow_mic=form.allow_mic,
            allow_camera=form.allow_camera,
            allow_record=form.allow_record,
        )
    )
    # 会话一建立，AI 先拿到控制权：用户点「看 AI 操作」的预期就是它在动
    session.lease.acquire(AI, time.time())
    data = session.view()
    data['driver'] = getattr(session.driver, 'kind', 'cdp')
    return data


@router.get('/sessions')
async def list_sessions(user=Depends(get_verified_user), admin=Depends(get_admin_user)):
    """管理员能看全部（排查「谁的浏览器把机器跑满了」），普通用户只看自己。"""
    return [s.view() for s in registry.list_for(None)]


@router.get('/sessions/{session_id}')
async def get_session(session_id: str, user=Depends(get_verified_user)):
    session = _session(session_id, user)
    data = session.view()
    data['media'] = _media[session_id].stats() if session_id in _media else {}
    return data


@router.delete('/sessions/{session_id}')
async def close_session(session_id: str, user=Depends(get_verified_user)):
    _session(session_id, user)
    rec = _recorders.pop(session_id, None)
    if rec and not rec.stopped:
        rec.stop('session_closed')
    task = _recorder_tasks.pop(session_id, None)
    if task:
        task.cancel()
    _tools.pop(session_id, None)
    _media.pop(session_id, None)
    registry.close(session_id)
    return {'ok': True}


# --------------------------------------------------------------------------
# 控制权
# --------------------------------------------------------------------------
@router.post('/sessions/{session_id}/control')
async def take_control(session_id: str, form: ControlForm, user=Depends(get_verified_user)):
    session = _session(session_id, user)
    now = time.time()
    try:
        session.lease.acquire(form.actor, now, force=form.force)
    except LeaseError as exc:
        raise HTTPException(409, str(exc)) from exc
    session.audit.add(now, form.actor, 'control', 'force' if form.force else '')
    return session.lease.describe(now)


@router.post('/sessions/{session_id}/release')
async def release_control(session_id: str, form: ActorForm, user=Depends(get_verified_user)):
    session = _session(session_id, user)
    now = time.time()
    session.lease.release(form.actor, now)
    session.audit.add(now, form.actor, 'release', '')
    return session.lease.describe(now)


@router.post('/sessions/{session_id}/help')
async def request_help(session_id: str, form: HelpForm, user=Depends(get_verified_user)):
    """AI 卡住时请求用户接手；等价于 `act` 调用 `request_help`，留个直白入口。"""
    session = _session(session_id, user)
    box = _toolbox(session_id)
    try:
        return box.call(AI, 'request_help', {'reason': form.reason}, time.time())
    except ToolDenied as exc:
        raise HTTPException(409, str(exc)) from exc


@router.post('/sessions/{session_id}/help/accept')
async def accept_help(session_id: str, user=Depends(get_verified_user)):
    session = _session(session_id, user)
    try:
        session.lease.accept_help(time.time())
    except LeaseError as exc:
        raise HTTPException(409, str(exc)) from exc
    return session.lease.describe(time.time())


@router.post('/sessions/{session_id}/help/decline')
async def decline_help(session_id: str, user=Depends(get_verified_user)):
    session = _session(session_id, user)
    try:
        session.lease.decline_help(time.time())
    except LeaseError as exc:
        raise HTTPException(409, str(exc)) from exc
    return session.lease.describe(time.time())


@router.post('/sessions/{session_id}/handback')
async def handback(session_id: str, form: HandbackForm, user=Depends(get_verified_user)):
    session = _session(session_id, user)
    try:
        session.lease.handback(form.note, time.time())
    except LeaseError as exc:
        raise HTTPException(409, str(exc)) from exc
    return session.lease.describe(time.time())


# --------------------------------------------------------------------------
# 动作
# --------------------------------------------------------------------------
@router.post('/sessions/{session_id}/act')
async def act(session_id: str, form: ActForm, user=Depends(get_verified_user)):
    session = _session(session_id, user)
    box = _toolbox(session_id)
    try:
        result = box.call(form.actor, form.tool, form.arguments, time.time())
    except ToolDenied as exc:
        raise HTTPException(409, str(exc)) from exc
    except Exception as exc:  # 驱动层异常不吞，带类型回给前端好排查
        log.warning('browser act failed: %s: %s', type(exc).__name__, exc)
        raise HTTPException(502, f'{type(exc).__name__}: {exc}') from exc
    if session.lease.holder == USER:
        session.audit.add(time.time(), USER, 'act', form.tool)
    return result


@router.post('/sessions/{session_id}/input')
async def input_action(session_id: str, form: InputForm, user=Depends(get_verified_user)):
    """用户在自己屏幕上点/敲，坐标是画面坐标，服务端换算成页面坐标。"""
    _session(session_id, user)
    box = _toolbox(session_id)
    try:
        return box.user_input(form.kind, form.payload, time.time())
    except ToolDenied as exc:
        raise HTTPException(409, str(exc)) from exc


@router.get('/sessions/{session_id}/frame')
async def frame(session_id: str, user=Depends(get_verified_user)):
    _session(session_id, user)
    latest = registry.hub.latest(session_id)
    if latest is None:
        raise HTTPException(404, '还没有画面')
    return Response(content=latest.data, media_type=latest.mime)


# --------------------------------------------------------------------------
# 画面流
# --------------------------------------------------------------------------
@router.websocket('/sessions/{session_id}/stream')
async def stream(ws: WebSocket, session_id: str):
    token = ws.cookies.get('token') or ws.query_params.get('token') or ''
    user = await get_verified_user_by_token(token, via_cookie=bool(ws.cookies.get('token')))
    if user is None:
        await ws.close(code=4001)
        return
    try:
        session = registry.get(session_id)
    except SessionError:
        await ws.close(code=4004)
        return
    if session.owner_id != user.id:
        await ws.close(code=4003)
        return

    await ws.accept()
    q = registry.hub.subscribe(session_id)
    stop = asyncio.Event()

    async def reader():
        try:
            while True:
                msg = await ws.receive_text()
                if msg == 'ping':
                    await ws.send_text('pong')
        except Exception:
            stop.set()

    read_task = asyncio.create_task(reader())
    last_sent = -1
    idle_since = time.time()
    try:
        while not stop.is_set():
            sent = False
            while True:
                try:
                    fr = q.queue.get_nowait()
                except Empty:
                    break
                if fr.seq == last_sent:
                    continue
                last_sent = fr.seq
                await ws.send_bytes(fr.data)
                sent = True
            if sent:
                idle_since = time.time()
            elif time.time() - idle_since > 15:
                # 长时间无新帧也要发心跳，否则中间代理会掐连接
                await ws.send_text('keepalive')
                idle_since = time.time()
            await asyncio.sleep(0.05)
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        read_task.cancel()
        registry.hub.unsubscribe(session_id, q)
        try:
            await ws.close()
        except Exception:
            pass


# --------------------------------------------------------------------------
# 音视频
# --------------------------------------------------------------------------
@router.websocket('/sessions/{session_id}/media/{track}')
async def media(ws: WebSocket, session_id: str, track: str):
    """`role=listen` 收，`role=talk` 发。

    麦克风/摄像头属于「上行」，必须用户本人持有控制权才允许，且会话要开对应授权，
    否则任何人拿到链接就能偷听偷拍。
    """
    token = ws.cookies.get('token') or ws.query_params.get('token') or ''
    user = await get_verified_user_by_token(token, via_cookie=bool(ws.cookies.get('token')))
    if user is None:
        await ws.close(code=4001)
        return
    try:
        session = registry.get(session_id)
    except SessionError:
        await ws.close(code=4004)
        return
    if session.owner_id != user.id:
        await ws.close(code=4003)
        return
    hub = _media.get(session_id)
    if hub is None:
        await ws.close(code=4004)
        return

    role = ws.query_params.get('role', 'listen')
    if role == 'talk' and track in ('mic', 'camera'):
        if track == 'mic' and not hub.consent.allow_mic:
            await ws.close(code=4003)
            return
        if track == 'camera' and not hub.consent.allow_camera:
            await ws.close(code=4003)
            return
        if session.lease.current(time.time()) != USER:
            await ws.close(code=4003)
            return

    await ws.accept()
    if role == 'talk':
        try:
            while True:
                payload = await ws.receive_bytes()
                hub.publish(track, payload)
                rec = _recorders.get(session_id)
                if rec and not rec.stopped:
                    try:
                        rec.write(track, payload)
                    except MediaError:
                        pass
        except (WebSocketDisconnect, RuntimeError):
            pass
        finally:
            try:
                await ws.close()
            except Exception:
                pass
        return

    sub = hub.subscribe(track)
    try:
        while True:
            batch = sub.pop_all()
            for payload in batch:
                await ws.send_bytes(payload)
            if not batch:
                await asyncio.sleep(0.02)
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        hub.unsubscribe(track, sub)
        try:
            await ws.close()
        except Exception:
            pass


# --------------------------------------------------------------------------
# 录制
# --------------------------------------------------------------------------
async def _record_frames(session_id: str, rec: Recorder, hub: FrameHub, stop: asyncio.Event) -> None:
    """把画面按固定节奏写进录制文件；浏览器侧不参与，避免前端掉帧就丢录像。"""
    last = -1
    while not stop.is_set():
        latest = hub.latest(session_id)
        if latest is not None and latest.seq != last:
            last = latest.seq
            try:
                rec.write('video', latest.data)
            except MediaError:
                return
        await asyncio.sleep(0.2)


@router.post('/sessions/{session_id}/record/start')
async def start_record(session_id: str, form: RecordForm, request: Request, user=Depends(get_verified_user)):
    session = _session(session_id, user)
    hub = _media.get(session_id)
    if hub is None or not hub.consent.allow_record:
        raise HTTPException(403, '该会话未开启录制授权')
    if session_id in _recorders and not _recorders[session_id].stopped:
        raise HTTPException(409, '已经在录制了')
    base = form.directory or None
    if base and not base.startswith('/'):
        raise HTTPException(400, '录制目录必须是绝对路径')
    rec = Recorder(directory=recording_dir(base), session_id=session_id)
    info = rec.start()
    _recorders[session_id] = rec
    session.audit.add(time.time(), USER, 'record_start', str(info.get('files')))
    stop = asyncio.Event()
    _recorder_tasks[session_id] = asyncio.create_task(_record_frames(session_id, rec, registry.hub, stop))
    info['session'] = session_id
    info['visible_to_participants'] = True
    return info


@router.post('/sessions/{session_id}/record/stop')
async def stop_record(session_id: str, user=Depends(get_verified_user)):
    session = _session(session_id, user)
    rec = _recorders.get(session_id)
    if rec is None:
        raise HTTPException(404, '没有进行中的录制')
    info = rec.stop('manual')
    task = _recorder_tasks.pop(session_id, None)
    if task:
        task.cancel()
    session.audit.add(time.time(), USER, 'record_stop', str(info.get('files')))
    return info
