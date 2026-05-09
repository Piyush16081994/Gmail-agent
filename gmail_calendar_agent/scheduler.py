from __future__ import annotations

import logging
import time
from datetime import datetime, timedelta
from typing import Dict
from zoneinfo import ZoneInfo

from .config import AppConfig
from .healthcheck import HealthState
from .runner import run_once

LOGGER = logging.getLogger(__name__)


def _next_run_datetime(now: datetime, run_time_hhmm: str) -> datetime:
    hour, minute = [int(part) for part in run_time_hhmm.split(":", 1)]
    target = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if target <= now:
        target = target + timedelta(days=1)
    return target


def _run_succeeded(results: Dict[str, Dict[str, Dict[str, int]]]) -> bool:
    return all("error" not in stats for stats in results.values())


def _run_cycle(
    config: AppConfig, health_state: HealthState | None = None
) -> Dict[str, Dict[str, Dict[str, int]]]:
    if health_state:
        health_state.mark_run_start()
    results = run_once(config)
    if health_state:
        health_state.mark_run_complete(success=_run_succeeded(results), stats=results)
    return results


def run_daily(
    config: AppConfig,
    run_immediately: bool = True,
    health_state: HealthState | None = None,
) -> None:
    tz = ZoneInfo(config.timezone)

    if run_immediately:
        LOGGER.info("Running first cycle immediately")
        _run_cycle(config, health_state=health_state)

    while True:
        now = datetime.now(tz)
        next_run = _next_run_datetime(now, config.daily_run_time)
        sleep_seconds = max(1, int((next_run - now).total_seconds()))

        LOGGER.info(
            "Next run scheduled at %s (%s). Sleeping %s seconds.",
            next_run.isoformat(),
            config.timezone,
            sleep_seconds,
        )

        time.sleep(sleep_seconds)
        _run_cycle(config, health_state=health_state)
