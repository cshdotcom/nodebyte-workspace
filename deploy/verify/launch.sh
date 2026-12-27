#!/usr/bin/env bash
# NodeByte 沙箱端到端联调：起服务 -> 等就绪 -> 开箱验容器 -> 清理。
#
# 用法：
#   ./launch.sh                          # 本机 compose 起服务，再用管理员账号开一台云电脑
#   ./launch.sh --build                  # 同上，但强制重新构建镜像
#   ./launch.sh --kind phone             # 验云手机
#   ./launch.sh --keep                   # 验完保留沙箱，方便手动打开画面
#   ./launch.sh --no-compose --base-url https://ws.example.com   # 只验已有的远端
#
# 需要的环境变量（或命令行参数）：
#   NODEBYTE_EMAIL / NODEBYTE_PASSWORD   管理员账号
# 退出码：0 全过；1 有失败；2 环境缺东西。
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEPLOY_DIR="$(cd "$HERE/.." && pwd)"
BACKEND_DIR="$(cd "$DEPLOY_DIR/../backend" && pwd)"

BUILD=0
NO_COMPOSE=0
BASE_URL="${NODEBYTE_URL:-http://127.0.0.1:8080}"
KIND="workspace"
KEEP=0
WAIT_SECONDS=180
VERIFY_ARGS=()

usage() {
	sed -n '2,20p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
}

while [[ $# -gt 0 ]]; do
	case "$1" in
		--build) BUILD=1 ;;
		--no-compose) NO_COMPOSE=1 ;;
		--base-url) BASE_URL="$2"; shift ;;
		--kind) KIND="$2"; shift ;;
		--keep) KEEP=1 ;;
		--wait) WAIT_SECONDS="$2"; shift ;;
		-h|--help) usage; exit 0 ;;
		*) echo "未知参数：$1" >&2; usage; exit 2 ;;
	esac
	shift
done

say() { printf '\033[1m==> %s\033[0m\n' "$*"; }
die() { printf '\033[31m错误：%s\033[0m\n' "$*" >&2; exit 2; }

command -v python3 >/dev/null || die "需要 python3"

if [[ "$NO_COMPOSE" -eq 0 ]]; then
	say "检查 docker"
	command -v docker >/dev/null || die "没有 docker：这一步必须在有 docker 的宿主上跑（家里服务器/VPS）"
	docker info >/dev/null 2>&1 || die "docker daemon 没起来，先 systemctl start docker"
	docker compose version >/dev/null 2>&1 || die "需要 docker compose v2（docker compose 子命令）"

	say "启动服务栈"
	if [[ "$BUILD" -eq 1 ]]; then
		( cd "$DEPLOY_DIR" && docker compose up -d --build )
	else
		( cd "$DEPLOY_DIR" && docker compose up -d )
	fi
fi

say "等待服务就绪（最多 ${WAIT_SECONDS}s）"
deadline=$(( $(date +%s) + WAIT_SECONDS ))
until curl -fsS -o /dev/null --max-time 3 "$BASE_URL/api/v1/config"; do
	if [[ $(date +%s) -ge $deadline ]]; then
		echo "服务在 ${WAIT_SECONDS}s 内没有起来，看日志：" >&2
		if [[ "$NO_COMPOSE" -eq 0 ]]; then
			( cd "$DEPLOY_DIR" && docker compose logs --tail=50 ) >&2 || true
		fi
		exit 1
	fi
	sleep 3
done

if [[ -z "${NODEBYTE_EMAIL:-}" || -z "${NODEBYTE_PASSWORD:-}" ]]; then
	read -rp "管理员邮箱：" NODEBYTE_EMAIL
	read -rsp "管理员密码：" NODEBYTE_PASSWORD; echo
	if [[ -z "$NODEBYTE_EMAIL" || -z "$NODEBYTE_PASSWORD" ]]; then
		die "没有账号密码无法登录（也可以先用 --token 方式跑 verify.py）"
	fi
fi

say "开始联调（$KIND）"
VERIFY_ARGS=(--base-url "$BASE_URL" --kind "$KIND" --backend-path "$BACKEND_DIR" --docker auto)
[[ "$KEEP" -eq 1 ]] && VERIFY_ARGS+=(--keep)

set +e
NODEBYTE_EMAIL="$NODEBYTE_EMAIL" NODEBYTE_PASSWORD="$NODEBYTE_PASSWORD" \
	python3 "$HERE/verify.py" "${VERIFY_ARGS[@]}"
code=$?
set -e

if [[ $code -eq 0 ]]; then
	say "通过。接下来可以："
	cat <<'TIP'
  - 浏览器打开管理控制台：<你的域名>/static/admin/console.html
  - 在后台填 Cloudflare 五项并点「测试连接」，再发布一台沙箱拿真实子域
  - 手机/桌面用客户端桥：cd deploy/bridge && python3 bridge.py
TIP
else
	say "有失败项。常见原因："
	cat <<'TIP'
  - enabled=False        -> .env 里 ENABLE_SANDBOX=true 后重启
  - 连不上 docker        -> 容器里需要挂 /var/run/docker.sock，或被 ENABLE_SANDBOX_DOCKER 关掉了
  - 一直 creating        -> docker compose logs backend，看拉镜像是否失败
  - 403 名额用尽         -> 后台把「沙箱数」配额调大，或先删掉旧实例
TIP
fi

exit $code
