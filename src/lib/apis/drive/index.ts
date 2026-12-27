import { WEBUI_API_BASE_URL } from '$lib/constants';

// 云盘接口封装。约定与其它 apis 一致：失败返回 null 并把 detail 抛给上层。
const request = async (token: string, path: string, init: RequestInit = {}) => {
	let error = null;

	const res = await fetch(`${WEBUI_API_BASE_URL}/drive${path}`, {
		...init,
		headers: {
			Accept: 'application/json',
			...(init.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
			...(token && { authorization: `Bearer ${token}` }),
			...(init.headers || {})
		}
	})
		.then(async (res) => {
			if (!res.ok) throw await res.json();
			return res.json();
		})
		.catch((err) => {
			error = err?.detail ?? err?.message ?? '请求失败';
			return null;
		});

	if (error) throw new Error(typeof error === 'string' ? error : JSON.stringify(error));
	return res;
};

export const getDriveStats = async (token: string) => request(token, '/stats');

export const listDrive = async (
	token: string,
	params: {
		parent_id?: string | null;
		q?: string;
		kind?: string;
		sort?: string;
		offset?: number;
		limit?: number;
	} = {}
) => {
	const search = new URLSearchParams();
	if (params.parent_id) search.set('parent_id', params.parent_id);
	if (params.q) search.set('q', params.q);
	if (params.kind) search.set('kind', params.kind);
	if (params.sort) search.set('sort', params.sort);
	search.set('offset', String(params.offset ?? 0));
	search.set('limit', String(params.limit ?? 100));
	return request(token, `/?${search.toString()}`);
};

export const searchDrive = async (token: string, q: string, sort = 'updated') =>
	request(token, `/search?q=${encodeURIComponent(q)}&sort=${sort}`);

export const createDriveFolder = async (token: string, name: string, parent_id?: string | null) =>
	request(token, '/folders', {
		method: 'POST',
		body: JSON.stringify({ name, parent_id: parent_id ?? null })
	});

export const uploadDriveFile = async (
	token: string,
	file: File,
	parent_id?: string | null
) => {
	const form = new FormData();
	form.append('file', file);
	// parent_id 是 query 参数，不是表单字段
	const suffix = parent_id ? `?parent_id=${encodeURIComponent(parent_id)}` : '';
	return request(token, `/files${suffix}`, { method: 'POST', body: form });
};

export const renameDriveNode = async (
	token: string,
	id: string,
	payload: { name?: string; parent_id?: string | null }
) => request(token, `/nodes/${id}`, { method: 'PATCH', body: JSON.stringify(payload) });

export const trashDriveNode = async (token: string, id: string) =>
	request(token, `/nodes/${id}`, { method: 'DELETE' });

export const restoreDriveNode = async (token: string, id: string) =>
	request(token, `/nodes/${id}/restore`, { method: 'POST' });

export const listTrash = async (token: string) => request(token, '/trash');

export const shareDriveNode = async (
	token: string,
	id: string,
	principal_id: string,
	permission: 'read' | 'write' | 'manage' = 'read'
) =>
	request(token, `/nodes/${id}/shares`, {
		method: 'POST',
		body: JSON.stringify({ principal_type: 'user', principal_id, permission })
	});

export const listSharedWithMe = async (token: string) => request(token, '/shared');

export const downloadDriveUrl = (id: string) => `${WEBUI_API_BASE_URL}/drive/nodes/${id}/download`;
