<script lang="ts">
	/**
	 * 共视浏览器（AI 与我看同一块屏幕）。
	 *
	 * 页面做四件事：
	 *  1. 把服务端推来的画面画到 canvas 上（只画最新帧，慢就丢）；
	 *  2. 点/拖/滚 → 换算成页面坐标发给后端（用户自己也能操作，不必先「接管」）；
	 *  3. 隐藏 textarea 承接输入法组字，最终文本整段发过去（中文才打得对）；
	 *  4. 播网页声音、开麦、录制，以及 AI 请求协助时的接手机制。
	 */
	import { onDestroy, onMount } from 'svelte';
	import { toast } from 'svelte-sonner';

	import {
		acceptHelp,
		closeBrowserSession,
		createBrowserSession,
		declineHelp,
		getBrowserSession,
		handback,
		openMedia,
		openStream,
		startRecord,
		stopRecord,
		takeControl,
		userInput,
		type BrowserSession
	} from '$lib/apis/browser';
	import { RemoteIME } from '$lib/utils/remote-ime';

	let session: BrowserSession | null = null;
	let canvas: HTMLCanvasElement;
	let imeInput: HTMLTextAreaElement;
	let starting = false;
	let url = 'about:blank';
	let note = '';
	let recording = false;
	let micOn = false;
	let listening = false;

	let stream: WebSocket | null = null;
	let audioWs: WebSocket | null = null;
	let micWs: WebSocket | null = null;
	let mediaSource: MediaSource | null = null;
	let audioEl: HTMLAudioElement;
	let recorder: MediaRecorder | null = null;
	let detachIme: (() => void) | null = null;
	let pollTimer: number | undefined;

	const ime = new RemoteIME({
		type: (text) => send({ kind: 'type', payload: { text } }),
		key: (key) => send({ kind: 'key', payload: { key } })
	});

	$: holder = session?.lease?.holder ?? null;
	$: helpPending = !!session?.lease?.help?.pending;
	$: helpReason = session?.lease?.help?.reason ?? '';

	async function send(kind: string, payload: Record<string, unknown>) {
		if (!session) return;
		try {
			await userInput(session.id, kind, payload);
		} catch (err) {
			toast.error(err instanceof Error ? err.message : '操作失败');
		}
	}

	/** 画面坐标 -> 页面坐标：canvas 是缩放显示的，比例要按实际像素算。 */
	function toPage(ev: PointerEvent) {
		const rect = canvas.getBoundingClientRect();
		const x = ((ev.clientX - rect.left) / rect.width) * canvas.width;
		const y = ((ev.clientY - rect.top) / rect.height) * canvas.height;
		return { x, y };
	}

	async function onClick(ev: PointerEvent) {
		if (!session) return;
		const { x, y } = toPage(ev);
		// 点画面同时把焦点给隐藏输入框：移动端点一下就能唤起键盘
		imeInput?.focus({ preventScroll: true });
		await send('click', { x, y });
	}

	async function onWheel(ev: WheelEvent) {
		ev.preventDefault();
		await send('scroll', { dx: ev.deltaX, dy: ev.deltaY });
	}

	function drawFrame(blob: Blob) {
		if (!canvas) return;
		const bitmap = URL.createObjectURL(blob);
		const img = new Image();
		img.onload = () => {
			// 首帧决定画布尺寸，之后按服务端真实分辨率走（dpr 由后端换算）
			if (canvas.width !== img.naturalWidth || canvas.height !== img.naturalHeight) {
				canvas.width = img.naturalWidth;
				canvas.height = img.naturalHeight;
			}
			canvas.getContext('2d')?.drawImage(img, 0, 0);
			URL.revokeObjectURL(bitmap);
		};
		img.onerror = () => URL.revokeObjectURL(bitmap);
		img.src = bitmap;
	}

	async function refresh() {
		if (!session) return;
		try {
			session = await getBrowserSession(session.id);
		} catch {
			/* 轮询失败不打断使用，下一轮再试 */
		}
	}

	async function start() {
		starting = true;
		try {
			session = await createBrowserSession({
				url,
				allow_record: true,
				allow_mic: false,
				allow_camera: false
			});
			await attach();
		} catch (err) {
			toast.error(err instanceof Error ? err.message : '无法创建会话');
		} finally {
			starting = false;
		}
	}

	async function attach() {
		if (!session) return;
		stream?.close();
		stream = openStream(session.id, drawFrame);
		detachIme?.();
		detachIme = ime.attach(imeInput);
		pollTimer = window.setInterval(refresh, 2000);
	}

	async function toggleAudio() {
		if (!session) return;
		if (listening) {
			audioWs?.close();
			mediaSource = null;
			listening = false;
			return;
		}
		audioWs = openMedia(session.id, 'audio', 'listen');
		audioWs.binaryType = 'arraybuffer';
		if ('MediaSource' in window) {
			mediaSource = new MediaSource();
			audioEl.src = URL.createObjectURL(mediaSource);
			const source = mediaSource;
			source.addEventListener('sourceopen', () => {
				try {
					const sb = source.addSourceBuffer('audio/webm; codecs=opus');
					audioWs!.onmessage = (ev) => {
						if (typeof ev.data === 'string') return;
						const buf = ev.data as ArrayBuffer;
						if (!sb.updating) {
							try {
								sb.appendBuffer(buf);
							} catch {
								/* 编码不匹配就静默丢弃，不影响画面 */
							}
						}
					};
					void audioEl.play();
				} catch {
					toast.error('浏览器不支持 WebM 音频解码');
				}
			});
		} else {
			toast.error('当前浏览器不支持流式音频');
		}
		listening = true;
	}

	async function toggleMic() {
		if (!session) return;
		if (micOn) {
			micWs?.close();
			recorder?.state === 'recording' && recorder.stop();
			recorder = null;
			micOn = false;
			return;
		}
		try {
			const media = await navigator.mediaDevices.getUserMedia({ audio: true });
			micWs = openMedia(session.id, 'mic', 'talk');
			micWs.binaryType = 'arraybuffer';
			const mr = new MediaRecorder(media, { mimeType: 'audio/webm; codecs=opus' });
			mr.ondataavailable = async (ev) => {
				if (ev.data.size && micWs?.readyState === WebSocket.OPEN) {
					micWs.send(await ev.data.arrayBuffer());
				}
			};
			mr.start(250);
			recorder = mr;
			micOn = true;
		} catch (err) {
			toast.error('麦克风不可用（需要在会话里开启授权并允许浏览器录音）');
		}
	}

	async function toggleRecord() {
		if (!session) return;
		try {
			if (recording) {
				const info = await stopRecord(session.id);
				recording = false;
				toast.success(info.webm ? '已保存并封装为 webm' : '已保存分轨素材');
			} else {
				await startRecord(session.id);
				recording = true;
				toast.success('开始录制（参与者都能看到）');
			}
		} catch (err) {
			toast.error(err instanceof Error ? err.message : '录制操作失败');
		}
	}

	async function doAcceptHelp() {
		if (!session) return;
		session.lease = await acceptHelp(session.id);
		imeInput?.focus({ preventScroll: true });
	}

	async function doHandback() {
		if (!session) return;
		session.lease = await handback(session.id, note);
		note = '';
	}

	async function doAiControl() {
		if (!session) return;
		session.lease = await takeControl(session.id, 'ai', true);
	}

	async function closeAll() {
		if (!session) return;
		stream?.close();
		audioWs?.close();
		micWs?.close();
		recorder?.stop();
		await closeBrowserSession(session.id).catch(() => null);
		session = null;
	}

	onMount(() => {
		return () => {
			detachIme?.();
			window.clearInterval(pollTimer);
			stream?.close();
			audioWs?.close();
			micWs?.close();
		};
	});

	onDestroy(() => {
		window.clearInterval(pollTimer);
	});
