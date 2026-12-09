"""SMTP transport configuration: explicit modes, legacy flags, production guard."""
from __future__ import annotations

import pytest

from gti import cs_config

SMTP_KEYS = [
    "CS_ENV", "CS_APP_ENV", "CS_SECRET_KEY", "CS_PUBLIC_BASE_URL", "CS_COOKIE_SECURE",
    "CS_SMTP_MODE", "CS_SMTP_TLS", "CS_SMTP_SSL", "CS_SMTP_HOST", "CS_SMTP_PORT",
    "CS_SMTP_FROM", "CS_SMTP_USER", "CS_SMTP_PASSWORD",
]


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for key in SMTP_KEYS:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("CS_ENV", "development")
    yield


def _prod(monkeypatch):
    monkeypatch.setenv("CS_ENV", "production")
    monkeypatch.setenv("CS_SECRET_KEY", "x" * 48)
    monkeypatch.setenv("CS_PUBLIC_BASE_URL", "https://portal.example.com")
    monkeypatch.setenv("CS_COOKIE_SECURE", "true")
    monkeypatch.setenv("CS_SMTP_HOST", "smtp.example.com")
    monkeypatch.setenv("CS_SMTP_FROM", "noreply@example.com")


def test_mode_starttls_explicit(monkeypatch):
    monkeypatch.setenv("CS_SMTP_MODE", "starttls")
    assert cs_config.settings()["smtp_mode"] == "starttls"


def test_mode_ssl_explicit(monkeypatch):
    monkeypatch.setenv("CS_SMTP_MODE", "ssl")
    assert cs_config.settings()["smtp_mode"] == "ssl"


def test_legacy_tls_starttls_is_not_boolean_false(monkeypatch):
    monkeypatch.setenv("CS_SMTP_TLS", "starttls")
    assert cs_config.settings()["smtp_mode"] == "starttls"


def test_legacy_true_means_starttls(monkeypatch):
    monkeypatch.setenv("CS_SMTP_TLS", "true")
    assert cs_config.settings()["smtp_mode"] == "starttls"


def test_legacy_ssl(monkeypatch):
    monkeypatch.setenv("CS_SMTP_SSL", "1")
    assert cs_config.settings()["smtp_mode"] == "ssl"


def test_explicit_mode_wins_over_legacy(monkeypatch):
    monkeypatch.setenv("CS_SMTP_MODE", "ssl")
    monkeypatch.setenv("CS_SMTP_TLS", "true")
    assert cs_config.settings()["smtp_mode"] == "ssl"


def test_invalid_mode_is_an_error(monkeypatch):
    monkeypatch.setenv("CS_SMTP_MODE", "plaintext-ish")
    with pytest.raises(RuntimeError):
        cs_config.settings()


def test_conflicting_legacy_flags_are_an_error(monkeypatch):
    monkeypatch.setenv("CS_SMTP_TLS", "true")
    monkeypatch.setenv("CS_SMTP_SSL", "true")
    with pytest.raises(RuntimeError):
        cs_config.settings()


def test_production_rejects_plaintext(monkeypatch):
    _prod(monkeypatch)
    with pytest.raises(RuntimeError) as exc:
        cs_config.settings()
    assert "CS_SMTP" in str(exc.value) or "smtp" in str(exc.value).lower()


def test_production_accepts_starttls(monkeypatch):
    _prod(monkeypatch)
    monkeypatch.setenv("CS_SMTP_TLS", "starttls")
    assert cs_config.settings()["smtp_mode"] == "starttls"
