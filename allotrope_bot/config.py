"""Configuration loading for the Allotrope Gomo6 bot."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping


class ConfigError(ValueError):
    """Raised when the bot configuration is missing or invalid."""


def load_env_file(path: str | os.PathLike[str]) -> None:
    """Load simple KEY=VALUE lines into os.environ without overriding.

    Supports comments, blank lines, optional ``export `` prefix and single or
    double quoted values. Secrets are never logged.
    """

    env_path = Path(path)
    if not env_path.is_file():
        raise ConfigError(f"env file not found: {env_path}")
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        if key and key not in os.environ:
            os.environ[key] = value


def _env_int(
    env: Mapping[str, str], name: str, default: int, minimum: int, maximum: int
) -> int:
    raw = env.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        value = int(raw.strip())
    except ValueError as exc:
        raise ConfigError(f"{name} must be an integer") from exc
    if not minimum <= value <= maximum:
        raise ConfigError(f"{name} must be in {minimum}..{maximum}")
    return value


def _env_float(
    env: Mapping[str, str], name: str, default: float, minimum: float
) -> float:
    raw = env.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        value = float(raw.strip().replace(",", "."))
    except ValueError as exc:
        raise ConfigError(f"{name} must be a number") from exc
    if value < minimum:
        raise ConfigError(f"{name} must be >= {minimum}")
    return value


def _env_bool(env: Mapping[str, str], name: str, default: bool) -> bool:
    raw = env.get(name)
    if raw is None or raw.strip() == "":
        return default
    lowered = raw.strip().lower()
    if lowered in ("1", "true", "yes", "on"):
        return True
    if lowered in ("0", "false", "no", "off"):
        return False
    raise ConfigError(f"{name} must be a boolean (1/0, true/false)")


@dataclass(frozen=True)
class Config:
    gomo6_token: str
    allotrope_api_token: str
    allotrope_api_url: str = "http://127.0.0.1:8088/api/v1"
    gomo6_api_base: str = "https://gomo6.wtf"
    docs_base_url: str = "https://elcrazycol.github.io/Allotrope/"
    trial_days: int = 3
    trial_quota_gb: float = 10.0
    trial_max_devices: int = 2
    poll_timeout: int = 25
    max_workers: int = 8
    allotrope_timeout: float = 45.0
    set_profile: bool = True
    log_level: str = "INFO"

    @property
    def trial_quota_bytes(self) -> int | None:
        """Return trial quota in bytes; 0 or negative means unlimited."""
        if self.trial_quota_gb <= 0:
            return None
        return int(round(self.trial_quota_gb * 1024**3))

    @property
    def docs_url(self) -> str:
        return self.docs_base_url.rstrip("/") + "/"

    def docs_page(self, page: str) -> str:
        return self.docs_url + page.lstrip("/")

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "Config":
        env = os.environ if env is None else env
        token = (env.get("GOMO6_BOT_TOKEN") or "").strip()
        if not token:
            raise ConfigError("GOMO6_BOT_TOKEN is required")
        if not token.startswith("gomo6_bot_"):
            raise ConfigError("GOMO6_BOT_TOKEN must start with gomo6_bot_")
        api_token = (env.get("ALLOTROPE_API_TOKEN") or "").strip()
        if not api_token:
            raise ConfigError("ALLOTROPE_API_TOKEN is required")
        api_url = (env.get("ALLOTROPE_API_URL") or "http://127.0.0.1:8088/api/v1").strip()
        if not api_url.startswith(("http://", "https://")):
            raise ConfigError("ALLOTROPE_API_URL must start with http:// or https://")
        gomo_base = (env.get("GOMO6_API_BASE") or "https://gomo6.wtf").strip()
        if not gomo_base.startswith(("http://", "https://")):
            raise ConfigError("GOMO6_API_BASE must start with http:// or https://")
        docs_base = (
            env.get("DOCS_BASE_URL") or "https://elcrazycol.github.io/Allotrope/"
        ).strip()
        if not docs_base.startswith(("http://", "https://")):
            raise ConfigError("DOCS_BASE_URL must start with http:// or https://")
        log_level = (env.get("BOT_LOG_LEVEL") or "INFO").strip().upper()
        if log_level not in ("DEBUG", "INFO", "WARNING", "ERROR"):
            raise ConfigError("BOT_LOG_LEVEL must be DEBUG, INFO, WARNING or ERROR")

        return cls(
            gomo6_token=token,
            allotrope_api_token=api_token,
            allotrope_api_url=api_url.rstrip("/"),
            gomo6_api_base=gomo_base.rstrip("/"),
            docs_base_url=docs_base.rstrip("/") + "/",
            trial_days=_env_int(env, "TRIAL_DAYS", 3, 1, 3650),
            trial_quota_gb=_env_float(env, "TRIAL_QUOTA_GB", 10.0, 0.0),
            trial_max_devices=_env_int(env, "TRIAL_MAX_DEVICES", 2, 1, 1000),
            poll_timeout=_env_int(env, "BOT_POLL_TIMEOUT", 25, 5, 50),
            max_workers=_env_int(env, "BOT_MAX_WORKERS", 8, 1, 32),
            allotrope_timeout=_env_float(env, "ALLOTROPE_TIMEOUT", 45.0, 5.0),
            set_profile=_env_bool(env, "BOT_SET_PROFILE", True),
            log_level=log_level,
        )
