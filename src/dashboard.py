from __future__ import annotations

import html
from pathlib import Path
from typing import Any

from .validator import contrast_ratio


def build_preview_html(
    payload: dict[str, Any],
    image_paths: dict[str, Path],
    output_path: Path,
) -> Path:
    """Create a sleek standalone HTML review board with one-click copy buttons."""
    cards_html: list[str] = []
    for post in payload["daily_posts"]:
        pid = post["post_id"]
        palette = post["color_palette"]
        ratio = contrast_ratio(palette["bg"], palette["text"])
        img_rel = ""
        if pid in image_paths:
            img_rel = image_paths[pid].relative_to(output_path.parent).as_posix()

        music_full = f"{post['music_track']} — {post['music_artist']}"
        caption_pack = f"{post['caption']}\n\n{post['hashtags']}"

        cards_html.append(
            f"""
            <article class="card">
              <div class="media">
                <a href="{html.escape(img_rel)}" download="{html.escape(pid)}.png">
                  <img src="{html.escape(img_rel)}" alt="{html.escape(post['quote_text'])}" loading="lazy" />
                </a>
                <span class="badge">{html.escape(post['aspect_ratio'])}</span>
              </div>
              <div class="body">
                <div class="meta-row">
                  <span class="id">{html.escape(pid)}</span>
                  <span class="contrast">WCAG {ratio:.1f}:1</span>
                </div>
                <h2>{html.escape(post['trend_topic'])}</h2>
                <p class="quote">“{html.escape(post['quote_text'])}”</p>
                <div class="chips">
                  <span>{html.escape(post['emotional_tone'])}</span>
                  <span>{html.escape(post['typography_style'])}</span>
                </div>
                <div class="swatches">
                  <div class="swatch"><i style="background:{html.escape(palette['bg'])}"></i>{html.escape(palette['bg'])}</div>
                  <div class="swatch"><i style="background:{html.escape(palette['text'])}"></i>{html.escape(palette['text'])}</div>
                  <div class="swatch"><i style="background:{html.escape(palette['accent'])}"></i>{html.escape(palette['accent'])}</div>
                </div>
                <div class="field">
                  <label>🎵 Suggested Audio (Reels / Shorts / TikTok)</label>
                  <div class="copy-row">
                    <code>{html.escape(music_full)}</code>
                    <button onclick="copyText(this)" data-copy="{html.escape(music_full)}">Copy</button>
                  </div>
                </div>
                <div class="field">
                  <label>Caption</label>
                  <p class="small">{html.escape(post['caption'])}</p>
                  <button class="wide" onclick="copyText(this)" data-copy="{html.escape(caption_pack)}">Copy Caption + Hashtags</button>
                </div>
                <div class="field">
                  <label>Hashtags</label>
                  <p class="tags">{html.escape(post['hashtags'])}</p>
                  <button class="secondary" onclick="copyText(this)" data-copy="{html.escape(post['hashtags'])}">Copy Hashtags</button>
                </div>
              </div>
            </article>
            """
        )

    doc = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Daily Social Batch · {html.escape(payload['run_date'])}</title>
  <style>
    :root {{
      --bg: #0f1115;
      --surface: #171a21;
      --line: #272c38;
      --text: #f3f5f8;
      --muted: #a2aab8;
      --accent: #7aa2ff;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      background: var(--bg);
      color: var(--text);
      padding: 32px 24px 64px;
    }}
    header {{
      max-width: 1280px;
      margin: 0 auto 28px;
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: baseline;
      gap: 12px;
      border-bottom: 1px solid var(--line);
      padding-bottom: 18px;
    }}
    header h1 {{ margin: 0; font-size: 1.6rem; letter-spacing: -0.02em; }}
    header p {{ margin: 0; color: var(--muted); font-size: 0.92rem; }}
    .grid {{
      max-width: 1280px;
      margin: 0 auto;
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(360px, 1fr));
      gap: 24px;
    }}
    .card {{
      background: var(--surface);
      border: 1px solid var(--line);
      border-radius: 16px;
      overflow: hidden;
      display: flex;
      flex-direction: column;
    }}
    .media {{
      position: relative;
      background: #0a0b0e;
      aspect-ratio: 4 / 5;
      display: flex;
      align-items: center;
      justify-content: center;
      overflow: hidden;
    }}
    .media img {{
      width: 100%;
      height: 100%;
      object-fit: contain;
      display: block;
    }}
    .badge {{
      position: absolute;
      top: 12px;
      right: 12px;
      background: rgba(10, 12, 16, 0.78);
      color: #fff;
      font-size: 0.74rem;
      font-weight: 600;
      padding: 4px 10px;
      border-radius: 999px;
      border: 1px solid rgba(255,255,255,0.16);
    }}
    .body {{ padding: 18px; display: flex; flex-direction: column; gap: 12px; }}
    .meta-row {{ display: flex; justify-content: space-between; font-size: 0.76rem; color: var(--muted); }}
    .contrast {{ color: #6ee7b7; font-weight: 600; }}
    h2 {{ margin: 0; font-size: 1.05rem; }}
    .quote {{ margin: 0; font-size: 0.95rem; line-height: 1.45; color: #e6ebf2; }}
    .chips {{ display: flex; flex-wrap: wrap; gap: 6px; }}
    .chips span {{
      font-size: 0.72rem;
      padding: 4px 9px;
      border-radius: 999px;
      background: #222733;
      color: var(--muted);
    }}
    .swatches {{ display: flex; gap: 10px; flex-wrap: wrap; font-size: 0.74rem; color: var(--muted); }}
    .swatch {{ display: flex; align-items: center; gap: 6px; }}
    .swatch i {{ width: 14px; height: 14px; border-radius: 4px; border: 1px solid rgba(255,255,255,0.18); display: inline-block; }}
    .field label {{ display: block; font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); margin-bottom: 5px; }}
    .copy-row {{ display: flex; align-items: center; gap: 8px; }}
    .copy-row code {{
      flex: 1;
      background: #101319;
      border: 1px solid var(--line);
      padding: 7px 10px;
      border-radius: 8px;
      font-size: 0.82rem;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }}
    .small {{ margin: 0 0 8px; font-size: 0.84rem; line-height: 1.45; color: #cfd6e2; }}
    .tags {{ margin: 0 0 8px; font-size: 0.78rem; line-height: 1.45; color: var(--accent); }}
    button {{
      cursor: pointer;
      border: none;
      background: var(--accent);
      color: #091020;
      font-weight: 600;
      font-size: 0.78rem;
      padding: 7px 12px;
      border-radius: 8px;
    }}
    button.wide {{ width: 100%; }}
    button.secondary {{ background: #262c3a; color: var(--text); width: 100%; }}
    button.copied {{ background: #34d399; color: #052e16; }}
  </style>
</head>
<body>
  <header>
    <div>
      <h1>Autonomous Quote Studio · {html.escape(payload['run_date'])}</h1>
      <p>{payload['batch_count']} visually distinct posts · click any image to download PNG</p>
    </div>
    <p>Exports: <code>social_posts.json</code> · <code>social_posts.csv</code></p>
  </header>
  <main class="grid">
    {''.join(cards_html)}
  </main>
  <script>
    async function copyText(btn) {{
      const value = btn.getAttribute("data-copy") || "";
      try {{
        await navigator.clipboard.writeText(value);
        const old = btn.textContent;
        btn.textContent = "Copied!";
        btn.classList.add("copied");
        setTimeout(() => {{
          btn.textContent = old;
          btn.classList.remove("copied");
        }}, 1400);
      }} catch (err) {{
        alert("Copy failed — select manually.");
      }}
    }}
  </script>
</body>
</html>
"""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(doc, encoding="utf-8")
    return output_path


def build_mobile_post_guide(payload: dict[str, Any], output_path: Path) -> Path:
    """Create a plain-text mobile copy guide for easy Instagram posting from Google Drive."""
    lines = [
        f"DAILY INSTAGRAM POST GUIDE — {payload['run_date']} ({payload['batch_count']} posts)",
        "=" * 64,
        "How to post from mobile:",
        "1. Save the matching .png image from this Drive folder to your Photos.",
        "2. In Instagram, pick the recommended Audio track below.",
        "3. Copy & paste the Caption + Hashtags block for that post.",
        "",
    ]
    for post in payload["daily_posts"]:
        format_label = "Reels / Shorts Cover (9:16)" if post["aspect_ratio"] == "9:16" else "Instagram Feed (4:5)"
        lines.extend([
            "-" * 64,
            f"FILE   : {post['post_id']}.png  [{format_label}]",
            f"TREND  : {post['trend_topic']}",
            f"AUDIO  : {post['music_track']} — {post['music_artist']}",
            f"QUOTE  : {post['quote_text']}",
            "",
            "COPY CAPTION + HASHTAGS:",
            post["caption"],
            "",
            post["hashtags"],
            "",
        ])

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines), encoding="utf-8")
    return output_path
