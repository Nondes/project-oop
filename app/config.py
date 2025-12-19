from __future__ import annotations

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Настройки проекта. Можно задавать через .env в корне проекта
    или через переменные окружения.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- Base paths ---
    PROJECT_ROOT: Path = Path.cwd()

    def project_root(self) -> Path:
        return self.PROJECT_ROOT

    def abs_path(self, p: str) -> Path:
        # если пришёл абсолютный путь — не трогаем
        pp = Path(p)
        return pp if pp.is_absolute() else (self.project_root() / pp)

    # --- Google ---
    GOOGLE_CREDENTIALS_FILE: str = "credentials.json"
    GOOGLE_TOKEN_FILE: str = "token.json"
    GOOGLE_CALENDAR_ID: str = "primary"

    # Таймзона для событий календаря
    GOOGLE_TIMEZONE: str = "Europe/Moscow"

    # --- Excel ---
    EXCEL_PATH: str = "tasks.xlsx"
    EXCEL_SHEET: str = "Tasks"

    # --- Helpers ---
    def google_is_configured(self) -> bool:
        return self.abs_path(self.GOOGLE_CREDENTIALS_FILE).exists()

    def excel_is_configured(self) -> bool:
        return self.abs_path(self.EXCEL_PATH).exists()

    @property
    def google_credentials_path(self) -> str:
        return str(self.abs_path(self.GOOGLE_CREDENTIALS_FILE))

    @property
    def google_token_path(self) -> str:
        return str(self.abs_path(self.GOOGLE_TOKEN_FILE))

    @property
    def excel_path(self) -> str:
        return str(self.abs_path(self.EXCEL_PATH))


settings = Settings()
