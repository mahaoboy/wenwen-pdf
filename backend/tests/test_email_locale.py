"""邮件按用户语言发送。"""
from app.services import email_sender
from tests.helpers import new_email, solve_captcha


def _register(client, monkeypatch, headers) -> list[str]:
    subjects: list[str] = []

    def fake(to, subject, text, html):
        subjects.append(subject)
        return True

    monkeypatch.setattr(email_sender, "_send_via_channels", fake)
    cid, code = solve_captcha(client)
    r = client.post(
        "/api/auth/register",
        json={"email": new_email(), "password": "pass1234", "captcha_id": cid, "captcha_code": code},
        headers=headers,
    )
    assert r.status_code in (200, 201), r.text
    return subjects


def test_english_browser_gets_english_mail(client, monkeypatch):
    assert "verification code" in _register(client, monkeypatch, {"Accept-Language": "en-US"})[0]


def test_chinese_browser_gets_chinese_mail(client, monkeypatch):
    assert "验证码" in _register(client, monkeypatch, {"Accept-Language": "zh-CN"})[0]


def test_cookie_overrides_browser_language(client, monkeypatch):
    headers = {"Accept-Language": "zh-CN", "Cookie": "locale=en"}
    assert "verification code" in _register(client, monkeypatch, headers)[0]
