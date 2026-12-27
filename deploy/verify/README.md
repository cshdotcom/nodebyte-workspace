# 沙箱端到端联调（deploy/verify）

单测验的是逻辑，这里验的是**链路**：在真实宿主上把一台云电脑/云手机开起来、看清它、再收拾干净。

## 一条命令

```bash
cd deploy/verify
NODEBYTE_EMAIL=admin@example.com NODEBYTE_PASSWORD=*** ./launch.sh
```

它会依次做：

1. 检查 docker 与 `docker compose`（v2）
2. `docker compose up -d`（加 `--build` 会重建镜像）
3. 轮询 `GET /api/v1/config` 直到服务就绪（默认等 180s，`--wait` 可调）
4. 调 `verify.py` 做完整校验
5. 失败时给出按现象分类的排查提示

## 校验器单独用

```bash
python3 verify.py --base-url https://ws.example.com --email a@b.c --password ***
python3 verify.py --base-url http://127.0.0.1:8080 --token "$TOKEN" --kind phone
python3 verify.py --base-url ... --keep            # 保留沙箱，手动看画面
python3 verify.py --base-url ... --report out.json # 给 CI 用的机器可读报告
```

退出码：`0` 全过 / `1` 有失败项 / `2` 用法或环境问题。

## 校验的七个环节

| 环节 | 判据 | 失败时说明什么 |
| --- | --- | --- |
| 服务端可达 | `GET /api/v1/config` 返回 200 且是 NodeByte | 地址错、还是对着 404 页开箱 |
| 认证 | `POST /api/v1/auths/signin` 拿到 token | 账号密码或注册开关 |
| 沙箱能力 | `GET /api/v1/sandbox/status` 的 `enabled` 为真 | `ENABLE_SANDBOX` 没开 |
| 开箱 | `POST /api/v1/sandbox/` 返回实例 id | 配额、镜像拉取、docker 权限 |
| 进入运行态 | 轮询 `GET /api/v1/sandbox/{id}` 到 `running`/`idle` | 容器起不来，去看 docker 日志 |
| 进程白名单 | `docker exec <容器> ps -eo comm=` 比对后端白名单；出现 xmrig/nc 之类直接判失败 | 镜像被投毒或入口脚本写错 |
| 发布地址 | `GET /api/v1/sandbox/{id}/addresses` 有 urls | 基础域名没配 |
| 清理 | `DELETE /api/v1/sandbox/{id}` | 容器占用、卷删不掉 |

`--docker auto`（默认）时，本机没有 docker 就只验控制面并明确打印「跳过：本机无 docker」，
不会假装验过容器。

## 自检（不需要 docker、不需要真服务端）

```bash
cd deploy/verify && python3 -m unittest -v test_verify
```

8 项覆盖：正常链路、沙箱未开启、密码错、清理失败、`--keep`、运行态超时、
地址为空、报告落盘。假服务端会真的 `creating -> running` 走一遍轮询。

## 需要你确认的两件事

1. **docker socket**：服务端容器要能控制宿主 docker，compose 里需挂
   `/var/run/docker.sock`，否则「开箱」这一步一定失败。
2. **基础域名**：先在后台上传 Cloudflare 凭据并测试通过，`addresses` 才会有真实子域。
