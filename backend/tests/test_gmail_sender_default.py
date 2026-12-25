"""Gmail 发件人默认值：不依赖 profile 接口（仅 gmail.send 权限即可发信）。"""
from app.core.config import Settings
from app.services import gmail_sender


def test_default_sender_is_hardcoded():
    assert Settings().gmail_from == "mahaoboy@gmail.com"


def test_sender_email_uses_config_without_network(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("profile API must not be called")

    monkeypatch.setattr(gmail_sender.urllib.request, "urlopen", boom)
    s = Settings(gmail_from="mahaoboy@gmail.com")
    assert gmail_sender.sender_email(s) == "mahaoboy@gmail.com"


def test_sender_can_be_overridden_by_config():
    assert gmail_sender.sender_email(Settings(gmail_from="ops@example.com")) == "ops@example.com"
