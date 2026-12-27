"""时间服务：AI 与界面共用的"现在几点"。

为什么要单独成模块：

* 模型自己算日期会算错，必须是服务端给一个权威时间字符串；
* 时区由管理员配置，默认北京时间（Asia/Shanghai），换时区不需要动代码；
* 同一次会话里多处引用时间必须一致，所以只有一个入口 ``now()``。

没有 tzdata 的环境退回固定 UTC+8，不让整个接口因为缺时区库而 500。
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional

try:  # pragma: no cover - 取决于运行环境是否装了 tzdata
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
except Exception:  # pragma: no cover
    ZoneInfo = None  # type: ignore[assignment]
    ZoneInfoNotFoundError = Exception  # type: ignore[assignment]


DEFAULT_TIMEZONE = 'Asia/Shanghai'
DEFAULT_FORMAT = 'full'  # full | iso | short

_WEEKDAYS_ZH = ('星期一', '星期二', '星期三', '星期四', '星期五', '星期六', '星期日')

# 少量常用城市的固定偏移，供没有 tzdata 时兜底
_FALLBACK_OFFSETS: dict[str, int] = {
    'Asia/Shanghai': 8,
    'Asia/Hong_Kong': 8,
    'Asia/Taipei': 8,
    'Asia/Tokyo': 9,
    'Asia/Seoul': 9,
    'Asia/Singapore': 8,
    'UTC': 0,
    'Europe/London': 0,
    'Europe/Paris': 1,
    'America/New_York': -5,
    'America/Los_Angeles': -8,
}


class ClockError(ValueError):
    """时区或格式不合法。"""


def validate_timezone(name: str) -> str:
    value = (name or '').strip()
    if not value:
        raise ClockError('时区不能为空')
    if ZoneInfo is not None:
        try:
            ZoneInfo(value)
            return value
        except (ZoneInfoNotFoundError, ValueError):
            if value not in _FALLBACK_OFFSETS:
                raise ClockError(f'未知时区: {value}') from None
            return value
    if value not in _FALLBACK_OFFSETS:
        raise ClockError(f'未知时区: {value}')
    return value


def _tz(name: str):
    if ZoneInfo is not None:
        try:
            return ZoneInfo(name)
        except (ZoneInfoNotFoundError, ValueError):
            pass
    offset = _FALLBACK_OFFSETS.get(name, 8)
    return timezone(timedelta(hours=offset))


@dataclass(frozen=True)
class TimeSettings:
    timezone: str = DEFAULT_TIMEZONE
    format: str = DEFAULT_FORMAT
    # 给 AI 的提示里是否附带"请以此为唯一时间基准"
    instruct_ai: bool = True

    def __post_init__(self) -> None:
        object.__setattr__(self, 'timezone', validate_timezone(self.timezone))
        if self.format not in ('full', 'iso', 'short'):
            raise ClockError('format 只能是 full / iso / short')

    def as_dict(self) -> dict:
        return {
            'timezone': self.timezone,
            'format': self.format,
            'instruct_ai': self.instruct_ai,
            'offset': offset_label(self.timezone),
        }

    @classmethod
    def from_dict(cls, payload: Optional[dict]) -> 'TimeSettings':
        if not payload:
            return cls()
        kwargs = {}
        for name in ('timezone', 'format'):
            if name in payload:
                value = payload[name]
                if not isinstance(value, str):
                    raise ClockError(f'{name} 必须是字符串')
                kwargs[name] = value
        if 'instruct_ai' in payload:
            kwargs['instruct_ai'] = bool(payload['instruct_ai'])
        return cls(**kwargs)


def offset_label(name: str) -> str:
    moment = datetime.now(_tz(name))
    total = int(moment.utcoffset().total_seconds())
    sign = '+' if total >= 0 else '-'
    hours, minutes = divmod(abs(total) // 60, 60)
    return f'UTC{sign}{hours:02d}:{minutes:02d}'


def now(settings: Optional[TimeSettings] = None) -> datetime:
    settings = settings or TimeSettings()
    return datetime.now(_tz(settings.timezone))


def describe(settings: Optional[TimeSettings] = None) -> dict:
    """机器可读 + 人可读 + 给模型的一句话，一次给全。"""

    settings = settings or TimeSettings()
    moment = now(settings)
    weekday = _WEEKDAYS_ZH[moment.weekday()]
    offset = offset_label(settings.timezone)

    if settings.format == 'iso':
        human = moment.isoformat(timespec='seconds')
    elif settings.format == 'short':
        human = moment.strftime('%m-%d %H:%M')
    else:
        human = f'{moment.strftime("%Y-%m-%d %H:%M:%S")} {weekday}'

    sentence = f'当前时间：{human}（{settings.timezone}，{offset}）'
    return {
        'epoch': int(moment.timestamp()),
        'iso': moment.isoformat(timespec='seconds'),
        'human': human,
        'weekday': weekday,
        'timezone': settings.timezone,
        'offset': offset,
        'sentence': sentence,
        'for_ai': (
            f'{sentence}。请以此为唯一时间基准，不要自行推算日期。'
            if settings.instruct_ai
            else sentence
        ),
    }


def timestamp() -> int:
    return int(time.time())
