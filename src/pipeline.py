from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from .cloud_sync import (
    append_batch_to_sheet,
    fetch_recent_exclusions,
    send_notifications,
    upload_batch_to_drive,
)
from .config import load_settings, today_iso
from .dashboard import build_mobile_post_guide, build_preview_html
from .generator import generate_batch_with_gemini, load_sample_batch
from .renderer import render_batch
from .validator import validate_batch, write_csv


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate daily trend-grounded quote images with music pairings and hashtags."
    )
    parser.add_argument("--date", default=None, help="Run date in YYYY-MM-DD format (defaults to today).")
    parser.add_argument("--batch-count", type=int, default=None, help="Number of posts to generate (5-10).")
    parser.add_argument("--sample", type=Path, default=None, help="Use a local JSON batch instead of calling Gemini.")
    parser.add_argument("--output-dir", type=Path, default=None, help="Base output directory (default: ./output).")
    parser.add_argument("--skip-cloud", action="store_true", help="Skip Google Sheets/Drive/webhook sync.")
    parser.add_argument("--no-strict", action="store_true", help="Warn instead of failing on validation errors.")
    return parser.parse_args()


def _emit_error(message: str) -> None:
    if os.getenv("GITHUB_ACTIONS") == "true":
        clean = message.replace("\n", " | ")
        print(f"::error::{clean}", file=sys.stderr)
    else:
        print(f"ERROR: {message}", file=sys.stderr)


def _emit_warning(message: str) -> None:
    if os.getenv("GITHUB_ACTIONS") == "true":
        clean = message.replace("\n", " | ")
        print(f"::warning::{clean}")
    else:
        print(f"WARNING: {message}")


def main() -> int:
    try:
        return _run_pipeline()
    except Exception as exc:
        _emit_error(f"{type(exc).__name__}: {exc}")
        return 1


def _run_pipeline() -> int:
    args = parse_args()
    settings = load_settings(batch_count=args.batch_count, output_dir=args.output_dir)

    if args.sample:
        payload = load_sample_batch(args.sample)
        run_date = args.date or payload.get("run_date") or today_iso()
        payload["run_date"] = run_date
    else:
        run_date = args.date or today_iso()
        recent_topics: list[str] = []
        recent_typography: list[str] = []
        if not args.skip_cloud:
            try:
                recent_topics, recent_typography = fetch_recent_exclusions(settings)
            except Exception as exc:
                _emit_warning(f"Could not read 3-day deduplication history: {type(exc).__name__}: {exc}")
        payload = generate_batch_with_gemini(
            settings=settings,
            run_date=run_date,
            recent_topics=recent_topics,
            recent_typography=recent_typography,
        )

    issues = validate_batch(payload, strict=not args.no_strict)
    if issues:
        for issue in issues:
            _emit_warning(f"Validation: {issue}")

    run_dir = settings.output_dir / run_date
    run_dir.mkdir(parents=True, exist_ok=True)

    # Render PNG quote cards locally with Pillow ($0/month)
    image_paths = render_batch(payload, run_dir, extra_fonts_dir=settings.fonts_dir)

    json_path = run_dir / "social_posts.json"
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    guide_path = build_mobile_post_guide(payload, run_dir / "POST_GUIDE.txt")
    preview_path = build_preview_html(payload, image_paths, run_dir / "preview.html")

    rel_image_paths = {k: str(v.relative_to(run_dir).as_posix()) for k, v in image_paths.items()}
    csv_path = write_csv(run_dir / "social_posts.csv", payload, image_paths=rel_image_paths)

    drive_urls: dict[str, str] = {}
    folder_url = ""
    if not args.skip_cloud:
        drive_urls, folder_url = upload_batch_to_drive(
            settings,
            run_date,
            image_paths,
            extra_files=[guide_path, csv_path, json_path, preview_path],
        )
        if drive_urls:
            csv_path = write_csv(
                run_dir / "social_posts.csv",
                payload,
                image_paths=rel_image_paths,
                drive_urls=drive_urls,
            )
            print(f"Uploaded batch to Google Drive: {folder_url}")
        appended = append_batch_to_sheet(
            settings,
            payload,
            image_paths=image_paths,
            drive_urls=drive_urls,
        )
        if appended:
            print(f"Appended {appended} rows to Google Sheet '{settings.google_sheet_tab}'.")
        send_notifications(settings, payload, drive_urls=drive_urls, folder_url=folder_url)

    print(f"Done! Generated {len(image_paths)} quote posts for {run_date}:")
    print(f"  Images  : {run_dir / 'images'}")
    print(f"  Guide   : {guide_path}")
    print(f"  JSON    : {json_path}")
    print(f"  CSV     : {csv_path}")
    print(f"  Preview : {preview_path}")
    if folder_url:
        print(f"  Drive   : {folder_url}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
