"""Cấu hình database hoặc Preview Mode từ biến môi trường."""

from dataclasses import dataclass
import os

SUPPORTED_APP_MODES = {"database", "preview"}


@dataclass(frozen=True)
class Settings:
    """Lưu bản cấu hình tại thời điểm nạp module; chế độ xem trước không thực thi SQL."""

    database_url: str | None = os.getenv("DATABASE_URL")
    app_mode: str = os.getenv("APP_MODE", "database").lower()

    def __post_init__(self) -> None:
        if self.app_mode not in SUPPORTED_APP_MODES:
            allowed = ", ".join(sorted(SUPPORTED_APP_MODES))
            raise ValueError(f"APP_MODE phải là một trong: {allowed}")


settings = Settings()
