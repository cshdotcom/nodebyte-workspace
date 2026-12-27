/**
 * 远程输入法桥。
 *
 * 为什么不能「直接转发 keydown」：中文、日文要靠输入法组字，一个「你」在键盘上
 * 是 `ni` 两次按键加一次选词，中间还夹着候选框。把 keydown 原样发到远端，远端
 * 浏览器会收到一串拉丁字母，而不是一个字。
 *
 * 正确做法是在**本地**完成组字，只把最终文本发过去（CDP 的 `Input.insertText`
 * 就是为此存在的），另外把「回车/退格/方向键」这类没有文本的键单独发。
 *
 * 这个类只做状态机，不碰网络：`sink` 由调用方接到 `userInput(id, 'type' | 'key')`。
 */

export type ImeSink = {
	/** 一段确定的文本（组字结束、粘贴、单字符输入） */
	type: (text: string) => void | Promise<void>;
	/** 无文本的功能键，如 Enter、Backspace、Tab、ArrowLeft */
	key: (key: string) => void | Promise<void>;
};

/** 需要在本地拦下、转成 `key` 而不是文本的按键 */
const FUNCTION_KEYS = new Set([
	'Enter',
	'Backspace',
	'Tab',
	'Escape',
	'Delete',
	'ArrowUp',
	'ArrowDown',
	'ArrowLeft',
	'ArrowRight',
	'Home',
	'End',
	'PageUp',
	'PageDown'
]);

export class RemoteIME {
	private composing = false;
	/** 组字开始前输入框里已有的内容长度，用来算 compositionend 的净增量 */
	private baseline = 0;
	private detached = false;

	constructor(private readonly sink: ImeSink) {}

	/**
	 * 绑定到一个 **真实的** textarea：它不需要可见，但必须是可聚焦的 DOM 节点，
	 * 因为移动端只有聚焦真实输入元素才会唤起软键盘（这是「点了就能打字」的关键）。
	 */
	attach(el: HTMLTextAreaElement): () => void {
		const onCompositionStart = () => {
			this.composing = true;
			this.baseline = el.value.length;
		};

		const onCompositionEnd = (ev: CompositionEvent) => {
			this.composing = false;
			const text = ev.data ?? el.value.slice(this.baseline);
			el.value = '';
			this.baseline = 0;
			if (text) void this.sink.type(text);
		};

		const onInput = (ev: Event) => {
			if (this.composing) return;
			// 输入法被系统直接上屏（部分安卓 WebView 不发 compositionend）
			const ie = ev as InputEvent;
			const text = ie.data ?? el.value;
			el.value = '';
			if (text) void this.sink.type(text);
		};

		const onKeyDown = (ev: KeyboardEvent) => {
			if (this.composing || ev.isComposing) return;
			if (FUNCTION_KEYS.has(ev.key)) {
				ev.preventDefault();
				void this.sink.key(ev.key);
			}
		};

		const onPaste = (ev: ClipboardEvent) => {
			const text = ev.clipboardData?.getData('text') ?? '';
			if (!text) return;
			ev.preventDefault();
			void this.sink.type(text);
		};

		el.addEventListener('compositionstart', onCompositionStart);
		el.addEventListener('compositionend', onCompositionEnd);
		el.addEventListener('input', onInput);
		el.addEventListener('keydown', onKeyDown);
		el.addEventListener('paste', onPaste);

		return () => {
			if (this.detached) return;
			this.detached = true;
			el.removeEventListener('compositionstart', onCompositionStart);
			el.removeEventListener('compositionend', onCompositionEnd);
			el.removeEventListener('input', onInput);
			el.removeEventListener('keydown', onKeyDown);
			el.removeEventListener('paste', onPaste);
		};
	}

	get isComposing(): boolean {
		return this.composing;
	}
}
