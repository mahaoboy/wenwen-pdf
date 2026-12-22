"""证件状态计算：有效 / 即将到期 / 已过期 / 待确认 / 未知。"""
from __future__ import annotations

from datetime import date

EXPIRING_WINDOW_DAYS = 30
# 提醒档位（距到期天数）。0 表示已过期当天及之后的一次性逾期通知
REMINDER_THRESHOLDS = (30, 14, 7, 0)


def days_until(expiry: date | None, today: date) -> int | None:
    if expiry is None:
        return None
    return (expiry - today).days


def certificate_status(expiry: date | None, confirmed: bool, today: date) -> str:
    """返回：needs_review / valid / expiring / expired。

    未确认的证件一律 needs_review：提取结果可能有误，不能直接当作"有效"。
    """
    if not confirmed or expiry is None:
        return "needs_review"
    d = (expiry - today).days
    if d < 0:
        return "expired"
    if d <= EXPIRING_WINDOW_DAYS:
        return "expiring"
    return "valid"


def due_threshold(expiry: date, today: date) -> int | None:
    """当天应触发的最紧迫档位：已过期→0；否则取已跨入的最小档位（7<14<30）。"""
    d = (expiry - today).days
    if d < 0:
        return 0
    for t in sorted(t for t in REMINDER_THRESHOLDS if t > 0):
        if d <= t:
            return t
    return None
