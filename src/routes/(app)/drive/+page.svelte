<!--
  云盘页面：目录浏览、搜索、排序、上传、新建文件夹、分享、回收站。
  走原生接口 /api/v1/drive，不依赖任何新组件，保持与其他页面一致的样式变量。
-->
<script lang="ts">
	import { onMount } from 'svelte';
	import { toast } from 'svelte-sonner';
	import {
		createDriveFolder,
		getDriveStats,
		listDrive,
		renameDriveNode,
		restoreDriveNode,
		shareDriveNode,
		trashDriveNode,
		uploadDriveFile,
		downloadDriveUrl
	} from '$lib/apis/drive';

	let token = '';
	let loading = false;
	let errorMessage = '';

	let items: any[] = [];
	let stats: any = null;
	let parentId: string | null = null;
	let trail: { id: string | null; name: string }[] = [{ id: null, name: '我的云盘' }];

	let query = '';
	let sort = 'name';
	let newFolderName = '';
	let shareTargetId = '';
	let shareUserId = '';
	let uploading = false;

	const humanSize = (bytes: number) => {
		if (!bytes) return '0 B';
		const units = ['B', 'KB', 'MB', 'GB', 'TB'];
		let value = bytes;
		let index = 0;
		while (value >= 1024 && index < units.length - 1) {
			value /= 1024;
			index += 1;
		}
		return `${value.toFixed(index === 0 ? 0 : 1)} ${units[index]}`;
	};

	const humanTime = (seconds: number) => {
		if (!seconds) return '';
		const date = new Date(seconds * 1000);
		return `${date.getMonth() + 1}-${date.getDate()} ${String(date.getHours()).padStart(2, '0')}:${String(
			date.getMinutes()
		).padStart(2, '0')}`;
	};

	const load = async () => {
		if (!token) return;
		loading = true;
		errorMessage = '';
		try {
			const data = await listDrive(token, {
				parent_id: parentId,
				q: query || undefined,
				sort
			});
			items = (data?.items ?? data ?? []) as any[];
			stats = await getDriveStats(token);
		} catch (error: any) {
			errorMessage = error?.message ?? '加载失败';
		} finally {
			loading = false;
		}
	};

	const openFolder = (node: any) => {
		parentId = node.id;
		trail = [...trail, { id: node.id, name: node.name }];
		query = '';
		void load();
	};

	const goTo = (index: number) => {
		trail = trail.slice(0, index + 1);
		parentId = trail[index].id;
		query = '';
		void load();
	};

	const makeFolder = async () => {
		const name = newFolderName.trim();
		if (!name) return;
		try {
			await createDriveFolder(token, name, parentId);
			newFolderName = '';
			toast.success('文件夹已创建');
			await load();
		} catch (error: any) {
			toast.error(error?.message ?? '创建失败');
		}
	};

	const onUpload = async (event: Event) => {
		const input = event.target as HTMLInputElement;
		const file = input.files?.[0];
		if (!file) return;
		uploading = true;
		try {
			await uploadDriveFile(token, file, parentId);
			toast.success(`已上传 ${file.name}`);
			await load();
		} catch (error: any) {
			toast.error(error?.message ?? '上传失败');
		} finally {
			uploading = false;
			input.value = '';
		}
	};

	const rename = async (node: any) => {
		const name = prompt('新名称', node.name);
		if (!name || name === node.name) return;
		try {
			await renameDriveNode(token, node.id, { name });
			await load();
		} catch (error: any) {
			toast.error(error?.message ?? '重命名失败');
		}
	};

	const remove = async (node: any) => {
		if (!confirm(`把「${node.name}」移到回收站？`)) return;
		try {
			await trashDriveNode(token, node.id);
			await load();
		} catch (error: any) {
			toast.error(error?.message ?? '删除失败');
		}
	};

	const restore = async (node: any) => {
		try {
			await restoreDriveNode(token, node.id);
			toast.success('已恢复');
			await load();
		} catch (error: any) {
			toast.error(error?.message ?? '恢复失败');
		}
	};

	const share = async () => {
		const id = shareTargetId.trim();
		const user = shareUserId.trim();
		if (!id || !user) {
			toast.error('先填节点 ID 和对方用户 ID');
			return;
		}
		try {
			await shareDriveNode(token, id, user, 'read');
			toast.success('已共享（只读）');
		} catch (error: any) {
			toast.error(error?.message ?? '共享失败');
		}
	};

	onMount(() => {
		token = localStorage.token ?? '';
		void load();
	});
</script>

