from __future__ import annotations

from typing import Dict, List, Optional

from googleapiclient.discovery import Resource

from .config import AccountConfig


def _collect_parts(payload: dict) -> List[dict]:
    parts: List[dict] = []
    stack = [payload]
    while stack:
        part = stack.pop()
        parts.append(part)
        for nested in part.get("parts", []) or []:
            stack.append(nested)
    return parts


def _is_invite_message(message: dict) -> bool:
    payload = message.get("payload", {})
    headers = payload.get("headers", []) or []
    snippet = (message.get("snippet") or "").lower()

    subject = ""
    for header in headers:
        if header.get("name", "").lower() == "subject":
            subject = (header.get("value") or "").lower()
            break

    invite_keywords = ["invitation", "meeting", "calendar", "invite"]
    if any(keyword in subject for keyword in invite_keywords):
        return True
    if any(keyword in snippet for keyword in invite_keywords):
        return True

    for part in _collect_parts(payload):
        mime_type = (part.get("mimeType") or "").lower()
        filename = (part.get("filename") or "").lower()

        if mime_type == "text/calendar":
            return True
        if filename.endswith(".ics"):
            return True

    return False


def _get_or_create_label_id(
    gmail_service: Resource, user_id: str, label_name: str
) -> Optional[str]:
    response = gmail_service.users().labels().list(userId=user_id).execute()
    for label in response.get("labels", []):
        if label.get("name") == label_name:
            return label.get("id")

    created = (
        gmail_service.users()
        .labels()
        .create(
            userId=user_id,
            body={
                "name": label_name,
                "messageListVisibility": "show",
                "labelListVisibility": "labelShow",
            },
        )
        .execute()
    )
    return created.get("id")


def process_invite_messages(
    gmail_service: Resource,
    account: AccountConfig,
    lookback_days: int,
    label_name: str,
    dry_run: bool = False,
) -> Dict[str, int]:
    user_id = "me"
    query = (
        f"is:unread newer_than:{lookback_days}d "
        '(subject:(invite OR invitation OR meeting) OR filename:ics OR "text/calendar")'
    )

    processed_label_id = _get_or_create_label_id(gmail_service, user_id, label_name)

    total_messages = 0
    invite_messages = 0
    marked_read = 0

    next_page_token = None
    while True:
        listing = (
            gmail_service.users()
            .messages()
            .list(userId=user_id, q=query, pageToken=next_page_token, maxResults=100)
            .execute()
        )
        messages = listing.get("messages", [])

        for message_meta in messages:
            total_messages += 1
            message = (
                gmail_service.users()
                .messages()
                .get(userId=user_id, id=message_meta["id"], format="full")
                .execute()
            )
            if not _is_invite_message(message):
                continue

            invite_messages += 1
            if dry_run:
                continue

            modify_payload = {"removeLabelIds": ["UNREAD"]}
            if processed_label_id:
                modify_payload["addLabelIds"] = [processed_label_id]

            (
                gmail_service.users()
                .messages()
                .modify(userId=user_id, id=message_meta["id"], body=modify_payload)
                .execute()
            )
            marked_read += 1

        next_page_token = listing.get("nextPageToken")
        if not next_page_token:
            break

    return {
        "messages_scanned": total_messages,
        "invite_messages": invite_messages,
        "messages_marked_read": marked_read,
    }
