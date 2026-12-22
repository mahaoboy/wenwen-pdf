"""进程内提醒调度：后台守护线程定期扫描到期证件。

多进程/多副本部署请把 COMPLIANCE_SCHEDULER_ENABLED 设为 false，
改用 cron 调用 `python scripts/run_reminders.py`（ReminderLog 保证同档位不重发，两者并存也不会重复）。
"""
from __future__ import annotations

import logging
import threading
from collections.abc import Callable

from app.core.config import get_settings

logger = logging.getLogger(__name__)

FIRST_RUN_DELAY_SECONDS = 60


def _scan_once() -> None:
    from app.db.session import SessionLocal
    from app.services.compliance.reminders import run_reminders

    db = SessionLocal()
    try:
        result = run_reminders(db)
        if result["sent"] or result["failed"] or result["skipped_no_email"]:
            logger.info("合规提醒扫描：%s", result)
    except Exception:
        logger.exception("合规提醒扫描失败")
    finally:
        db.close()


def start_scheduler() -> Callable[[], None]:
    """启动后台线程，返回停止函数；配置关闭时返回空操作。"""
    settings = get_settings()
    if not settings.compliance_scheduler_enabled:
        return lambda: None

    stop = threading.Event()
    interval = max(settings.compliance_scheduler_interval_minutes, 1) * 60

    def loop() -> None:
        if stop.wait(FIRST_RUN_DELAY_SECONDS):
            return
        while True:
            _scan_once()
            if stop.wait(interval):
                return

    t = threading.Thread(target=loop, name="compliance-scheduler", daemon=True)
    t.start()
    return stop.set