<div class="mx-auto w-full max-w-5xl px-4 py-6">
	<header class="mb-4 flex flex-wrap items-center justify-between gap-3">
		<h1 class="text-xl font-semibold">云盘</h1>
		{#if stats}
			<p class="text-sm text-gray-500 dark:text-gray-400">
				已用 {humanSize(stats.used_bytes ?? 0)}
				{#if stats.quota_bytes} / {humanSize(stats.quota_bytes)}{/if}
				· 文件 {stats.files ?? 0} · 目录 {stats.folders ?? 0}
			</p>
		{/if}
	</header>

	<nav class="mb-3 flex flex-wrap items-center gap-1 text-sm">
		{#each trail as crumb, index}
			<button
				class="rounded px-2 py-1 hover:bg-gray-100 dark:hover:bg-gray-800"
				class:text-gray-400={index < trail.length - 1}
				on:click={() => goTo(index)}
			>
				{crumb.name}
			</button>
			{#if index < trail.length - 1}<span class="text-gray-400">/</span>{/if}
		{/each}
	</nav>

	<div class="mb-4 flex flex-wrap items-center gap-2">
		<input
			class="min-w-[12rem] flex-1 rounded-lg border border-gray-300 bg-transparent px-3 py-2 text-sm dark:border-gray-700"
			placeholder="搜索文件名"
			bind:value={query}
			on:keydown={(e) => e.key === 'Enter' && load()}
		/>
		<select
			class="rounded-lg border border-gray-300 bg-transparent px-3 py-2 text-sm dark:border-gray-700"
			bind:value={sort}
			on:change={load}
		>
			<option value="name">按名称</option>
			<option value="size">按大小</option>
			<option value="updated">按时间</option>
		</select>
		<button
			class="rounded-lg bg-gray-900 px-3 py-2 text-sm text-white dark:bg-white dark:text-black"
			on:click={load}
		>
			查询
		</button>
	</div>

	<div class="mb-4 flex flex-wrap items-center gap-2">
		<input
			class="rounded-lg border border-gray-300 bg-transparent px-3 py-2 text-sm dark:border-gray-700"
			placeholder="新文件夹名称"
			bind:value={newFolderName}
		/>
		<button
			class="rounded-lg border border-gray-300 px-3 py-2 text-sm dark:border-gray-700"
			on:click={makeFolder}
		>
			新建文件夹
		</button>
		<label class="cursor-pointer rounded-lg border border-gray-300 px-3 py-2 text-sm dark:border-gray-700">
			{uploading ? '上传中…' : '上传文件'}
			<input class="hidden" type="file" on:change={onUpload} />
		</label>
	</div>

	{#if errorMessage}
		<p class="mb-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-600 dark:bg-red-900/20">
			{errorMessage}
		</p>
	{/if}

	<div class="overflow-hidden rounded-xl border border-gray-200 dark:border-gray-800">
		{#if loading}
			<p class="px-4 py-6 text-center text-sm text-gray-500">加载中…</p>
		{:else if items.length === 0}
			<p class="px-4 py-6 text-center text-sm text-gray-500">这里还没有文件</p>
		{:else}
			<ul class="divide-y divide-gray-200 dark:divide-gray-800">
				{#each items as node}
					<li class="flex flex-wrap items-center gap-2 px-4 py-3 text-sm">
						<span class="w-5 text-center">{node.kind === 'folder' ? '📁' : '📄'}</span>
						{#if node.kind === 'folder'}
							<button class="font-medium hover:underline" on:click={() => openFolder(node)}>
								{node.name}
							</button>
						{:else}
							<a
								class="font-medium hover:underline"
								href={downloadDriveUrl(node.id)}
								target="_blank"
								rel="noreferrer"
							>
								{node.name}
							</a>
						{/if}
						<span class="ml-auto text-gray-500">{humanSize(node.size ?? 0)}</span>
						<span class="text-gray-400">{humanTime(node.updated_at ?? 0)}</span>
						<button class="text-gray-500 hover:underline" on:click={() => rename(node)}>改名</button>
						<button class="text-gray-500 hover:underline" on:click={() => remove(node)}>删除</button>
						{#if node.deleted_at}
							<button class="text-gray-500 hover:underline" on:click={() => restore(node)}>恢复</button>
						{/if}
					</li>
				{/each}
			</ul>
		{/if}
	</div>

	<section class="mt-6 rounded-xl border border-gray-200 p-4 text-sm dark:border-gray-800">
		<h2 class="mb-2 font-medium">共享给它人</h2>
		<div class="flex flex-wrap gap-2">
			<input
				class="rounded-lg border border-gray-300 bg-transparent px-3 py-2 dark:border-gray-700"
				placeholder="节点 ID"
				bind:value={shareTargetId}
			/>
			<input
				class="rounded-lg border border-gray-300 bg-transparent px-3 py-2 dark:border-gray-700"
				placeholder="对方用户 ID"
				bind:value={shareUserId}
			/>
			<button
				class="rounded-lg border border-gray-300 px-3 py-2 dark:border-gray-700"
				on:click={share}
			>
				共享（只读）
			</button>
		</div>
		<p class="mt-2 text-xs text-gray-500">
			共享后对方能在「与我共享」里看到；写入权限需要在权限页里单独给。
		</p>
	</section>
</div>
