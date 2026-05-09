# Gmail Calendar Invite Automation Agent

Production-ready Python automation that runs daily and handles:

- Multi-account Gmail processing
- Automatic invite acceptance
- Google Calendar synchronization
- Forced 15-minute reminders (email + popup)
- Docker deployment
- `.env`-driven configuration
- OAuth setup with refresh-token reuse
- Structured JSON logging
- Healthcheck endpoints (`/healthz`, `/readyz`)
- GitHub Actions CI/CD + container publishing to GHCR

## Architecture

For each configured account, every run does the following:

1. Uses Gmail API to scan unread recent messages likely to be calendar invites.
2. Marks detected invite messages as read and labels them as processed.
3. Uses Google Calendar API to find events for the account.
4. Auto-accepts pending/tentative invites.
5. Ensures reminders are configured (default 15 minutes).

## Project Structure

- `gmail_calendar_agent/config.py`: `.env` parsing and account configuration.
- `gmail_calendar_agent/auth.py`: OAuth token bootstrap and service creation.
- `gmail_calendar_agent/gmail_processor.py`: Gmail invite message processing.
- `gmail_calendar_agent/calendar_sync.py`: invite acceptance + reminder updates.
- `gmail_calendar_agent/runner.py`: per-account orchestration.
- `gmail_calendar_agent/scheduler.py`: daily scheduler loop.
- `gmail_calendar_agent/healthcheck.py`: runtime health server and state.
- `gmail_calendar_agent/logging_utils.py`: JSON/plain log formatters.
- `gmail_calendar_agent/main.py`: CLI entrypoint.

## Prerequisites

- Python 3.11+
- Google Cloud project with Gmail API and Calendar API enabled
- OAuth client JSON for each account (or shared client if desired)

## OAuth Setup (Google Cloud)

1. Create or select a Google Cloud project.
2. Enable APIs:
   - Gmail API
   - Google Calendar API
3. Configure OAuth consent screen.
4. Create OAuth Client ID of type **Desktop App**.
5. Download client JSON and place files under `credentials/`.

## Configuration

1. Copy the environment file:

```bash
cp .env.example .env
```

2. Edit `.env` and define all accounts.

Example pattern for each account key in `ACCOUNT_NAMES`:

- `ACCOUNT_<NAME>_EMAIL`
- `ACCOUNT_<NAME>_CREDENTIALS_FILE`
- `ACCOUNT_<NAME>_TOKEN_FILE`
- `ACCOUNT_<NAME>_CALENDAR_ID`
- `ACCOUNT_<NAME>_REMINDER_MINUTES`

If `ACCOUNT_NAMES=work,personal`, required variables use prefixes:

- `ACCOUNT_WORK_*`
- `ACCOUNT_PERSONAL_*`

## Local Setup

Install dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### One-time OAuth bootstrap

Set `ALLOW_INTERACTIVE_OAUTH=true` in `.env`, then run:

```bash
python3 -m gmail_calendar_agent --command bootstrap-oauth
```

This opens browser-based consent flows and stores refresh tokens in `tokens/*.json`.

After bootstrap, set `ALLOW_INTERACTIVE_OAUTH=false` for production.

### Run once

```bash
python3 -m gmail_calendar_agent --command run-once
```

### Run daily (long-running process)

```bash
python3 -m gmail_calendar_agent --command run-daily --run-immediately
```

Daily timing is controlled by:

- `TIMEZONE`
- `DAILY_RUN_TIME` (HH:MM)

Runtime behavior controls:

- `LOG_FORMAT` (`json` or `plain`)
- `HEALTHCHECK_ENABLED`
- `HEALTHCHECK_HOST`
- `HEALTHCHECK_PORT`

## Docker Deployment

Build and run:

```bash
docker compose up -d --build
```

The container mounts:

- `./credentials -> /app/credentials`
- `./tokens -> /app/tokens`
- `./logs -> /app/logs`

Use logs:

```bash
docker compose logs -f gmail-calendar-agent
```

Health endpoints:

- `GET /healthz` (200 when healthy, 503 when latest cycle failed)
- `GET /readyz` (200 after first cycle completes, 503 before that)

When running Docker Compose locally, health endpoint is available at:

- `http://localhost:8080/healthz`
- `http://localhost:8080/readyz`

## CI/CD

Workflow file: `.github/workflows/ci-cd.yml`

- On pull requests and pushes: installs dependencies, compiles package, builds Docker image.
- On push to `main`/`master`: publishes image to GHCR:
  - `ghcr.io/<owner>/<repo>/gmail-calendar-agent:latest`
  - `ghcr.io/<owner>/<repo>/gmail-calendar-agent:sha-<commit>`

## Production Notes

- Keep `credentials/*.json` and `tokens/*.json` private.
- Rotate OAuth client secrets if compromised.
- Prefer running first OAuth bootstrap locally, then deploy with mounted token files.
- Set `DRY_RUN=true` to validate behavior without mutating Gmail/Calendar state.
