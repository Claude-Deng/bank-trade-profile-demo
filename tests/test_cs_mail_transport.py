"""Mail transport: STARTTLS is used, SSL uses SMTP_SSL, no cleartext fallback."""
from __future__ import annotations

import pytest

from gti import cs_mail


def _settings(mode, production=False):
    return {
        "production": production, "smtp_host": "smtp.example.com", "smtp_port": 587,
        "smtp_user": "", "smtp_password": "", "smtp_from": "noreply@example.com",
        "smtp_mode": mode,
    }


def test_starttls_calls_starttls(monkeypatch):
    calls = {"starttls": 0, "send": 0}

    class FakeSMTP:
        def __init__(self, host, port, timeout=15): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def ehlo(self): pass
        def starttls(self, context=None): calls["starttls"] += 1
        def login(self, u, p): pass
        def send_message(self, msg): calls["send"] += 1

    monkeypatch.setattr(cs_mail.cs_config, "settings", lambda: _settings("starttls"))
    monkeypatch.setattr(cs_mail.smtplib, "SMTP", FakeSMTP)
    cs_mail.send_email("a@example.com", "s", "t")
    assert calls == {"starttls": 1, "send": 1}


def test_ssl_uses_smtp_ssl(monkeypatch):
    used = {"ssl": 0}

    class FakeSSL:
        def __init__(self, host, port, timeout=15, context=None): used["ssl"] += 1
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def login(self, u, p): pass
        def send_message(self, msg): pass

    monkeypatch.setattr(cs_mail.cs_config, "settings", lambda: _settings("ssl"))
    monkeypatch.setattr(cs_mail.smtplib, "SMTP_SSL", FakeSSL)
    cs_mail.send_email("a@example.com", "s", "t")
    assert used["ssl"] == 1


def test_production_plaintext_is_refused(monkeypatch):
    monkeypatch.setattr(cs_mail.cs_config, "settings", lambda: _settings("none", production=True))
    with pytest.raises(cs_mail.MailDeliveryError):
        cs_mail.send_email("a@example.com", "s", "t")


def test_missing_smtp_is_explicit(monkeypatch):
    s = _settings("starttls")
    s["smtp_host"] = ""
    monkeypatch.setattr(cs_mail.cs_config, "settings", lambda: s)
    with pytest.raises(cs_mail.MailNotConfigured):
        cs_mail.send_email("a@example.com", "s", "t")
