<script lang="ts">
	export let className = 'size-4';
	export let strokeWidth = '1.5';
</script>

<svg
	class={className}
	aria-hidden="true"
	xmlns="http://www.w3.org/2000/svg"
	viewBox="0 0 24 24"
	stroke-width={strokeWidth}
	fill="none"
	stroke="currentColor"
	stroke-linecap="round"
	stroke-linejoin="round"
>
	<!-- 云盘：文件夹 + 云朵，与侧边栏其它图标同一笔触风格 -->
	<path d="M3 8.5V17a2 2 0 0 0 2 2h9.5" />
	<path d="M3 8.5V7a2 2 0 0 1 2-2h4l1.6 2H17a2 2 0 0 1 2 2v1.2" />
	<path d="M14.5 20a3 3 0 0 1 .4-5.97 4 4 0 0 1 7.6 1.2A2.6 2.6 0 0 1 21.6 20z" />
</svg>
