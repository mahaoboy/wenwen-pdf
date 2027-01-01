"""English versions of the verification and password-reset emails."""
from __future__ import annotations

_FOOTER = "WenWen · Upload documents, ask questions, check the answers"


def _page(title: str, body: str) -> str:
    return f"""
<div style="margin:0;padding:32px 16px;background:#f2f3f5;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;">
  <div style="max-width:460px;margin:0 auto;background:#ffffff;border-radius:16px;padding:40px 36px;text-align:center;border:1px solid #ececec;">
    <div style="width:48px;height:48px;line-height:48px;margin:0 auto 16px;background:#c2402a;color:#ffffff;border-radius:10px;font-size:22px;font-weight:700;">W</div>
    <div style="font-size:15px;color:#1c1e21;font-weight:600;">{title}</div>
    {body}
  </div>
  <p style="max-width:460px;margin:14px auto 0;font-size:12px;color:#b0b4ba;text-align:center;">{_FOOTER}</p>
</div>
"""


def build_subject(code: str) -> str:
    return f"WenWen verification code {code} (valid for 10 minutes)"


def build_text(code: str) -> str:
    return (
        f"Your email verification code: {code}\n"
        "It is valid for 10 minutes.\n\n"
        "If you didn't request this, you can ignore this email.\n"
        f"-- {_FOOTER}"
    )


def build_html(code: str) -> str:
    return _page(
        "WenWen · Email verification",
        f"""<p style="font-size:14px;color:#5b5f66;">Your verification code (valid for 10 minutes):</p>
    <span style="display:inline-block;font-size:34px;font-weight:800;letter-spacing:10px;color:#1c1e21;padding:14px 24px;background:#fafaf7;border:1px solid #ececec;border-radius:12px;">{code}</span>
    <p style="font-size:13px;color:#8a8f98;">If you didn't request this, you can ignore this email.</p>""",
    )


def build_reset_subject() -> str:
    return "WenWen · Password reset link (valid for 15 minutes)"


def build_reset_text(reset_url: str) -> str:
    return (
        "You asked to reset your WenWen password.\n\n"
        f"Open this link to set a new password (valid for 15 minutes):\n{reset_url}\n\n"
        "If you didn't request this, you can ignore this email. Your password will not change.\n"
        f"-- {_FOOTER}"
    )


def build_reset_html(reset_url: str) -> str:
    return _page(
        "WenWen · Password reset",
        f"""<p style="font-size:14px;color:#5b5f66;">Click the button below to set a new password (valid for 15 minutes):</p>
    <a href="{reset_url}" style="display:inline-block;font-size:14px;font-weight:600;color:#ffffff;text-decoration:none;padding:12px 32px;background:#c2402a;border-radius:12px;">Set new password</a>
    <p style="font-size:13px;color:#8a8f98;word-break:break-all;">Or copy this address into your browser:<br/>{reset_url}</p>
    <p style="font-size:12px;color:#8a8f98;">If you didn't request this, your password will not change.</p>""",
    )
