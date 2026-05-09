from __future__ import annotations

import argparse
import json
import logging
import sys

from .auth import bootstrap_oauth
from .config import load_config
from .healthcheck import HealthState, start_healthcheck_server
from .logging_utils import configure_logging
from .runner import run_once
from .scheduler import run_daily


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Multi-account Gmail and Google Calendar invite automation agent"
    )
    parser.add_argument(
        "--env-file",
        default=".env",
        help="Path to the .env file (default: .env)",
    )
    parser.add_argument(
        "--command",
        choices=["bootstrap-oauth", "run-once", "run-daily"],
        default="run-once",
        help="Execution command",
    )
    parser.add_argument(
        "--run-immediately",
        action="store_true",
        help="When used with run-daily, execute one cycle immediately before scheduling",
    )
    return parser


def _run_succeeded(results: dict) -> bool:
    return all("error" not in stats for stats in results.values())


def main() -> int:
    args = _build_parser().parse_args()
    config = load_config(args.env_file)
    configure_logging(config.log_level, config.log_format)

    health_state: HealthState | None = None
    if config.healthcheck_enabled:
        health_state = HealthState()
        try:
            start_healthcheck_server(
                host=config.healthcheck_host,
                port=config.healthcheck_port,
                state=health_state,
            )
        except OSError:
            logging.exception(
                "Failed to start healthcheck server on %s:%s",
                config.healthcheck_host,
                config.healthcheck_port,
            )
            health_state = None

    if args.command == "bootstrap-oauth":
        for account in config.accounts:
            logging.info("Bootstrapping OAuth for account %s", account.name)
            bootstrap_oauth(account)
        logging.info("OAuth bootstrap completed for all configured accounts")
        return 0

    if args.command == "run-once":
        if health_state:
            health_state.mark_run_start()
        results = run_once(config)
        if health_state:
            health_state.mark_run_complete(_run_succeeded(results), results)
        logging.info("Run completed: %s", json.dumps(results))
        return 0

    run_daily(
        config,
        run_immediately=args.run_immediately,
        health_state=health_state,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
