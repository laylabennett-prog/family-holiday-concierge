"""Offline unit tests for Secret Manager and environment secret loading."""

import io
from pathlib import Path
from types import SimpleNamespace

import pytest

from holiday_concierge.agent import build_runner
from holiday_concierge.observability.logging import configure_json_logging
from holiday_concierge.secrets import (
    SecretNotConfiguredError,
    ensure_gemini_api_key,
    load_secret,
)


class _FakeSecretClient:
    """Minimal fake Google Cloud Secret Manager client for unit tests."""

    def __init__(self, secret_value: str) -> None:
        self._value = secret_value
        self.requested_names: list[str] = []

    def access_secret_version(self, request: dict[str, str]) -> SimpleNamespace:
        self.requested_names.append(request["name"])
        return SimpleNamespace(
            payload=SimpleNamespace(data=self._value.encode("utf-8"))
        )


def test_load_secret_from_local_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("USE_SECRET_MANAGER", "false")
    monkeypatch.setenv("GEMINI_API_KEY", "synthetic-local-key-value")

    log_stream = io.StringIO()
    configure_json_logging(level="INFO", stream=log_stream)

    value = load_secret("gemini-api-key", "GEMINI_API_KEY")
    assert value == "synthetic-local-key-value"
    assert "synthetic-local-key-value" not in log_stream.getvalue()


def test_load_secret_from_injected_secret_manager_client(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("USE_SECRET_MANAGER", "true")
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "your-sandbox-project-id")
    fake_client = _FakeSecretClient("synthetic-sm-secret-value")

    log_stream = io.StringIO()
    configure_json_logging(level="INFO", stream=log_stream)

    value = ensure_gemini_api_key(secret_client=fake_client)
    assert value == "synthetic-sm-secret-value"
    assert fake_client.requested_names == [
        "projects/your-sandbox-project-id/secrets/gemini-api-key/versions/latest"
    ]
    assert "synthetic-sm-secret-value" not in log_stream.getvalue()


def test_secret_not_configured_errors_never_leak_values(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("USE_SECRET_MANAGER", "false")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    with pytest.raises(SecretNotConfiguredError):
        load_secret("gemini-api-key", "GEMINI_API_KEY")

    monkeypatch.setenv("USE_SECRET_MANAGER", "true")
    monkeypatch.delenv("GOOGLE_CLOUD_PROJECT", raising=False)
    monkeypatch.delenv("GCP_PROJECT", raising=False)

    with pytest.raises(SecretNotConfiguredError):
        load_secret("gemini-api-key", "GEMINI_API_KEY")


def test_build_runner_loads_secret_manager_when_enabled(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("USE_SECRET_MANAGER", "true")
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "your-sandbox-project-id")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    fake_client = _FakeSecretClient("synthetic-runner-secret")
    runner = build_runner(
        db_path=str(tmp_path / "runner_sessions.db"),
        secret_client=fake_client,
    )
    assert runner is not None
    assert len(fake_client.requested_names) == 1
