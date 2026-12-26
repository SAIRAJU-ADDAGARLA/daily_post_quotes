from __future__ import annotations

import json
import mimetypes
from pathlib import Path
from typing import Any

from .config import Settings
from .validator import CSV_HEADERS

DRIVE_SCOPES = ["https://www.googleapis.com/auth/drive.file", "https://www.googleapis.com/auth/drive"]


def _load_json_secret(raw_value: str) -> dict[str, Any]:
    candidate_path = Path(raw_value)
    if candidate_path.is_file():
        return json.loads(candidate_path.read_text(encoding="utf-8"))
    return json.loads(raw_value)


def _has_drive_auth(settings: Settings) -> bool:
    return bool(
        settings.google_drive_folder_id
        and (settings.google_drive_oauth_token_json or settings.google_service_account_json)
    )


def _build_drive_credentials(settings: Settings):
    """Prefer OAuth2 user token (works with free 15 GB personal Gmail Drive)."""
    if settings.google_drive_oauth_token_json:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials

        token_info = _load_json_secret(settings.google_drive_oauth_token_json)
        creds = Credentials.from_authorized_user_info(token_info, scopes=DRIVE_SCOPES)
        if not creds.valid and creds.refresh_token:
            creds.refresh(Request())
        return creds

    from google.oauth2.service_account import Credentials as ServiceCredentials

    return ServiceCredentials.from_service_account_info(
        _load_json_secret(settings.google_service_account_json),
        scopes=["https://www.googleapis.com/auth/drive"],
    )


def _find_or_create_folder(drive, name: str, parent_id: str) -> str:
    safe_name = name.replace("'", "\\'")
    query = (
        f"name = '{safe_name}' and '{parent_id}' in parents "
        "and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
    )
    existing = drive.files().list(q=query, fields="files(id, name)", pageSize=5).execute().get("files", [])
    if existing:
        return existing[0]["id"]

    created = (
        drive.files()
        .create(
            body={
                "name": name,
                "mimeType": "application/vnd.google-apps.folder",
                "parents": [parent_id],
            },
            fields="id",
        )
        .execute()
    )
    return created["id"]


def fetch_recent_exclusions(settings: Settings, *, lookback_rows: int = 30) -> tuple[list[str], list[str]]:
    """Read recent trend_topic and typography_style values from Sheets or recent Drive batches."""
    if settings.google_sheet_id and settings.google_service_account_json:
        import gspread
        from google.oauth2.service_account import Credentials

        creds = Credentials.from_service_account_info(
            _load_json_secret(settings.google_service_account_json),
            scopes=["https://www.googleapis.com/auth/spreadsheets"],
        )
        client = gspread.authorize(creds)
        sheet = client.open_by_key(settings.google_sheet_id).worksheet(settings.google_sheet_tab)
        rows = sheet.get_all_records()[-lookback_rows:]
        topics = [str(r.get("trend_topic", "")).strip() for r in rows if r.get("trend_topic")]
        typography = [str(r.get("typography_style", "")).strip() for r in rows if r.get("typography_style")]
        return topics, typography

    if _has_drive_auth(settings):
        return _fetch_recent_exclusions_from_drive(settings, lookback_days=3)

    return [], []


def _fetch_recent_exclusions_from_drive(
    settings: Settings,
    *,
    lookback_days: int = 3,
) -> tuple[list[str], list[str]]:
    """Fallback 3-day deduplication using social_posts.json files inside Social_Machine/."""
    from googleapiclient.discovery import build

    drive = build("drive", "v3", credentials=_build_drive_credentials(settings))
    folder_query = (
        f"'{settings.google_drive_folder_id}' in parents "
        "and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
    )
    folders = (
        drive.files()
        .list(q=folder_query, orderBy="name desc", pageSize=lookback_days, fields="files(id, name)")
        .execute()
        .get("files", [])
    )

    topics: list[str] = []
    typography: list[str] = []
    for folder in folders:
        json_query = (
            f"'{folder['id']}' in parents and name = 'social_posts.json' and trashed = false"
        )
        matches = drive.files().list(q=json_query, pageSize=1, fields="files(id)").execute().get("files", [])
        if not matches:
            continue
        raw = drive.files().get_media(fileId=matches[0]["id"]).execute()
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
        for post in payload.get("daily_posts", []):
            topic = str(post.get("trend_topic", "")).strip()
            font = str(post.get("typography_style", "")).strip()
            if topic:
                topics.append(topic)
            if font:
                typography.append(font)
    return topics, typography


