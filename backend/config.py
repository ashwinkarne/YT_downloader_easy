"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import List

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _parse_int(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
        return max(0, value)
    except ValueError:
        return default


def _parse_origins(frontend_url: str, extra_origins: str) -> List[str]:
    origins: List[str] = []
    for raw in [frontend_url, *extra_origins.split(",")]:
        cleaned = raw.strip().rstrip("/")
        if cleaned and cleaned != "*" and cleaned not in origins:
            origins.append(cleaned)
    return origins


@dataclass(frozen=True)
class Settings:
    environment: str
    frontend_url: str
    allowed_origins: List[str]
    download_dir: Path
    max_duration_seconds: int
    socket_timeout_seconds: int
    default_mp3_bitrate: str


def load_settings() -> Settings:
    environment = os.getenv("ENVIRONMENT", "development").strip().lower()
    frontend_url = os.getenv("FRONTEND_URL", "http://localhost:5173").strip()
    extra_origins = os.getenv("ALLOWED_ORIGINS", "")

    allowed_origins = _parse_origins(frontend_url, extra_origins)
    if not allowed_origins:
        allowed_origins = ["http://localhost:5173"]

    raw_download_dir = os.getenv("DOWNLOAD_DIR", "downloads").strip() or "downloads"
    download_path = Path(raw_download_dir)
    if not download_path.is_absolute():
        download_path = (BASE_DIR / download_path).resolve()

    default_mp3_bitrate = os.getenv("DEFAULT_MP3_BITRATE", "192").strip() or "192"
    if default_mp3_bitrate not in {"128", "192", "256", "320"}:
        default_mp3_bitrate = "192"

    return Settings(
        environment=environment,
        frontend_url=frontend_url,
        allowed_origins=allowed_origins,
        download_dir=download_path,
        max_duration_seconds=_parse_int("MAX_DURATION_SECONDS", 7200),
        socket_timeout_seconds=_parse_int("SOCKET_TIMEOUT_SECONDS", 30) or 30,
        default_mp3_bitrate=default_mp3_bitrate,
    )


settings = load_settings()
