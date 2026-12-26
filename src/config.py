from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import date
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - optional dependency
    load_dotenv = None


ROOT_DIR = Path(__file__).resolve().parent.parent


if load_dotenv is not None:
    load_dotenv(ROOT_DIR / ".env")


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str
    gemini_model: str
    batch_count: int
    output_dir: Path
    fonts_dir: Path
    google_sheet_id: str
    google_sheet_tab: str
    google_service_account_json: str
    google_drive_oauth_token_json: str
    google_drive_folder_id: str
    google_drive_public_links: bool
    telegram_bot_token: str
    telegram_chat_id: str
    discord_webhook_url: str


def load_settings(
    *,
    batch_count: int | None = None,
    output_dir: Path | str | None = None,
) -> Settings:
    raw_batch = batch_count if batch_count is not None else int(os.getenv("BATCH_COUNT", "7"))
    clamped_batch = max(5, min(10, raw_batch))
    resolved_output = Path(output_dir) if output_dir else ROOT_DIR / "output"
    public_links = os.getenv("GOOGLE_DRIVE_PUBLIC_LINKS", "false").strip().lower() in ("1", "true", "yes")
    return Settings(
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash",
        batch_count=clamped_batch,
        output_dir=resolved_output,
        fonts_dir=ROOT_DIR / "assets" / "fonts",
        google_sheet_id=os.getenv("GOOGLE_SHEET_ID", "").strip(),
        google_sheet_tab=os.getenv("GOOGLE_SHEET_TAB", "Daily_Posts").strip() or "Daily_Posts",
        google_service_account_json=os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON", "").strip(),
        google_drive_oauth_token_json=os.getenv("GOOGLE_DRIVE_OAUTH_TOKEN_JSON", "").strip(),
        google_drive_folder_id=os.getenv("GOOGLE_DRIVE_FOLDER_ID", "").strip(),
        google_drive_public_links=public_links,
        telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", "").strip(),
        telegram_chat_id=os.getenv("TELEGRAM_CHAT_ID", "").strip(),
        discord_webhook_url=os.getenv("DISCORD_WEBHOOK_URL", "").strip(),
    )


def today_iso() -> str:
    return date.today().isoformat()
