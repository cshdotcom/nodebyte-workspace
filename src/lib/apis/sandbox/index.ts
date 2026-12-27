/**
 * 沙箱 / 云手机接口封装。
 *
 * 后端：backend/nodebyte/routers/sandbox.py（前缀 /api/v1/sandbox）
 * 认证：与其它 apis 模块共用 cookie 会话，无需在这里处理令牌。
 */

type Json = Record<string, any>;

const base = '/api/v1/sandbox';

async function request(path: string, options: RequestInit = {}): Promise<any> {
	let res: Response;
	try {
		res = await fetch(`${base}${path}`, {
			credentials: 'include',
			headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
			...options
		});
	} catch (err) {
		throw new Error('网络异常，无法连接服务端');
	}

	if (!res.ok) {
		const text = await res.text().catch(() => '');
		let detail = text || res.statusText;
		try {
			const parsed = JSON.parse(text);
			if (typeof parsed?.detail === 'string') detail = parsed.detail;
		} catch {
			/* 非 JSON 错误体，沿用原文 */
		}
		throw new Error(detail);
	}
	if (res.status === 204) return null;
	return await res.json();
}

export type Sandbox = {
	id: string;
	owner_id: string;
	conversation_id: string | null;
	kind: 'workspace' | 'phone';
	image: string;
	container_id: string | null;
	container_name: string;
	volume_name: string;
	hostname: string | null;
	state: 'creating' | 'running' | 'idle' | 'stopped' | 'deleted';
	created_at: number;
	last_active_at: number;
	meta?: Json | null;
};

export const getSandboxStatus = () => request('/status');

export const listSandboxes = (kind?: string) =>
	request(kind ? `/?kind=${encodeURIComponent(kind)}` : '/');

export const launchSandbox = (payload: {
	kind: 'workspace' | 'phone';
	conversation_id?: string | null;
	slug?: string;
	new?: boolean;
	cpu?: number;
	mem_mb?: number;
	port?: number;
}) => request('/', { method: 'POST', body: JSON.stringify(payload) });

export const touchSandbox = (id: string) => request(`/${id}/touch`, { method: 'POST' });

export const stopSandbox = (id: string) => request(`/${id}/stop`, { method: 'POST' });

export const deleteSandbox = (id: string) => request(`/${id}`, { method: 'DELETE' });

export const listSandboxAddresses = (id: string) => request(`/${id}/addresses`);

/** 实时画面地址：Selkies 走 WebSocket 单端口，https 页面即可直连。 */
export const liveUrl = (sandbox: Sandbox): string | null =>
	sandbox.hostname ? `https://${sandbox.hostname}` : null;
