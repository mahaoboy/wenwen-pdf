"""合规提醒邮件模板（英文，面向美国承包商）。纯函数，便于测试。"""
from __future__ import annotations

from datetime import date
from html import escape


def reminder_subject(sub_name: str, doc_label: str, days_left: int) -> str:
    if days_left < 0:
        return f"Action needed: {sub_name} certificate of insurance has expired"
    if days_left == 0:
        return f"Action needed: {sub_name} certificate of insurance expires today"
    return f"Reminder: {sub_name} certificate of insurance expires in {days_left} days"


def reminder_text(sub_name: str, gc_name: str, expiry: date, days_left: int, insurer: str, policy: str) -> str:
    when = (
        f"expired on {expiry:%B %d, %Y}"
        if days_left < 0
        else f"expires on {expiry:%B %d, %Y}"
    )
    detail = ""
    if insurer or policy:
        detail = f"\nInsurer: {insurer or 'n/a'}\nPolicy number: {policy or 'n/a'}\n"
    return (
        f"Hello {sub_name},\n\n"
        f"The certificate of insurance on file with {gc_name} {when}.{detail}\n"
        "Please send your renewed certificate as soon as it is available so your work "
        "is not interrupted.\n\n"
        "This is an automated reminder. If you have already sent the renewal, thank you, "
        "and please disregard this message.\n"
    )


def reminder_html(sub_name: str, gc_name: str, expiry: date, days_left: int, insurer: str, policy: str) -> str:
    when = (
        f"expired on <strong>{expiry:%B %d, %Y}</strong>"
        if days_left < 0
        else f"expires on <strong>{expiry:%B %d, %Y}</strong>"
    )
    rows = ""
    if insurer or policy:
        rows = (
            f"<p>Insurer: {escape(insurer or 'n/a')}<br>"
            f"Policy number: {escape(policy or 'n/a')}</p>"
        )
    return (
        f"<p>Hello {escape(sub_name)},</p>"
        f"<p>The certificate of insurance on file with {escape(gc_name)} {when}.</p>{rows}"
        "<p>Please send your renewed certificate as soon as it is available so your work is not interrupted.</p>"
        "<p style='color:#666;font-size:12px'>This is an automated reminder. If you have already sent the "
        "renewal, thank you, and please disregard this message.</p>"
    )


def gc_copy_subject(sub_name: str, days_left: int) -> str:
    state = "has expired" if days_left < 0 else f"expires in {max(days_left, 0)} days"
    return f"[Copy] Reminder sent to {sub_name}: certificate {state}"


def gc_copy_text(sub_name: str, sub_email: str, expiry: date, days_left: int) -> str:
    return (
        f"A reminder was sent to {sub_name} ({sub_email}).\n"
        f"Certificate expiry date: {expiry:%B %d, %Y} ({days_left} days from today).\n"
    )
