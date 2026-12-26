from __future__ import annotations

import csv
import io
import json
from pathlib import Path

import pytest
from PIL import Image

from src.dashboard import build_mobile_post_guide, build_preview_html
from src.generator import extract_json_object, load_sample_batch
from src.renderer import render_batch
from src.validator import batch_to_csv_string, contrast_ratio, validate_batch

SAMPLE_FILE = Path(__file__).resolve().parent.parent / "samples" / "2026-12-26.json"


def test_sample_batch_passes_strict_validation() -> None:
    payload = load_sample_batch(SAMPLE_FILE)
    issues = validate_batch(payload, strict=True)
    assert issues == []
    assert payload["batch_count"] == 7


def test_contrast_ratio_wcag() -> None:
    assert contrast_ratio("#000000", "#FFFFFF") == pytest.approx(21.0, rel=1e-2)
    assert contrast_ratio("#1B2A24", "#F4F6F2") >= 10.0


def test_validate_batch_catches_duplicates_and_low_contrast() -> None:
    payload = load_sample_batch(SAMPLE_FILE)
    payload["daily_posts"][1]["typography_style"] = payload["daily_posts"][0]["typography_style"]
    payload["daily_posts"][0]["color_palette"]["text"] = "#223322"
    issues = validate_batch(payload, strict=False)
    assert any("Duplicate typography_style" in msg for msg in issues)
    assert any("below WCAG AA" in msg for msg in issues)


def test_extract_json_from_fenced_markdown() -> None:
    sample = '```json\n{"run_date": "2026-12-26", "daily_posts": []}\n```'
    parsed = extract_json_object(sample)
    assert parsed["run_date"] == "2026-12-26"


def test_csv_export_rfc4180_roundtrip() -> None:
    payload = load_sample_batch(SAMPLE_FILE)
    csv_text = batch_to_csv_string(payload)
    rows = list(csv.DictReader(io.StringIO(csv_text)))
    assert len(rows) == 7
    assert rows[0]["post_id"] == "2026-12-26-01"
    assert rows[0]["color_bg"] == "#1B2A24"
    assert '"' in rows[0]["image_prompt"]


def test_render_batch_creates_correct_dimensions_and_preview(tmp_path: Path) -> None:
    payload = load_sample_batch(SAMPLE_FILE)
    rendered = render_batch(payload, tmp_path)
    assert len(rendered) == 7

    for post in payload["daily_posts"]:
        png_path = rendered[post["post_id"]]
        assert png_path.exists()
        with Image.open(png_path) as img:
            expected_size = (1080, 1920) if post["aspect_ratio"] == "9:16" else (1080, 1350)
            assert img.size == expected_size

    preview = build_preview_html(payload, rendered, tmp_path / "preview.html")
    html_text = preview.read_text(encoding="utf-8")
    assert "Autonomous Quote Studio" in html_text
    assert "Bitter Sweet Symphony" in html_text

    guide = build_mobile_post_guide(payload, tmp_path / "POST_GUIDE.txt")
    guide_text = guide.read_text(encoding="utf-8")
    assert "DAILY INSTAGRAM POST GUIDE" in guide_text
    assert "2026-12-26-01.png" in guide_text
    assert "Bitter Sweet Symphony — The Verve" in guide_text
    assert "#BoxingDayTest" in guide_text
