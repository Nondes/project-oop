from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Iterable


@dataclass(frozen=True)
class TaskItem:
    uid: str
    title: str
    start: datetime
    end: datetime
    description: str = ""
    location: str = ""


class TaskSource(ABC):
    @abstractmethod
    def health(self) -> tuple[bool, str]:
        """Return (ok, message)."""

    @abstractmethod
    def fetch(self) -> Iterable[TaskItem]:
        """Return tasks to sync."""