</script>

<div class="flex h-full flex-col gap-3 p-4">
	<div class="flex flex-wrap items-center gap-2">
		<input
			class="min-w-0 flex-1 rounded-lg bg-gray-50 px-3 py-2 text-sm dark:bg-gray-850"
			bind:value={url}
			placeholder="要打开的地址"
		/>
		<button
			class="rounded-lg bg-black px-3 py-2 text-sm text-white disabled:opacity-50 dark:bg-white dark:text-black"
			on:click={start}
			disabled={starting}
		>
			{starting ? '启动中…' : session ? '重开' : '开始共视'}
		</button>
		{#if session}
			<button class="rounded-lg bg-gray-100 px-3 py-2 text-sm dark:bg-gray-800" on:click={toggleAudio}>
				{listening ? '关闭声音' : '听网页声音'}
			</button>
			<button class="rounded-lg bg-gray-100 px-3 py-2 text-sm dark:bg-gray-800" on:click={toggleMic}>
				{micOn ? '停止说话' : '对着麦克风说'}
			</button>
			<button
				class="rounded-lg px-3 py-2 text-sm {recording
					? 'bg-red-500 text-white'
					: 'bg-gray-100 dark:bg-gray-800'}"
				on:click={toggleRecord}
			>
				{recording ? '停止录制' : '录制'}
			</button>
			<button class="rounded-lg bg-gray-100 px-3 py-2 text-sm dark:bg-gray-800" on:click={closeAll}>
				结束
			</button>
		{/if}
	</div>

	{#if helpPending}
		<div class="rounded-xl border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900">
			<div class="font-medium">AI 请求你接手：{helpReason}</div>
			<div class="mt-2 flex flex-wrap gap-2">
				<button class="rounded-lg bg-amber-600 px-3 py-1.5 text-white" on:click={doAcceptHelp}>
					我来操作
				</button>
				<button class="rounded-lg bg-white px-3 py-1.5 text-amber-900" on:click={() => declineHelp(session?.id ?? '')}>
					它自己继续
				</button>
			</div>
		</div>
	{/if}

	{#if session}
		<div class="flex items-center gap-3 text-xs text-gray-500">
			<span>
				控制权：{holder === 'user' ? '你' : holder === 'ai' ? 'AI' : '空闲'}
			</span>
			<button class="underline" on:click={doAiControl}>让 AI 接管</button>
			{#if holder === 'user'}
				<input
					class="min-w-0 flex-1 rounded bg-gray-50 px-2 py-1 dark:bg-gray-850"
					bind:value={note}
					placeholder="交回时给 AI 留一句说明（如：验证码已填）"
				/>
				<button class="underline" on:click={doHandback}>交回 AI</button>
			{/if}
		</div>

		<div class="relative min-h-0 flex-1 overflow-hidden rounded-xl bg-black">
			<canvas
				bind:this={canvas}
				class="h-full w-full cursor-crosshair"
				width="1280"
				height="800"
				on:pointerdown={onClick}
				on:wheel={onWheel}
			></canvas>
			<!-- 真实但不可见的输入框：移动端点画面就能唤起输入法，组字在这里完成 -->
			<textarea
				bind:this={imeInput}
				class="pointer-events-none absolute bottom-0 left-0 h-8 w-8 opacity-0"
				autocapitalize="off"
				autocomplete="off"
				spellcheck="false"
			></textarea>
		</div>
		{#if session.driver === 'fake'}
			<div class="text-xs text-amber-600">
				当前是占位驱动（没有连上真实浏览器），画面与动作都不是真的。
			</div>
		{/if}
	{:else}
		<div class="text-sm text-gray-500">
			开一个会话后，AI 在这块屏幕上的每一步你都能看见；你也可以直接上手。
		</div>
	{/if}
</div>

<audio bind:this={audioEl} class="hidden"></audio>
