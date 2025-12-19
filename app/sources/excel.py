from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Tuple, Optional, Dict, Any

from openpyxl import load_workbook


HEADERS = ["uid", "title", "start", "end", "description", "location"]


@dataclass
class Task:
    uid: str
    title: str
    start: str
    end: str
    description: str = ""
    location: str = ""


class ExcelSource:
    def __init__(self, path: str, sheet: str = "Tasks"):
        self.path = path
        self.sheet = sheet

    def _open(self):
        wb = load_workbook(self.path)
        if self.sheet not in wb.sheetnames:
            raise ValueError(f"Sheet '{self.sheet}' not found")
        ws = wb[self.sheet]
        return wb, ws

    def health(self) -> Tuple[bool, str]:
        p = Path(self.path)
        if not p.exists():
            return False, f"Excel file not found: {self.path}"

        try:
            wb, ws = self._open()
        except Exception as e:
            return False, f"Excel open error: {e}"

        # Проверим заголовки
        header = [c.value for c in ws[1]]
        if header[: len(HEADERS)] != HEADERS:
            return False, f"Bad headers. Expected: {HEADERS}"

        return True, "OK"

    def fetch(self) -> Iterable[Task]:
        _, ws = self._open()
        for r in range(2, ws.max_row + 1):
            uid = ws.cell(r, 1).value
            title = ws.cell(r, 2).value
            start = ws.cell(r, 3).value
            end = ws.cell(r, 4).value
            description = ws.cell(r, 5).value
            location = ws.cell(r, 6).value

            if not uid or not title or not start or not end:
                continue

            yield Task(
                uid=str(uid).strip(),
                title=str(title).strip(),
                start=str(start).strip(),
                end=str(end).strip(),
                description=str(description).strip() if description else "",
                location=str(location).strip() if location else "",
            )

    def upsert(self, row: Dict[str, Any]) -> tuple[int, int]:
        wb, ws = self._open()

        uid = str(row.get("uid", "")).strip()
        if not uid:
            raise ValueError("uid is required")

        found_row: Optional[int] = None
        for r in range(2, ws.max_row + 1):
            if str(ws.cell(r, 1).value or "").strip() == uid:
                found_row = r
                break

        def write_to(r: int):
            ws.cell(r, 1).value = row.get("uid", "")
            ws.cell(r, 2).value = row.get("title", "")
            ws.cell(r, 3).value = row.get("start", "")
            ws.cell(r, 4).value = row.get("end", "")
            ws.cell(r, 5).value = row.get("description", "")
            ws.cell(r, 6).value = row.get("location", "")

        if found_row is not None:
            write_to(found_row)
            wb.save(self.path)
            return (0, 1)
        else:
            r = ws.max_row + 1
            write_to(r)
            wb.save(self.path)
            return (1, 0)

    def delete(self, uid: str) -> int:
        wb, ws = self._open()
        uid = uid.strip()

        for r in range(2, ws.max_row + 1):
            if str(ws.cell(r, 1).value or "").strip() == uid:
                ws.delete_rows(r, 1)
                wb.save(self.path)
                return 1
        return 0
