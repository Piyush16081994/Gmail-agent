from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import List

from dotenv import load_dotenv


@dataclass
class AccountConfig:
    name: str
    email: str
    credentials_file: Path
    token_file: Path
    calendar_id: str
    reminder_minutes: int


@dataclass
class AppConfig:
    accounts: List[AccountConfig]
    invite_lookback_days: int
    calendar_lookahead_days: int
    processed_label_name: str
    timezone: str
    daily_run_time: str
    log_level: str
    log_format: str
    healthcheck_enabled: bool
    healthcheck_host: str
    healthcheck_port: int
    allow_interactive_oauth: bool
    dry_run: bool


def _get_required_env(key: str) -> str:
    value = os.getenv(key)
    if not value:
        raise ValueError(f"Missing required environment variable: {key}")
    return value


def _get_bool_env(key: str, default: bool = False) -> bool:
    value = os.getenv(key)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _resolve_path(value: str, base_dir: Path) -> Path:
    path = Path(value)
    if not path.is_absolute():
        path = (base_dir / path).resolve()
    return path


def _parse_account_names() -> List[str]:
    raw = _get_required_env("ACCOUNT_NAMES")
    names = [name.strip() for name in raw.split(",") if name.strip()]
    if not names:
        raise ValueError("ACCOUNT_NAMES is empty")
    return names


def load_config(env_file: str = ".env") -> AppConfig:
    load_dotenv(env_file)
    base_dir = Path.cwd()

    default_reminder_minutes = int(os.getenv("DEFAULT_REMINDER_MINUTES", "15"))
    account_names = _parse_account_names()

    accounts: List[AccountConfig] = []
    for name in account_names:
        prefix = f"ACCOUNT_{name.upper()}_"
        email = _get_required_env(prefix + "EMAIL")
        credentials_file = _resolve_path(
            _get_required_env(prefix + "CREDENTIALS_FILE"), base_dir
        )
        token_file = _resolve_path(
            os.getenv(prefix + "TOKEN_FILE", f"tokens/{name}_token.json"), base_dir
        )
        calendar_id = os.getenv(prefix + "CALENDAR_ID", "primary")
        reminder_minutes = int(
            os.getenv(prefix + "REMINDER_MINUTES", str(default_reminder_minutes))
        )

        accounts.append(
            AccountConfig(
                name=name,
                email=email,
                credentials_file=credentials_file,
                token_file=token_file,
                calendar_id=calendar_id,
                reminder_minutes=reminder_minutes,
            )
        )

    return AppConfig(
        accounts=accounts,
        invite_lookback_days=int(os.getenv("INVITE_LOOKBACK_DAYS", "7")),
        calendar_lookahead_days=int(os.getenv("CALENDAR_LOOKAHEAD_DAYS", "60")),
        processed_label_name=os.getenv("PROCESSED_LABEL_NAME", "AUTO_PROCESSED_INVITE"),
        timezone=os.getenv("TIMEZONE", "UTC"),
        daily_run_time=os.getenv("DAILY_RUN_TIME", "06:00"),
        log_level=os.getenv("LOG_LEVEL", "INFO"),
        log_format=os.getenv("LOG_FORMAT", "json"),
        healthcheck_enabled=_get_bool_env("HEALTHCHECK_ENABLED", default=True),
        healthcheck_host=os.getenv("HEALTHCHECK_HOST", "0.0.0.0"),
        healthcheck_port=int(os.getenv("HEALTHCHECK_PORT", "8080")),
        allow_interactive_oauth=_get_bool_env("ALLOW_INTERACTIVE_OAUTH", default=False),
        dry_run=_get_bool_env("DRY_RUN", default=False),
    )
