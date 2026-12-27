"""数据面限速与日流量掐断。

配额（sandbox/publish_policy.PublishQuota）只能在「建立连接」时拦一道：
发布出来的站点一旦连上，就是一条长连接，控制面再也拿不到请求边界。
所以真正的流量控制必须落在数据面上 —— 由隧道侧每转发一段字节就记一次账，
超过日上限就把连接掐掉。本模块只负责「记账 + 判定」，不做 IO，便于单测。

设计取舍
--------
- 令牌桶按连接建：同一个用户开三条连接，不应该共享一个桶，否则弹一下就没。
  但**日流量按用户累计**，这是钱和滥用问题，必须合账。
- 判定函数返回 Decision，而不是抛异常：调用方（隧道/代理）在热路径上，
  不想为了「还能不能发」付异常的开销。
- 时间由调用方注入（now 参数），不在这里读 time.time()，这样跨天归零、时钟回拨
  都能在测试里精确复现。
"""

from __future__ import annotations

from dataclasses import dataclass, field

DAY_SECONDS = 86400


@dataclass
class Decision:
    """一次转发判定的结果。"""

    allowed: bool
    reason: str = ''
    # 建议立刻关闭连接的字节数水位（None 表示不受限）
    remaining: int | None = None

    def __bool__(self) -> bool:  # 方便 if d: ...
        return self.allowed


@dataclass
class Bucket:
    """令牌桶：rate 每秒补充字节，burst 允许的瞬时突发。"""

    rate: int
    burst: int
    tokens: float = 0.0
    last_ts: float = 0.0
    _started: bool = False

    def __post_init__(self) -> None:
        if self.rate < 0 or self.burst < 0:
            raise ValueError('rate/burst 不能为负')
        self.tokens = float(self.burst)

    def take(self, amount: int, now: float) -> bool:
        """取走 amount 字节；不足返回 False（不扣）。rate=0 视为不限速。"""
        if amount < 0:
            raise ValueError('amount 不能为负')
        if self.rate == 0:
            self.last_ts = now
            return True
        if not self._started:
            self.tokens = float(self.burst)
            self._started = True
        else:
            elapsed = max(0.0, now - self.last_ts)
            self.tokens = min(float(self.burst), self.tokens + elapsed * self.rate)
        self.last_ts = now
        if amount > self.tokens:
            return False
        self.tokens -= amount
        return True


@dataclass
class DailyCounter:
    """按 UTC 自然日累计字节，跨天自动归零。"""

    used: int = 0
    day: int = -1

    def add(self, amount: int, now: float) -> int:
        today = int(now // DAY_SECONDS)
        if today != self.day:
            self.day = today
            self.used = 0
        self.used += max(0, amount)
        return self.used


@dataclass
class ConnectionGuard:
    """一条长连接的守卫：先过令牌桶（速率），再过日上限（总量）。"""

    upload_rate: int = 0  # 字节/秒，0 不限
    download_rate: int = 0
    burst_seconds: int = 5  # 允许攒多少秒的突发
    upload: DailyCounter = field(default_factory=DailyCounter)
    download: DailyCounter = field(default_factory=DailyCounter)
    daily_upload_limit: int = 0  # 0 不限
    daily_download_limit: int = 0
    closed: bool = False

    def __post_init__(self) -> None:
        self._up = Bucket(self.upload_rate, max(1, self.upload_rate * self.burst_seconds))
        self._down = Bucket(self.download_rate, max(1, self.download_rate * self.burst_seconds))

    def check_upload(self, amount: int, now: float) -> Decision:
        return self._check('上传', amount, now, self._up, self.upload, self.daily_upload_limit)

    def check_download(self, amount: int, now: float) -> Decision:
        return self._check('下载', amount, now, self._down, self.download, self.daily_download_limit)

    def _check(self, label, amount, now, bucket: Bucket, counter: DailyCounter, limit: int) -> Decision:
        if self.closed:
            return Decision(False, '连接已终止')
        if amount <= 0:
            return Decision(True, '', None)

        # 先算总量：超了就没必要再看速率
        if limit:
            today_used = counter.used if int(now // DAY_SECONDS) == counter.day else 0
            remaining = max(0, limit - today_used)
            if amount > remaining:
                self.closed = True
                counter.add(amount, now)
                return Decision(False, f'{label}今日额度已用尽', 0)

        if not bucket.take(amount, now):
            # 限速不终止连接，只让调用方稍后重试（TCP 背压天然会这么做）
            return Decision(False, f'{label}触发限速', None)

        used = counter.add(amount, now)
        remaining = None if not limit else max(0, limit - used)
        return Decision(True, '', remaining)
