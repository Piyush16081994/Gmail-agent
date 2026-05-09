from __future__ import annotations

import logging
from typing import Dict

from googleapiclient.errors import HttpError

from .auth import build_services
from .config import AppConfig, AccountConfig
from .calendar_sync import sync_calendar_and_accept_invites
from .gmail_processor import process_invite_messages


LOGGER = logging.getLogger(__name__)


def _run_for_account(config: AppConfig, account: AccountConfig) -> Dict[str, Dict[str, int]]:
    gmail_service, calendar_service = build_services(
        account, allow_interactive_oauth=config.allow_interactive_oauth
    )

    gmail_stats = process_invite_messages(
        gmail_service=gmail_service,
        account=account,
        lookback_days=config.invite_lookback_days,
        label_name=config.processed_label_name,
        dry_run=config.dry_run,
    )

    calendar_stats = sync_calendar_and_accept_invites(
        calendar_service=calendar_service,
        account=account,
        lookback_days=config.invite_lookback_days,
        lookahead_days=config.calendar_lookahead_days,
        dry_run=config.dry_run,
    )

    return {"gmail": gmail_stats, "calendar": calendar_stats}


def run_once(config: AppConfig) -> Dict[str, Dict[str, Dict[str, int]]]:
    all_stats: Dict[str, Dict[str, Dict[str, int]]] = {}

    for account in config.accounts:
        LOGGER.info("Processing account: %s (%s)", account.name, account.email)
        try:
            stats = _run_for_account(config, account)
            all_stats[account.name] = stats
            LOGGER.info(
                "Completed account %s | gmail=%s | calendar=%s",
                account.name,
                stats["gmail"],
                stats["calendar"],
            )
        except HttpError:
            LOGGER.exception("Google API error while processing account %s", account.name)
            all_stats[account.name] = {"error": {"google_api_error": 1}}
        except Exception:
            LOGGER.exception("Unexpected error while processing account %s", account.name)
            all_stats[account.name] = {"error": {"unexpected_error": 1}}

    return all_stats
