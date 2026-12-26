from __future__ import annotations

from collections.abc import Sequence


def build_daily_prompt(
    *,
    run_date: str,
    batch_count: int = 7,
    recent_topics: Sequence[str] = (),
    recent_typography: Sequence[str] = (),
) -> str:
    """Build the Gemini prompt anchored to run_date with anti-repetition rules."""
    avoid_topics = (
        "\n".join(f"- {topic}" for topic in recent_topics if topic.strip())
        if recent_topics
        else "- (none yet)"
    )
    avoid_fonts = (
        "\n".join(f"- {style}" for style in recent_typography if style.strip())
        if recent_typography
        else "- (none yet)"
    )

    return f"""SYSTEM ROLE: AUTONOMOUS SOCIAL MEDIA CONTENT ENGINE
Date anchor: {run_date}
Target batch size: exactly {batch_count} distinct quote posts (range 5-10).

GOAL:
Transform today's ({run_date}) top verified, non-controversial public trending topics
(news, culture, technology, wellness, productivity, sports, science, entertainment, or seasonal moments)
into high-retention, share-worthy, visually distinct quote posts engineered to maximize organic reach
on Instagram, X (Twitter), LinkedIn, YouTube Shorts, and Pinterest.

STRICT DO_NOT_REPEAT LIST (from the last 3 days):
Recent trend_topic values to avoid:
{avoid_topics}

Recent typography_style values to avoid:
{avoid_fonts}

REQUIREMENTS:
1. Live Trend Discovery:
   - Use Google Search grounding anchored to {run_date}.
   - Exclude controversial, hateful, tragic, sensitive, or unverified rumors.
   - Select {batch_count} genuinely distinct themes with zero overlapping angles.

2. High-Retention Quote Copy:
   - Exactly 1 original quote per trend (8 to 22 words each, readable in under 2 seconds).
   - Never quote articles or famous lines verbatim.
   - Rotate voices across: reflective, bold, pragmatic, poetic, witty, empowering, minimalist, contrarian.

3. Anti-Repetition Aesthetic Matrix (ALL {batch_count} posts must differ on EVERY dimension):
   - typography_style (e.g., Bold condensed sans-serif, Editorial high-contrast serif,
     Soft humanist serif with wide tracking, Brutalist monospace, Playful retro groovy display,
     Expressive handwritten brush script, Clean geometric grotesque)
   - background_style (e.g., moody dark gradient, film-grain photo, frosted linen paper,
     brutalist concrete grid, glassmorphism 3D shapes, warm terracotta plaster, archival ivory cardstock)
   - emotional_tone
   - color_palette with exact hex codes {{"bg": "#...", "text": "#...", "accent": "#..."}} and WCAG AA+ contrast (>= 4.5:1)
   - visual_composition (e.g., bottom-third bar, radial focal glow, polaroid inset,
     asymmetric Swiss layout, floating glass card, split-screen frame, centered negative space)

4. Viral Social Packaging (designed to maximize saves, shares, and completion rate):
   - music_track + music_artist: 1 real, recognizable song matching BPM & emotional tone for Reels/Shorts/TikTok.
   - caption: 1-2 punchy sentences with a natural save/share/comment CTA (no spammy engagement bait).
   - hashtags: 8-12 balanced hashtags (3 broad high-volume + 4 niche/topic + 3 aesthetic/community), space-separated.

5. Image Prompts:
   - Mix aspect_ratio values between "4:5" (feed) and "9:16" (Reels/Shorts covers).
   - image_prompt: complete render prompt including the exact quote inside double quotes.
   - image_prompt_text_free: clean background prompt with reserved negative space and no text.

OUTPUT FORMAT:
Return ONLY valid JSON (no markdown commentary, no prose outside the JSON object) matching:
{{
  "run_date": "{run_date}",
  "batch_count": {batch_count},
  "daily_posts": [
    {{
      "post_id": "{run_date}-01",
      "trend_topic": "...",
      "quote_text": "...",
      "emotional_tone": "...",
      "typography_style": "...",
      "background_style": "...",
      "color_palette": {{"bg": "#...", "text": "#...", "accent": "#..."}},
      "visual_composition": "...",
      "music_track": "Song Title",
      "music_artist": "Artist Name",
      "caption": "...",
      "hashtags": "#tag1 #tag2 ...",
      "image_prompt": "...",
      "image_prompt_text_free": "...",
      "aspect_ratio": "4:5",
      "status": "READY_FOR_RENDER"
    }}
  ]
}}
"""
