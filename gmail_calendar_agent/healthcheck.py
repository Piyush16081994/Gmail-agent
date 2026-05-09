from __future__ import annotations

import json
import logging
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict

LOGGER = logging.getLogger(__name__)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class HealthState:
    started_at: str = field(default_factory=_utc_now_iso)
    last_run_started_at: str | None = None
    last_run_completed_at: str | None = None
    last_run_success: bool | None = None
    last_run_stats: Dict[str, Any] | None = None
    consecutive_failures: int = 0
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def mark_run_start(self) -> None:
        with self._lock:
            self.last_run_started_at = _utc_now_iso()

    def mark_run_complete(self, success: bool, stats: Dict[str, Any]) -> None:
        with self._lock:
            self.last_run_completed_at = _utc_now_iso()
            self.last_run_success = success
            self.last_run_stats = stats
            if success:
                self.consecutive_failures = 0
            else:
                self.consecutive_failures += 1

    def snapshot(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "started_at": self.started_at,
                "last_run_started_at": self.last_run_started_at,
                "last_run_completed_at": self.last_run_completed_at,
                "last_run_success": self.last_run_success,
                "consecutive_failures": self.consecutive_failures,
                "last_run_stats": self.last_run_stats,
            }


def _build_handler(state: HealthState):
    class HealthHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            if self.path not in {"/healthz", "/readyz"}:
                self.send_response(404)
                self.end_headers()
                return

            snapshot = state.snapshot()

            if self.path == "/readyz":
                ready = snapshot["last_run_completed_at"] is not None
                status_code = 200 if ready else 503
                payload = {
                    "status": "ready" if ready else "not_ready",
                    **snapshot,
                }
            else:
                healthy = snapshot["last_run_success"] is not False
                status_code = 200 if healthy else 503
                payload = {
                    "status": "healthy" if healthy else "unhealthy",
                    **snapshot,
                }

            body = json.dumps(payload, ensure_ascii=True).encode("utf-8")
            self.send_response(status_code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A003
            LOGGER.debug("healthcheck_server | " + format, *args)

    return HealthHandler


def start_healthcheck_server(host: str, port: int, state: HealthState) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer((host, port), _build_handler(state))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    LOGGER.info("Healthcheck server started on %s:%s", host, port)
    return server
