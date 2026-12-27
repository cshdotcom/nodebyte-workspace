/**
 * 共视浏览器 API 客户端。
 *
 * 服务端把「AI 的动作」与「用户的动作」都收敛到同一个入口，所以这里也只有
 * 一套调用：`act()` 给 AI 用（后端按 actor 校验权限），`userInput()` 给前端
 * 的鼠标/键盘用。画面走 WebSocket，其余走 REST。
 */

const base = '/api/v1/browser';

export type BrowserTool = {
	name: string;
	description: string;
	input_action: boolean;
};

export type LeaseView = {
	holder: 'ai' | 'user' | null;
	since: number | null;
	idle_seconds: number | null;
	help: { pending: boolean; reason: string | null; requested_at: number | null };
	handback_note: string | null;
};

export type BrowserSession = {
	id: string;
	owner_id: string;
	conversation_id: string | null;
	url: string;
	created_at: number;
	closed: boolean;
	lease: LeaseView;
	audit: { at: number; actor: string; action: string; detail: string }[];
	driver?: string;
	media?: Record<string, { frames: number; bytes: number; subscribers: number; dropped: number }>;
};

async function call<T>(path: string, init?: RequestInit): Promise<T> {
	const res = await fetch(`${base}${path}`, {
		headers: { 'Content-Type': 'application/json' },
		credentials: 'same-origin',
		...init
	});
	if (!res.ok) {
		let detail = res.statusText;
		try {
			const body = await res.json();
			detail = body?.detail ?? detail;
		} catch {
			/* 非 JSON 错误体，保留状态文本 */
		}
		throw new Error(detail);
	}
	return (await res.json()) as T;
}

export const browserStatus = () =>
	call<{ enabled: boolean; tools: BrowserTool[]; sessions: BrowserSession[] }>('/status');

export const listBrowserSessions = () => call<BrowserSession[]>('/sessions');

export const createBrowserSession = (payload: {
	conversation_id?: string | null;
	url?: string;
	dpr?: number;
	allow_mic?: boolean;
	allow_camera?: boolean;
	allow_record?: boolean;
}) => call<BrowserSession>('/sessions', { method: 'POST', body: JSON.stringify(payload) });

export const getBrowserSession = (id: string) => call<BrowserSession>(`/sessions/${id}`);

export const closeBrowserSession = (id: string) =>
	call<{ ok: boolean }>(`/sessions/${id}`, { method: 'DELETE' });

export const takeControl = (id: string, actor: 'ai' | 'user', force = false) =>
	call<LeaseView>(`/sessions/${id}/control`, {
		method: 'POST',
		body: JSON.stringify({ actor, force })
	});

export const releaseControl = (id: string, actor: 'ai' | 'user') =>
	call<LeaseView>(`/sessions/${id}/release`, { method: 'POST', body: JSON.stringify({ actor }) });

export const requestHelp = (id: string, reason: string) =>
	call<{ help: LeaseView['help']; lease: LeaseView }>(`/sessions/${id}/help`, {
		method: 'POST',
		body: JSON.stringify({ reason })
	});

export const acceptHelp = (id: string) =>
	call<LeaseView>(`/sessions/${id}/help/accept`, { method: 'POST', body: '{}' });

export const declineHelp = (id: string) =>
	call<LeaseView>(`/sessions/${id}/help/decline`, { method: 'POST', body: '{}' });

export const handback = (id: string, note: string) =>
	call<LeaseView>(`/sessions/${id}/handback`, { method: 'POST', body: JSON.stringify({ note }) });

export const act = (id: string, tool: string, args: Record<string, unknown>, actor: 'ai' | 'user' = 'ai') =>
	call<Record<string, unknown>>(`/sessions/${id}/act`, {
		method: 'POST',
		body: JSON.stringify({ actor, tool, arguments: args })
	});

export const userInput = (id: string, kind: string, payload: Record<string, unknown>) =>
	call<Record<string, unknown>>(`/sessions/${id}/input`, {
		method: 'POST',
		body: JSON.stringify({ kind, payload })
	});

export const startRecord = (id: string) =>
	call<{ ffmpeg: boolean; files: string[] }>(`/sessions/${id}/record/start`, {
		method: 'POST',
		body: '{}'
	});

export const stopRecord = (id: string) =>
	call<{ files: string[]; bytes: number; webm: string | null }>(`/sessions/${id}/record/stop`, {
		method: 'POST',
		body: '{}'
	});

/** 画面流：服务端只推最新帧，所以这里不做队列，直接画。 */
export function openStream(id: string, onFrame: (blob: Blob) => void): WebSocket {
	const proto = location.protocol === 'https:' ? 'wss:' : 'ws:';
	const ws = new WebSocket(`${proto}//${location.host}${base}/sessions/${id}/stream`);
	ws.binaryType = 'blob';
	ws.onmessage = (ev) => {
		if (typeof ev.data === 'string') return; // keepalive / pong
		onFrame(ev.data as Blob);
	};
	return ws;
}

/** 音视频轨：listen 收（听网页声音），talk 发（麦克风/摄像头）。 */
export function openMedia(id: string, track: 'audio' | 'mic' | 'camera', role: 'listen' | 'talk') {
	const proto = location.protocol === 'https:' ? 'wss:' : 'ws:';
	return new WebSocket(`${proto}//${location.host}${base}/sessions/${id}/media/${track}?role=${role}`);
}
