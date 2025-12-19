from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any

from zoneinfo import ZoneInfo

from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build


SCOPES = ["https://www.googleapis.com/auth/calendar"]


@dataclass
class CalendarEventInput:
    uid: str
    title: str
    start: datetime
    end: datetime
    description: str = ""
    location: str = ""


class GoogleCalendarClient:
    """
    Логика:
    - НЕ используем uid как eventId (иначе будет Invalid resource id value)
    - uid храним в extendedProperties.private.uid
    - апсерт: ищем по privateExtendedProperty uid=<uid>
    """

    def __init__(
        self,
        credentials_file: str = "credentials.json",
        token_file: str = "token.json",
        calendar_id: str = "primary",
        tz: str = "Europe/Moscow",
    ):
        self.credentials_file = credentials_file
        self.token_file = token_file
        self.calendar_id = calendar_id
        self.tz_name = tz

        self._service = None

    def is_configured(self) -> bool:
        return Path(self.credentials_file).exists()

    def _ensure_service(self):
        if self._service is not None:
            return

        cred_path = Path(self.credentials_file)
        if not cred_path.exists():
            raise FileNotFoundError(f"Google credentials file not found: {self.credentials_file}")

        creds: Optional[Credentials] = None
        token_path = Path(self.token_file)

        if token_path.exists():
            creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)

        # refresh / login flow
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                flow = InstalledAppFlow.from_client_secrets_file(str(cred_path), SCOPES)
                # local server flow (откроется браузер)
                creds = flow.run_local_server(port=0)

            token_path.write_text(creds.to_json(), encoding="utf-8")

        self._service = build("calendar", "v3", credentials=creds)

    def _to_aware(self, dt: datetime) -> datetime:
        """Если datetime без tzinfo — считаем что это local TZ."""
        if dt.tzinfo is None:
            return dt.replace(tzinfo=ZoneInfo(self.tz_name))
        return dt

    def _find_event_id_by_uid(self, uid: str) -> Optional[str]:
        """
        Ищем событие по privateExtendedProperty.
        """
        self._ensure_service()
        svc = self._service

        resp = (
            svc.events()
            .list(
                calendarId=self.calendar_id,
                privateExtendedProperty=f"uid={uid}",
                maxResults=1,
                singleEvents=True,
                orderBy="startTime",
            )
            .execute()
        )

        items = resp.get("items", [])
        if not items:
            return None
        return items[0].get("id")

    def upsert_event(self, e: CalendarEventInput) -> str:
        """
        Возвращает: "created" или "updated"
        """
        self._ensure_service()
        svc = self._service

        start_dt = self._to_aware(e.start)
        end_dt = self._to_aware(e.end)

        body: Dict[str, Any] = {
            "summary": e.title,
            "description": e.description or "",
            "location": e.location or "",
            "start": {
                "dateTime": start_dt.isoformat(),
                "timeZone": self.tz_name,
            },
            "end": {
                "dateTime": end_dt.isoformat(),
                "timeZone": self.tz_name,
            },
            "extendedProperties": {
                "private": {
                    "uid": e.uid
                }
            },
        }

        existing_id = self._find_event_id_by_uid(e.uid)

        if existing_id:
            (
                svc.events()
                .update(calendarId=self.calendar_id, eventId=existing_id, body=body)
                .execute()
            )
            return "updated"

        (
            svc.events()
            .insert(calendarId=self.calendar_id, body=body)
            .execute()
        )
        return "created"
