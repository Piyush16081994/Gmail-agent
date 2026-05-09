from __future__ import annotations

from pathlib import Path
from typing import Tuple

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import Resource, build

from .config import AccountConfig

SCOPES = [
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/calendar",
]


def _save_credentials(path: Path, creds: Credentials) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(creds.to_json(), encoding="utf-8")


def _load_existing_credentials(path: Path) -> Credentials | None:
    if not path.exists():
        return None
    return Credentials.from_authorized_user_file(str(path), SCOPES)


def get_account_credentials(
    account: AccountConfig, allow_interactive_oauth: bool
) -> Credentials:
    creds = _load_existing_credentials(account.token_file)

    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        _save_credentials(account.token_file, creds)

    if creds and creds.valid:
        return creds

    if not allow_interactive_oauth:
        raise RuntimeError(
            "OAuth token is missing or invalid for account "
            f"{account.name}. Enable ALLOW_INTERACTIVE_OAUTH=true for first-time setup."
        )

    if not account.credentials_file.exists():
        raise FileNotFoundError(
            f"OAuth client file not found for account {account.name}: "
            f"{account.credentials_file}"
        )

    flow = InstalledAppFlow.from_client_secrets_file(
        str(account.credentials_file), SCOPES
    )
    creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
    _save_credentials(account.token_file, creds)
    return creds


def build_services(
    account: AccountConfig, allow_interactive_oauth: bool
) -> Tuple[Resource, Resource]:
    creds = get_account_credentials(account, allow_interactive_oauth)
    gmail_service = build("gmail", "v1", credentials=creds, cache_discovery=False)
    calendar_service = build("calendar", "v3", credentials=creds, cache_discovery=False)
    return gmail_service, calendar_service


def bootstrap_oauth(account: AccountConfig) -> None:
    get_account_credentials(account, allow_interactive_oauth=True)
