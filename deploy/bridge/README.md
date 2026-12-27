# NodeByte 客户端桥（bridge）

在你自己的电脑或手机上跑的一个小程序：**只做认证和转发，不存任何业务数据**。
打开浏览器看到的就是服务端那一整套 NodeByte Workspace 页面，已经登录好。

## 它解决什么

| 场景 | 桥的做法 |
| --- | --- |
| 想在本地桌面上用，但不想装一套前端 | 页面永远来自服务端，桥只负责搬运 |
| 每次都要输一遍账号密码 | 登录一次，令牌以 Cookie 形式注入浏览器 |
| 实时画面（云电脑/云手机）要 WebSocket | 桥做字节级双向透传，不解析帧，不改协议 |
| 手机等弱设备 | 只依赖 Python 标准库，无需 Node、无需编译 |
| 服务端升级 | 客户端零改动，刷新即生效 |

> 注意：桥不是 VPN，也不是代理池。它默认只监听 `127.0.0.1`，只有本机能连。

## 用法

```bash
python3 bridge.py
# 服务端地址：https://ws.example.com
# 账号：you@example.com
# 密码：********
# 桥已就绪：http://127.0.0.1:41235/  ->  https://ws.example.com
```

常用参数：

```bash
python3 bridge.py --server https://ws.example.com --email you@example.com   # 只问密码
python3 bridge.py --port 8790 --no-browser                                  # 固定端口、不开浏览器
NODEBYTE_BRIDGE_PASSWORD=xxx python3 bridge.py                              # 无交互（注意 shell 历史）
python3 bridge.py --logout                                                  # 清除本地令牌
```

本地只保存 `~/.nodebyte/bridge.json`（权限 600）：
`{ "server": ..., "email": ..., "token": ... }`。Token 过期就重跑一次。

## 自检

```bash
cd deploy/bridge && python3 -m unittest -v test_bridge
```

覆盖：请求转发与 Host/Origin 改写、Cookie 注入与上游 Cookie 剥壳、
绝对跳转改写为相对路径、WebSocket 握手与字节透传。

## 已知边界

- 上游必须是 `http://` 或 `https://`，桥按 `Host` 头改写成上游的 `host:port`；
  如果你的服务端在反向代理后面并且严格校验 `Host`，把代理的 `Host` 白名单加上即可。
- 请求体一次性读入内存（单文件上传走服务端分片接口，不走桥）。
- 桥不做多用户会话隔离：一个桥进程对应一个已登录身份。多人共用请各自起一个。
