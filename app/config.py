from dataclasses import dataclass
import os

@dataclass(frozen=True)
class Settings:
    database_url: str | None = os.getenv("DATABASE_URL")
    app_mode: str = os.getenv("APP_MODE", "database").lower()

settings = Settings()
