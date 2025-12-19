from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional, Literal, Any

from zoneinfo import ZoneInfo

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build


SCOPES = ["https://www.googleapis.com/auth/calendar"]


@dataclass
class CalendarEventInput:
    uid: str
    title: str
    start: Any  # может быть str или datetime (из Excel)
    end: Any    # может быть str или datetime (из Excel)
    description: str = ""
    location: str = ""


class GoogleCalendarClient:
    def __init__(
        self,
        credentials_file: str = "credentials.json",
        token_file: str = "token.json",
        calendar_id: str = "primary",
        timezone: str = "Europe/Moscow",
    ):
        self.credentials_file = str(credentials_file)
        self.token_file = str(token_file)
        self.calendar_id = str(calendar_id)
        self.timezone = str(timezone)

        self._service = None

    # ---------- auth / service ----------

    def _get_credentials(self) -> Credentials:
        creds: Optional[Credentials] = None
        token_path = Path(self.token_file)

        if token_path.exists():
            creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                cred_path = Path(self.credentials_file)
                if not cred_path.exists():
                    raise FileNotFoundError(
                        f"credentials file not found: {self.credentials_file}"
                    )

                flow = InstalledAppFlow.from_client_secrets_file(str(cred_path), SCOPES)
                creds = flow.run_local_server(port=0)

            token_path.write_text(creds.to_json(), encoding="utf-8")

        return creds

    def _service_client(self):
        if self._service is None:
            creds = self._get_credentials()
            self._service = build("calendar", "v3", credentials=creds)
        return self._service

    # ---------- helpers ----------

    def _parse_local(self, value: Any) -> datetime:
        """
        Принимаем:
        - "YYYY-MM-DD HH:MM" (str)
        - datetime (из openpyxl, если ячейка была датой)
        """
        if isinstance(value, datetime):
            dt = value
        elif isinstance(value, str):
            s = value.strip()
            # ожидаем формат из твоего ExcelSource: "YYYY-MM-DD HH:MM"
            dt = datetime.strptime(s, "%Y-%m-%d %H:%M")
        else:
            raise TypeError(f"start/end must be str or datetime, got {type(value).__name__}")

        # делаем tz-aware
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=ZoneInfo(self.timezone))
        else:
            dt = dt.astimezone(ZoneInfo(self.timezone))
        return dt

    def _to_google_dt(self, value: Any) -> dict:
        dt = self._parse_local(value)
        return {
            "dateTime": dt.strftime("%Y-%m-%dT%H:%M:%S"),
            "timeZone": self.timezone,
        }

    def _make_event_body(
        self,
        uid: str,
        title: str,
        start: Any,
        end: Any,
        description: str = "",
        location: str = "",
    ) -> dict:
        return {
            "summary": title,
            "description": description or "",
            "location": location or "",
            "start": self._to_google_dt(start),
            "end": self._to_google_dt(end),
            "extendedProperties": {"private": {"uid": uid}},
        }

    # ---------- find / upsert ----------

    def find_event_id_by_uid(self, uid: str) -> Optional[str]:
        svc = self._service_client()
        resp = (
            svc.events()
            .list(
                calendarId=self.calendar_id,
                privateExtendedProperty=f"uid={uid}",
                maxResults=1,
                singleEvents=True,
                orderBy="startTime",
                timeMin="1970-01-01T00:00:00Z",
            )
            .execute()
        )
        items = resp.get("items", []) or []
        if not items:
            return None
        return items[0].get("id")

    def upsert_event_by_uid(
        self,
        uid: str,
        title: str,
        start: Any,
        end: Any,
        description: str = "",
        location: str = "",
    ) -> Literal["created", "updated"]:
        svc = self._service_client()
        body = self._make_event_body(uid, title, start, end, description, location)

        event_id = self.find_event_id_by_uid(uid)
        if event_id is None:
            svc.events().insert(calendarId=self.calendar_id, body=body).execute()
            return "created"

        svc.events().patch(calendarId=self.calendar_id, eventId=event_id, body=body).execute()
        return "updated"

    # ---------- compat layer for your sync_service.py ----------

    def upsert_event(self, event: CalendarEventInput) -> Literal["created", "updated"]:
        return self.upsert_event_by_uid(
            uid=event.uid,
            title=event.title,
            start=event.start,
            end=event.end,
            description=event.description,
            location=event.location,
        )
