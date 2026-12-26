from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .config import Settings
from .prompt_builder import build_daily_prompt

FENCE_RE = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.DOTALL)


def extract_json_object(raw_text: str) -> dict[str, Any]:
    """Parse raw LLM output that may or may not be wrapped in markdown fences."""
    text = raw_text.strip()
    if text.startswith("{"):
        return json.loads(text)

    match = FENCE_RE.search(text)
    if match:
        return json.loads(match.group(1))

    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return json.loads(text[start : end + 1])

    raise ValueError("Could not locate a valid JSON object in model output.")


def load_sample_batch(sample_path: Path) -> dict[str, Any]:
    return json.loads(sample_path.read_text(encoding="utf-8"))


def generate_batch_with_gemini(
    *,
    settings: Settings,
    run_date: str,
    recent_topics: list[str] | None = None,
    recent_typography: list[str] | None = None,
) -> dict[str, Any]:
    """Fetch daily grounded trends and generate structured quote posts via Gemini API."""
    if not settings.gemini_api_key:
        raise RuntimeError(
            "GEMINI_API_KEY is not set. Set it in .env / GitHub Secrets or run with --sample."
        )

    from google import genai
    from google.genai import types

    client = genai.Client(api_key=settings.gemini_api_key)
    prompt = build_daily_prompt(
        run_date=run_date,
        batch_count=settings.batch_count,
        recent_topics=recent_topics or [],
        recent_typography=recent_typography or [],
    )

    response = client.models.generate_content(
        model=settings.gemini_model,
        contents=prompt,
        config=types.GenerateContentConfig(
            tools=[types.Tool(google_search=types.GoogleSearch())],
            temperature=0.8,
        ),
    )

    raw_text = response.text or ""
    if not raw_text.strip():
        raise RuntimeError("Gemini returned an empty response.")

    payload = extract_json_object(raw_text)
    payload["run_date"] = run_date
    payload["batch_count"] = len(payload.get("daily_posts", []))
    return payload
