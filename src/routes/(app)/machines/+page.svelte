<script lang="ts">
	/**
	 * 我的工作区（云电脑 / 云手机）。
	 *
	 * 侧边栏「工作区」之外单独一页，用于：
	 *  - 列出自己名下的沙箱，显示状态与对应域名；
	 *  - 新开一个工作区（默认复用同对话实例）；
	 *  - 在页面内直接嵌入 Selkies 画面（纯 WebSocket，单端口，无需 UDP）；
	 *  - 停止 / 删除 / 查看发布地址。
	 *
	 * 使用 Svelte 5 的 legacy 语法（let、$:、on:click），与仓库里其它老页面一致。
	 */
	import { onMount } from 'svelte';
	import { toast } from 'svelte-sonner';

	import {
		listSandboxes,
		launchSandbox,
		touchSandbox,
		stopSandbox,
		deleteSandbox,
		listSandboxAddresses,
		liveUrl,
		type Sandbox
	} from '$lib/apis/sandbox';

	let loading = true;
	let busy = false;
	let items: Sandbox[] = [];
	let activeId = '';
	let kind: 'workspace' | 'phone' = 'workspace';
	let conversationId = '';
	let addresses: Record<string, any> | null = null;

	$: active = items.find((it) => it.id === activeId) || null;
	$: activeLiveUrl = active ? liveUrl(active) : null;

	const stateText: Record<string, string> = {
		creating: '创建中',
		running: '运行中',
		idle: '空闲',
		stopped: '已停止',
		deleted: '已删除'
	};

	async function refresh() {
		loading = true;
		try {
			items = await listSandboxes();
		} catch (err) {
			toast.error(err instanceof Error ? err.message : '加载失败');
			items = [];
		} finally {
			loading = false;
		}
	}

	async function launch() {
		busy = true;
		try {
			const created = await launchSandbox({
				kind,
				conversation_id: conversationId.trim() || null
			});
			activeId = created?.id || '';
			toast.success('工作区已就绪');
			await refresh();
		} catch (err) {
			toast.error(err instanceof Error ? err.message : '创建失败');
		} finally {
			busy = false;
		}
	}

	async function keepAlive(item: Sandbox) {
		try {
			await touchSandbox(item.id);
			toast.success('已续期');
			await refresh();
		} catch (err) {
			toast.error(err instanceof Error ? err.message : '续期失败');
		}
	}

	async function stop(item: Sandbox) {
		try {
			await stopSandbox(item.id);
			toast.success('已停止，数据仍在');
			await refresh();
		} catch (err) {
			toast.error(err instanceof Error ? err.message : '停止失败');
		}
	}

	async function remove(item: Sandbox) {
		if (!confirm(`删除「${item.container_name}」？容器与卷会一起清空，数据无法恢复。`)) return;
		try {
			await deleteSandbox(item.id);
			if (activeId === item.id) activeId = '';
			toast.success('已删除');
			await refresh();
		} catch (err) {
			toast.error(err instanceof Error ? err.message : '删除失败');
		}
	}

	async function showAddresses(item: Sandbox) {
		try {
			addresses = await listSandboxAddresses(item.id);
		} catch (err) {
			addresses = null;
			toast.error(err instanceof Error ? err.message : '取地址失败');
		}
	}

	onMount(refresh);
</script>

<div class="mx-auto w-full max-w-6xl px-3 py-4 sm:px-6">
	<div class="mb-4 flex flex-wrap items-end justify-between gap-3">
		<div>
			<h1 class="text-xl font-semibold">我的工作区</h1>
			<p class="text-sm text-gray-500">
				这里是你自己的云电脑与云手机。画面走 WebSocket 单端口，不走 UDP；关闭页面不会丢数据。
			</p>
		</div>
		<div class="flex items-center gap-2">
			<a
				class="rounded-lg border px-3 py-1.5 text-sm"
				href="/co-browse">共视浏览器</a
			>
			<button
				class="rounded-lg bg-black px-3 py-1.5 text-sm text-white dark:bg-white dark:text-black"
				on:click={refresh}
				disabled={loading}>刷新</button
			>
		</div>
	</div>

	<div class="mb-5 flex flex-wrap items-center gap-2 rounded-xl border p-3">
		<select class="rounded-lg border px-2 py-1.5 text-sm" bind:value={kind}>
			<option value="workspace">云电脑（图形桌面）</option>
			<option value="phone">云手机（Android）</option>
		</select>
		<input
			class="w-56 rounded-lg border px-2 py-1.5 text-sm"
			placeholder="会话 ID（可留空）"
			bind:value={conversationId}
		/>
		<button
			class="rounded-lg bg-black px-3 py-1.5 text-sm text-white disabled:opacity-50 dark:bg-white dark:text-black"
			on:click={launch}
			disabled={busy}>{busy ? '创建中…' : '新开工作区'}</button
		>
		<span class="text-xs text-gray-500">同一会话同类型会复用已有实例，避免卷冲突。</span>
	</div>

	{#if loading}
		<p class="text-sm text-gray-500">加载中…</p>
	{:else if items.length === 0}
		<p class="text-sm text-gray-500">还没有工作区，先在上面新开一个。</p>
	{:else}
		<div class="grid gap-3 sm:grid-cols-2">
			{#each items as item (item.id)}
				<div
					class={item.id === activeId
						? 'rounded-xl border border-black p-3 dark:border-white'
						: 'rounded-xl border p-3'}
				>
					<div class="flex items-start justify-between gap-2">
						<div class="min-w-0">
							<div class="truncate text-sm font-medium">{item.container_name}</div>
							<div class="text-xs text-gray-500">
								{item.kind === 'phone' ? '云手机' : '云电脑'} · {stateText[item.state] || item.state}
								{#if item.hostname}
									· <a class="underline" href="https://{item.hostname}" target="_blank" rel="noreferrer"
										>{item.hostname}</a
									>
								{/if}
							</div>
						</div>
						<button
							class="shrink-0 rounded-lg border px-2 py-1 text-xs"
							on:click={() => (activeId = item.id)}>打开</button
						>
					</div>

					<div class="mt-2 flex flex-wrap gap-1.5 text-xs">
						<button class="rounded-lg border px-2 py-1" on:click={() => keepAlive(item)}>续期</button>
						<button class="rounded-lg border px-2 py-1" on:click={() => stop(item)}>停止</button>
						<button class="rounded-lg border px-2 py-1" on:click={() => showAddresses(item)}
							>发布地址</button
						>
						<button class="rounded-lg border px-2 py-1 text-red-600" on:click={() => remove(item)}
							>删除</button
						>
					</div>
				</div>
			{/each}
		</div>
	{/if}

	{#if addresses}
		<div class="mt-4 rounded-xl border p-3 text-xs">
			<div class="mb-1 font-medium">发布地址</div>
			<pre class="overflow-auto whitespace-pre-wrap break-all text-gray-600"
				>{JSON.stringify(addresses, null, 2)}</pre>
		</div>
	{/if}

	{#if active && activeLiveUrl}
		<div class="mt-5">
			<div class="mb-2 flex items-center justify-between">
				<div class="text-sm font-medium">{active.container_name} 实时画面</div>
				<a
					class="text-xs underline"
					href={activeLiveUrl}
					target="_blank"
					rel="noreferrer">在新窗口打开</a
				>
			</div>
			<iframe
				title={active.container_name}
				src={activeLiveUrl}
				class="h-[70vh] w-full rounded-xl border"
				allow="clipboard-read; clipboard-write; fullscreen; microphone; camera"
			/>
		</div>
	{/if}
</div>
