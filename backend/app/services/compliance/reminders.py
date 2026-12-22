"""到期提醒：每个证件每个档位（30/14/7 天、已过期）只发一次，只提醒已确认的证件。"""
from __future__ import annotations

import logging
from datetime import date

from sqlalchemy.orm import Session

from app.db import Certificate, ReminderLog, Subcontractor, User
from app.services.compliance.emails import (
    gc_copy_subject,
    gc_copy_text,
    reminder_html,
    reminder_subject,
    reminder_text,
)
from app.services.compliance.status import due_threshold

logger = logging.getLogger(__name__)


def _send(to: str, subject: str, text: str, html: str) -> bool:
    # 延迟导入：测试里 monkeypatch 此函数即可，不触碰真实邮件通道
    from app.services.email_sender import _send_via_channels

    return _send_via_channels(to, subject, text, html)


def run_reminders(db: Session, today: date | None = None, user_id: int | None = None) -> dict:
    """扫描已确认证件并发送到期提醒。返回 {"checked", "sent", "skipped_no_email", "failed"}。

    - 发送成功才写 ReminderLog（失败下次扫描会重试）
    - 同一到期日 + 同一档位只发一次；续期改了到期日后重新进入节奏
    - 分包商没有联系邮箱时跳过，并计入 skipped_no_email 供界面提示
    """
    today = today or date.today()
    q = db.query(Certificate).filter(Certificate.confirmed.is_(True), Certificate.expiry_date.isnot(None))
    if user_id is not None:
        q = q.filter(Certificate.user_id == user_id)

    result = {"checked": 0, "sent": 0, "skipped_no_email": 0, "failed": 0}
    for cert in q.all():
        result["checked"] += 1
        threshold = due_threshold(cert.expiry_date, today)
        if threshold is None:
            continue
        already = (
            db.query(ReminderLog)
            .filter(
                ReminderLog.certificate_id == cert.id,
                ReminderLog.threshold_days == threshold,
                ReminderLog.expiry_date == cert.expiry_date,
            )
            .first()
        )
        if already:
            continue
        sub = db.get(Subcontractor, cert.subcontractor_id)
        gc = db.get(User, cert.user_id)
        if sub is None or gc is None:
            continue
        if not sub.contact_email:
            result["skipped_no_email"] += 1
            continue

        days_left = (cert.expiry_date - today).days
        gc_name = gc.email
        ok = _send(
            sub.contact_email,
            reminder_subject(sub.name, cert.coverage_type, days_left),
            reminder_text(sub.name, gc_name, cert.expiry_date, days_left, cert.insurer, cert.policy_number),
            reminder_html(sub.name, gc_name, cert.expiry_date, days_left, cert.insurer, cert.policy_number),
        )
        if not ok:
            result["failed"] += 1
            continue
        db.add(
            ReminderLog(
                certificate_id=cert.id,
                threshold_days=threshold,
                expiry_date=cert.expiry_date,
                to_email=sub.contact_email,
            )
        )
        db.commit()
        result["sent"] += 1
        # 给总包商留一份抄送通知（失败不影响主流程）
        try:
            copy_text = gc_copy_text(sub.name, sub.contact_email, cert.expiry_date, days_left)
            _send(gc.email, gc_copy_subject(sub.name, days_left), copy_text, f"<pre>{copy_text}</pre>")
        except Exception:
            logger.exception("抄送总包商失败 cert_id=%s", cert.id)
    return result
