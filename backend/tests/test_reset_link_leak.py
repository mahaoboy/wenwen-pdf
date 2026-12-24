"""回归测试：忘记密码接口不得把重置链接回显给页面（否则任何人都能重置他人密码）。"""
from tests.helpers import new_email, register_pending, solve_captcha


def _forgot(client, email: str):
    cid, code = solve_captcha(client)
    return client.post(
        "/api/auth/forgot-password",
        json={"email": email, "captcha_id": cid, "captcha_code": code},
    )


def test_forgot_password_never_returns_reset_link_by_default(client, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr("app.api.routes.auth.send_password_reset_email", lambda *a, **k: False)
    email = new_email()
    register_pending(client, email)
    assert get_settings().password_reset_dev_echo is False
    r = _forgot(client, email)
    assert r.status_code == 200
    assert r.json()["dev_reset_url"] is None
    assert "reset?token=" not in r.text


def test_forgot_password_unknown_email_is_indistinguishable(client):
    r = _forgot(client, new_email())
    assert r.status_code == 200
    assert r.json()["dev_reset_url"] is None


def test_forgot_password_echo_only_when_explicitly_enabled_and_unsent(client, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr("app.api.routes.auth.send_password_reset_email", lambda *a, **k: False)
    monkeypatch.setattr(get_settings(), "password_reset_dev_echo", True, raising=False)
    email = new_email()
    register_pending(client, email)
    body = _forgot(client, email).json()
    assert body["dev_reset_url"] and "/reset?token=" in body["dev_reset_url"]


def test_forgot_password_sent_mail_never_echoes_link(client, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr("app.api.routes.auth.send_password_reset_email", lambda *a, **k: True)
    monkeypatch.setattr(get_settings(), "password_reset_dev_echo", True, raising=False)
    email = new_email()
    register_pending(client, email)
    assert _forgot(client, email).json()["dev_reset_url"] is None
