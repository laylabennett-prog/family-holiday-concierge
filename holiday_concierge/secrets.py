"""Secure secret loading via Google Cloud Secret Manager or local environment (Stage 5).

Never logs, prints, or includes raw secret values in exception messages.
"""

import os
from typing import Any, Mapping, Optional

from .observability.logging import get_logger

DEFAULT_GEMINI_SECRET_NAME: str = "gemini-api-key"

_logger = get_logger("holiday_concierge.secrets")


class SecretNotConfiguredError(RuntimeError):
    """Raised when a required secret is missing or cannot be loaded safely."""


def _is_truthy(value: Any) -> bool:
    """Interpret string or boolean flags safely."""
    if isinstance(value, bool):
        return value
    return str(value or "").strip().lower() in ("true", "1", "yes", "on")


def _get_setting(
    key: str,
    settings: Optional[Mapping[str, Any]],
    default: str = "",
) -> str:
    """Read a setting from an explicit mapping first, then ``os.getenv``."""
    if settings is not None and key in settings and settings[key] is not None:
        return str(settings[key]).strip()
    return os.getenv(key, default).strip()


def load_secret(
    secret_name: str,
    env_var: str,
    settings: Optional[Mapping[str, Any]] = None,
    version: str = "latest",
    secret_client: Optional[Any] = None,
) -> str:
    """Load a secret from Google Cloud Secret Manager or fall back to an env var.

    When ``USE_SECRET_MANAGER=true``, fetches
    ``projects/{project_id}/secrets/{secret_name}/versions/{version}`` using
    ``google-cloud-secret-manager`` (or an injected ``secret_client`` in tests).
    When ``USE_SECRET_MANAGER`` is false/unset, reads ``env_var`` from
    ``settings`` or the process environment for local development.

    Args:
        secret_name: Secret Manager secret ID (for example ``"gemini-api-key"``).
        env_var: Local fallback environment variable name (for example
            ``"GEMINI_API_KEY"``).
        settings: Optional settings mapping overriding ``os.environ`` lookups.
        version: Secret Manager version alias or number. Defaults to ``"latest"``.
        secret_client: Optional pre-built Secret Manager client (used for testing).

    Returns:
        str: Trimmed secret value.

    Raises:
        SecretNotConfiguredError: If the secret is missing or cannot be accessed.
    """
    use_secret_manager = _is_truthy(
        settings.get("USE_SECRET_MANAGER")
        if settings is not None and "USE_SECRET_MANAGER" in settings
        else os.getenv("USE_SECRET_MANAGER", "false")
    )

    if use_secret_manager:
        project_id = _get_setting("GOOGLE_CLOUD_PROJECT", settings) or _get_setting(
            "GCP_PROJECT", settings
        )
        if not project_id:
            raise SecretNotConfiguredError(
                "GOOGLE_CLOUD_PROJECT must be set when USE_SECRET_MANAGER=true."
            )

        client = secret_client
        if client is None:
            try:
                from google.cloud import secretmanager

                client = secretmanager.SecretManagerServiceClient()
            except Exception as exc:
                raise SecretNotConfiguredError(
                    f"Unable to initialise Google Cloud Secret Manager client for secret '{secret_name}'."
                ) from exc

        resource_name = (
            f"projects/{project_id}/secrets/{secret_name}/versions/{version}"
        )
        try:
            response = client.access_secret_version(request={"name": resource_name})
            raw_bytes = response.payload.data
            secret_value = (
                raw_bytes.decode("utf-8")
                if isinstance(raw_bytes, (bytes, bytearray))
                else str(raw_bytes)
            ).strip()
        except Exception as exc:
            raise SecretNotConfiguredError(
                f"Failed to access secret '{secret_name}' (version '{version}') from Secret Manager."
            ) from exc

        if not secret_value:
            raise SecretNotConfiguredError(
                f"Secret '{secret_name}' (version '{version}') in Secret Manager is empty."
            )

        _logger.info(
            "Loaded runtime secret from Secret Manager",
            extra={"secret_name": secret_name, "source": "secret_manager"},
        )
        return secret_value

    env_value = _get_setting(env_var, settings)
    if not env_value:
        raise SecretNotConfiguredError(
            f"Required secret '{secret_name}' is not configured in environment variable '{env_var}'."
        )

    _logger.info(
        "Loaded runtime secret from environment",
        extra={"secret_name": secret_name, "source": "env"},
    )
    return env_value


def ensure_gemini_api_key(
    settings: Optional[Mapping[str, Any]] = None,
    secret_client: Optional[Any] = None,
) -> str:
    """Resolve ``GEMINI_API_KEY`` via Secret Manager or env and export it to ``os.environ``.

    Args:
        settings: Optional settings mapping overriding ``os.environ`` lookups.
        secret_client: Optional injected Secret Manager client for unit tests.

    Returns:
        str: Loaded Gemini API key string (never logged or printed).

    Raises:
        SecretNotConfiguredError: If the Gemini API key is not configured.
    """
    secret_name = (
        _get_setting("GEMINI_API_KEY_SECRET_NAME", settings)
        or DEFAULT_GEMINI_SECRET_NAME
    )
    api_key = load_secret(
        secret_name=secret_name,
        env_var="GEMINI_API_KEY",
        settings=settings,
        secret_client=secret_client,
    )
    os.environ["GEMINI_API_KEY"] = api_key
    return api_key
