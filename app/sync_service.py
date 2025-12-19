from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from zoneinfo import ZoneInfo

from .calendar_client import GoogleCalendarClient, CalendarEventInput


def _get(obj: Any, name: str, default=None):
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _parse_dt(value: Any, tz_name: str) -> Optional[datetime]:
    """
    Принимает:
      - datetime (naive/aware)
      - строку "YYYY-MM-DD HH:MM"
      - None
    Возвращает tz-aware datetime или None
    """
    if value is None or value == "":
        return None

    tz = ZoneInfo(tz_name)

    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=tz)

    if isinstance(value, str):
        # ожидаем формат из UI/Excel: "YYYY-MM-DD HH:MM"
        dt = datetime.strptime(value.strip(), "%Y-%m-%d %H:%M")
        return dt.replace(tzinfo=tz)

    # на всякий случай (Excel иногда даёт числа/другие типы)
    raise TypeError(f"Unsupported datetime type: {type(value)}")


class SyncService:
    def __init__(self, gcal: GoogleCalendarClient, tz: str = "Europe/Moscow"):
        self.gcal = gcal
        self.tz_name = tz

    def sync_tasks(self, tasks: List[Any]) -> Dict:
        created = 0
        updated = 0
        errors: List[str] = []

        for t in tasks:
            uid = str(_get(t, "uid", "")).strip()
            title = str(_get(t, "title", "")).strip()

            if not uid:
                errors.append("task: missing uid")
                continue
            if not title:
                errors.append(f"{uid}: missing title")
                continue

            try:
                start_raw = _get(t, "start")
                end_raw = _get(t, "end")
                desc = str(_get(t, "description", "") or "")
                loc = str(_get(t, "location", "") or "")

                start_dt = _parse_dt(start_raw, self.tz_name)
                end_dt = _parse_dt(end_raw, self.tz_name)

                if start_dt is None:
                    errors.append(f"{uid}: missing start")
                    continue

                # если конец не задан — ставим +60 минут
                if end_dt is None:
                    end_dt = start_dt + timedelta(minutes=60)

                if end_dt <= start_dt:
                    errors.append(f"{uid}: end must be after start")
                    continue

                res = self.gcal.upsert_event(
                    CalendarEventInput(
                        uid=uid,
                        title=title,
                        start=start_dt,
                        end=end_dt,
                        description=desc,
                        location=loc,
                    )
                )

                if res == "created":
                    created += 1
                else:
                    updated += 1

            except Exception as e:
                errors.append(f"{uid}: {e}")

        return {
            "ok": len(errors) == 0,
            "created": created,
            "updated": updated,
            "errors": errors,
        }
