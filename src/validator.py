from __future__ import annotations

import csv
import io
import re
from pathlib import Path
from typing import Any

REQUIRED_POST_FIELDS = (
    "post_id",
    "trend_topic",
    "quote_text",
    "emotional_tone",
    "typography_style",
    "background_style",
    "color_palette",
    "visual_composition",
    "music_track",
    "music_artist",
    "caption",
    "hashtags",
    "image_prompt",
    "image_prompt_text_free",
    "aspect_ratio",
    "status",
)

UNIQUE_FIELDS = (
    "trend_topic",
    "typography_style",
    "background_style",
    "emotional_tone",
    "visual_composition",
)

CSV_HEADERS = [
    "post_id",
    "trend_topic",
    "quote_text",
    "emotional_tone",
    "typography_style",
    "background_style",
    "color_bg",
    "color_text",
    "color_accent",
    "visual_composition",
    "music_track",
    "music_artist",
    "caption",
    "hashtags",
    "image_prompt",
    "image_prompt_text_free",
    "aspect_ratio",
    "status",
    "image_path",
    "drive_url",
]

HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    cleaned = hex_color.strip().lstrip("#")
    if len(cleaned) != 6:
        raise ValueError(f"Invalid hex color: {hex_color!r}")
    return int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16)


def relative_luminance(hex_color: str) -> float:
    rgb = [channel / 255.0 for channel in hex_to_rgb(hex_color)]
    linear = [
        c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
        for c in rgb
    ]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast_ratio(color_a: str, color_b: str) -> float:
    lum_a = relative_luminance(color_a)
    lum_b = relative_luminance(color_b)
    lighter, darker = max(lum_a, lum_b), min(lum_a, lum_b)
    return (lighter + 0.05) / (darker + 0.05)


def validate_batch(payload: dict[str, Any], *, strict: bool = True) -> list[str]:
    """Validate schema, anti-repetition matrix, quote length, hashtags, and contrast.

    Returns a list of warning strings; raises ValueError when strict=True and a rule fails.
    """
    issues: list[str] = []

    if "run_date" not in payload or "daily_posts" not in payload:
        raise ValueError("Payload must include 'run_date' and 'daily_posts'.")

    posts = payload["daily_posts"]
    if not isinstance(posts, list) or not (5 <= len(posts) <= 10):
        issues.append(f"Expected 5-10 posts in daily_posts, got {len(posts) if isinstance(posts, list) else type(posts).__name__}.")

    if isinstance(posts, list):
        payload["batch_count"] = len(posts)

        for idx, post in enumerate(posts, start=1):
            missing = [key for key in REQUIRED_POST_FIELDS if key not in post]
            if missing:
                issues.append(f"Post #{idx} missing required keys: {', '.join(missing)}.")
                continue

            word_count = len(str(post["quote_text"]).split())
            if not (8 <= word_count <= 22):
                issues.append(f"{post['post_id']}: quote_text has {word_count} words (expected 8-22).")

            tags = [t for t in str(post["hashtags"]).split() if t.startswith("#")]
            if not (8 <= len(tags) <= 12):
                issues.append(f"{post['post_id']}: expected 8-12 hashtags, found {len(tags)}.")

            palette = post.get("color_palette", {})
            for key in ("bg", "text", "accent"):
                val = str(palette.get(key, ""))
                if not HEX_RE.match(val):
                    issues.append(f"{post['post_id']}: invalid {key} hex color {val!r}.")

            if HEX_RE.match(str(palette.get("bg", ""))) and HEX_RE.match(str(palette.get("text", ""))):
                ratio = contrast_ratio(palette["bg"], palette["text"])
                if ratio < 4.5:
                    issues.append(
                        f"{post['post_id']}: contrast ratio {ratio:.2f}:1 is below WCAG AA (4.5:1)."
                    )

            if post["aspect_ratio"] not in ("4:5", "9:16"):
                issues.append(f"{post['post_id']}: aspect_ratio must be '4:5' or '9:16'.")

        for field in UNIQUE_FIELDS:
            seen: dict[str, str] = {}
            for post in posts:
                value = str(post.get(field, "")).strip().lower()
                if not value:
                    continue
                if value in seen:
                    issues.append(
                        f"Duplicate {field} between {seen[value]} and {post.get('post_id')}: {post.get(field)!r}."
                    )
                else:
                    seen[value] = str(post.get("post_id", "?"))

    if issues and strict:
        raise ValueError("Batch validation failed:\n- " + "\n- ".join(issues))
    return issues


def batch_to_csv_string(
    payload: dict[str, Any],
    *,
    image_paths: dict[str, str] | None = None,
    drive_urls: dict[str, str] | None = None,
) -> str:
    """Serialize daily_posts into an RFC 4180 CSV string suitable for Google Sheets."""
    image_paths = image_paths or {}
    drive_urls = drive_urls or {}

    buf = io.StringIO()
    writer = csv.writer(buf, quoting=csv.QUOTE_MINIMAL, lineterminator="\n")
    writer.writerow(CSV_HEADERS)

    for post in payload["daily_posts"]:
        pid = post["post_id"]
        palette = post["color_palette"]
        writer.writerow([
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
            image_paths.get(pid, ""),
            drive_urls.get(pid, ""),
        ])

    return buf.getvalue()


def write_csv(
    path: Path,
    payload: dict[str, Any],
    *,
    image_paths: dict[str, str] | None = None,
    drive_urls: dict[str, str] | None = None,
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        batch_to_csv_string(payload, image_paths=image_paths, drive_urls=drive_urls),
        encoding="utf-8",
    )
    return path
