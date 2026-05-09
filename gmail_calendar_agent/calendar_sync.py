from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Dict, Iterable, List

from googleapiclient.discovery import Resource

from .config import AccountConfig


def _rfc3339(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _iter_events(
    calendar_service: Resource,
    calendar_id: str,
    time_min: str,
    time_max: str,
) -> Iterable[dict]:
    page_token = None
    while True:
        response = (
            calendar_service.events()
            .list(
                calendarId=calendar_id,
                timeMin=time_min,
                timeMax=time_max,
                singleEvents=True,
                orderBy="startTime",
                showDeleted=False,
                maxResults=2500,
                pageToken=page_token,
            )
            .execute()
        )

        for event in response.get("items", []):
            yield event

        page_token = response.get("nextPageToken")
        if not page_token:
            break


def _has_required_reminders(reminders: dict, minutes: int) -> bool:
    overrides = reminders.get("overrides", []) if reminders else []
    methods = {(o.get("method"), o.get("minutes")) for o in overrides}
    return ("email", minutes) in methods and ("popup", minutes) in methods


def sync_calendar_and_accept_invites(
    calendar_service: Resource,
    account: AccountConfig,
    lookback_days: int,
    lookahead_days: int,
    dry_run: bool = False,
) -> Dict[str, int]:
    now = datetime.now(timezone.utc)
    time_min = _rfc3339(now - timedelta(days=lookback_days))
    time_max = _rfc3339(now + timedelta(days=lookahead_days))

    events_checked = 0
    invites_accepted = 0
    reminders_updated = 0
    events_patched = 0

    for event in _iter_events(calendar_service, account.calendar_id, time_min, time_max):
        events_checked += 1
        patch_body: Dict[str, object] = {}

        attendees = event.get("attendees", []) or []
        updated_attendees = []
        attendee_changed = False

        for attendee in attendees:
            attendee_copy = dict(attendee)
            if attendee_copy.get("email", "").lower() == account.email.lower():
                current_status = attendee_copy.get("responseStatus", "needsAction")
                if current_status in {"needsAction", "tentative"}:
                    attendee_copy["responseStatus"] = "accepted"
                    attendee_changed = True
                    invites_accepted += 1
            updated_attendees.append(attendee_copy)

        if attendee_changed:
            patch_body["attendees"] = updated_attendees

        current_reminders = event.get("reminders", {}) or {}
        if not _has_required_reminders(current_reminders, account.reminder_minutes):
            patch_body["reminders"] = {
                "useDefault": False,
                "overrides": [
                    {"method": "email", "minutes": account.reminder_minutes},
                    {"method": "popup", "minutes": account.reminder_minutes},
                ],
            }
            reminders_updated += 1

        if not patch_body:
            continue

        events_patched += 1
        if dry_run:
            continue

        (
            calendar_service.events()
            .patch(
                calendarId=account.calendar_id,
                eventId=event["id"],
                body=patch_body,
                sendUpdates="none",
            )
            .execute()
        )

    return {
        "events_checked": events_checked,
        "invites_accepted": invites_accepted,
        "reminders_updated": reminders_updated,
        "events_patched": events_patched,
    }