def _upload_or_replace_file(drive, path: Path, parent_id: str, *, make_public: bool = False) -> dict[str, str]:
    from googleapiclient.http import MediaFileUpload

    mime_type, _ = mimetypes.guess_type(path.name)
    mime_type = mime_type or "application/octet-stream"
    media = MediaFileUpload(str(path), mimetype=mime_type, resumable=False)

    safe_name = path.name.replace("'", "\\'")
    existing = (
        drive.files()
        .list(q=f"name = '{safe_name}' and '{parent_id}' in parents and trashed = false", pageSize=1, fields="files(id)")
        .execute()
        .get("files", [])
    )
    if existing:
        updated = (
            drive.files()
            .update(fileId=existing[0]["id"], media_body=media, fields="id, webViewLink")
            .execute()
        )
        file_meta = updated
    else:
        file_meta = (
            drive.files()
            .create(
                body={"name": path.name, "parents": [parent_id]},
                media_body=media,
                fields="id, webViewLink",
            )
            .execute()
        )

    if make_public:
        drive.permissions().create(
            fileId=file_meta["id"],
            body={"type": "anyone", "role": "reader"},
        ).execute()
    return file_meta


def upload_batch_to_drive(
    settings: Settings,
    run_date: str,
    image_paths: dict[str, Path],
    extra_files: list[Path] | None = None,
) -> tuple[dict[str, str], str]:
    """Upload rendered PNGs + companion guide/CSV/JSON/HTML into /Social_Machine/YYYY-MM-DD/.

    Returns (post_id_to_url_map, date_folder_url).
    """
    if not _has_drive_auth(settings):
        return {}, ""

    from googleapiclient.discovery import build

    drive = build("drive", "v3", credentials=_build_drive_credentials(settings))
    date_folder_id = _find_or_create_folder(drive, run_date, settings.google_drive_folder_id)
    folder_url = f"https://drive.google.com/drive/folders/{date_folder_id}"

    urls: dict[str, str] = {}
    for post_id, path in image_paths.items():
        meta = _upload_or_replace_file(
            drive,
            path,
            date_folder_id,
            make_public=settings.google_drive_public_links,
        )
        urls[post_id] = meta.get("webViewLink", "")

    for extra_path in extra_files or []:
        if extra_path.is_file():
            _upload_or_replace_file(
                drive,
                extra_path,
                date_folder_id,
                make_public=settings.google_drive_public_links,
            )

    return urls, folder_url


def append_batch_to_sheet(
    settings: Settings,
    payload: dict[str, Any],
    *,
    image_paths: dict[str, Path] | None = None,
    drive_urls: dict[str, str] | None = None,
) -> int:
    """Append daily post rows into the master Google Sheet tab."""
    if not (settings.google_sheet_id and settings.google_service_account_json):
        return 0

    import gspread
    from google.oauth2.service_account import Credentials

    creds = Credentials.from_service_account_info(
        _load_json_secret(settings.google_service_account_json),
        scopes=["https://www.googleapis.com/auth/spreadsheets"],
    )
    client = gspread.authorize(creds)
    workbook = client.open_by_key(settings.google_sheet_id)
    try:
        sheet = workbook.worksheet(settings.google_sheet_tab)
    except gspread.WorksheetNotFound:
        sheet = workbook.add_worksheet(title=settings.google_sheet_tab, rows=200, cols=len(CSV_HEADERS))

    if not sheet.row_values(1):
        sheet.append_row(CSV_HEADERS, value_input_option="USER_ENTERED")

    image_paths = image_paths or {}
    drive_urls = drive_urls or {}
    rows: list[list[str]] = []
    for post in payload["daily_posts"]:
        pid = post["post_id"]
        palette = post["color_palette"]
        rows.append([
            pid,
            post["trend_topic"],
            post["quote_text"],
            post["emotional_tone"],
            post["typography_style"],
            post["background_style"],
            palette["bg"],
            palette["text"],
            palette["accent"],
            post["visual_composition"],
            post["music_track"],
            post["music_artist"],
            post["caption"],
            post["hashtags"],
            post["image_prompt"],
            post["image_prompt_text_free"],
            post["aspect_ratio"],
            post["status"],
            str(image_paths.get(pid, "")),
            drive_urls.get(pid, ""),
        ])

    sheet.append_rows(rows, value_input_option="USER_ENTERED")
    return len(rows)


def send_notifications(
    settings: Settings,
    payload: dict[str, Any],
    *,
    drive_urls: dict[str, str] | None = None,
    folder_url: str = "",
) -> None:
    """Send optional free Telegram / Discord summary notification."""
    if not (settings.discord_webhook_url or (settings.telegram_bot_token and settings.telegram_chat_id)):
        return

    import requests

    lines = [f"Daily Quote Batch Ready ({payload['run_date']} · {payload['batch_count']} posts)"]
    if folder_url:
        lines.append(f"Google Drive Folder: {folder_url}")
    lines.append("")
    for post in payload["daily_posts"]:
        lines.append(f"- {post['post_id']}: {post['trend_topic']} | Audio: {post['music_track']} — {post['music_artist']}")
    message = "\n".join(lines)

    if settings.discord_webhook_url:
        requests.post(settings.discord_webhook_url, json={"content": message[:1900]}, timeout=15)

    if settings.telegram_bot_token and settings.telegram_chat_id:
        url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
        requests.post(url, json={"chat_id": settings.telegram_chat_id, "text": message[:4000]}, timeout=15)
