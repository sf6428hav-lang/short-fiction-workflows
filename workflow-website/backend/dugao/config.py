from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


BACKEND_DIR = Path(__file__).resolve().parent.parent
WEBSITE_DIR = BACKEND_DIR.parent


def _bool(name: str, default: bool = False) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    host: str
    port: int
    data_dir: Path
    web_dir: Path
    skill_dir: Path
    admin_username: str
    admin_password: str | None
    session_hours: int
    cookie_secure: bool
    openai_base_url: str
    default_model: str
    openai_api_key: str | None
    key_file: Path | None
    request_timeout: int
    max_upload_bytes: int
    allow_simulated_executor: bool

    @property
    def api_key(self) -> str | None:
        if self.openai_api_key:
            return self.openai_api_key
        if self.key_file and self.key_file.is_file():
            return self.key_file.read_text(encoding="utf-8").strip() or None
        return None

    @property
    def model_enabled(self) -> bool:
        return bool(self.openai_base_url and self.api_key)


def load_settings() -> Settings:
    data_dir = Path(os.environ.get("DUGAO_DATA", WEBSITE_DIR / "data")).expanduser().resolve()
    key_file = os.environ.get("DUGAO_KEY_FILE")
    skill_dir = Path(
        os.environ.get("DUGAO_SKILL_DIR", WEBSITE_DIR / "skills" / "story-short-analyze")
    ).expanduser().resolve()
    return Settings(
        host=os.environ.get("DUGAO_HOST", "127.0.0.1"),
        port=int(os.environ.get("DUGAO_PORT", "8840")),
        data_dir=data_dir,
        web_dir=WEBSITE_DIR / "web",
        skill_dir=skill_dir,
        admin_username=os.environ.get("DUGAO_ADMIN_USERNAME", "admin").strip(),
        admin_password=os.environ.get("DUGAO_ADMIN_PASSWORD"),
        session_hours=int(os.environ.get("DUGAO_SESSION_HOURS", "72")),
        cookie_secure=_bool("DUGAO_COOKIE_SECURE", False),
        openai_base_url=os.environ.get("DUGAO_BASE_URL", "").strip().rstrip("/"),
        default_model=os.environ.get("DUGAO_MODEL", "").strip(),
        openai_api_key=os.environ.get("DUGAO_API_KEY"),
        key_file=Path(key_file).expanduser().resolve() if key_file else None,
        request_timeout=int(os.environ.get("DUGAO_TIMEOUT", "300")),
        max_upload_bytes=int(os.environ.get("DUGAO_MAX_UPLOAD", str(12 * 1024 * 1024))),
        allow_simulated_executor=_bool("DUGAO_ALLOW_SIMULATED_EXECUTOR", False),
    )
