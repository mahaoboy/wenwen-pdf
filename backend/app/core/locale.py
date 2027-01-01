"""邮件语言判断（不查 IP）：locale cookie → Accept-Language 首选项为 zh-* → 英文。"""
from __future__ import annotations

from fastapi import Request

SUPPORTED_LOCALES = ("zh", "en")
LOCALE_COOKIE = "locale"


def request_locale(request: Request) -> str:
    cookie = request.cookies.get(LOCALE_COOKIE)
    if cookie in SUPPORTED_LOCALES:
        return cookie
    primary = (request.headers.get("accept-language") or "").split(",")[0].strip().lower()
    return "zh" if primary.startswith("zh") else "en"
