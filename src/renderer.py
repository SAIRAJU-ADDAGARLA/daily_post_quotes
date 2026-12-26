from __future__ import annotations

import math
import random
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .validator import hex_to_rgb

# Cross-platform font lookup tables ordered by visual personality.
FONT_CANDIDATES: dict[str, list[str]] = {
    "condensed": [
        "FRADMCN.TTF",
        "72-CondensedBold.ttf",
        "ARIALNB.TTF",
        "impact.ttf",
        "LiberationSansNarrow-Bold.ttf",
        "DejaVuSansCondensed-Bold.ttf",
        "DejaVuSans-Bold.ttf",
    ],
    "editorial_serif": [
        "BOD_R.TTF",
        "BASKVILL.TTF",
        "georgia.ttf",
        "LiberationSerif-Regular.ttf",
        "DejaVuSerif.ttf",
    ],
    "humanist_serif": [
        "palai.ttf",
        "pala.ttf",
        "GARA.TTF",
        "BKANT.TTF",
        "LiberationSerif-Italic.ttf",
        "DejaVuSerif-Italic.ttf",
    ],
    "monospace": [
        "consolab.ttf",
        "72-Monospace-Bd.ttf",
        "courbd.ttf",
        "lucon.ttf",
        "LiberationMono-Bold.ttf",
        "DejaVuSansMono-Bold.ttf",
    ],
    "display": [
        "COOPBL.TTF",
        "BRLNSB.TTF",
        "ARLRDBD.TTF",
        "arialbd.ttf",
        "LiberationSans-Bold.ttf",
        "DejaVuSans-Bold.ttf",
    ],
    "script": [
        "segoesc.ttf",
        "segoescb.ttf",
        "Gabriola.ttf",
        "MTCORSVA.TTF",
        "georgiai.ttf",
        "LiberationSerif-BoldItalic.ttf",
        "DejaVuSerif-BoldItalic.ttf",
    ],
    "grotesque": [
        "GOTHICB.TTF",
        "segoeuib.ttf",
        "bahnschrift.ttf",
        "arialbd.ttf",
        "LiberationSans-Bold.ttf",
        "DejaVuSans-Bold.ttf",
    ],
    "ui_regular": [
        "segoeui.ttf",
        "calibri.ttf",
        "arial.ttf",
        "LiberationSans-Regular.ttf",
        "DejaVuSans.ttf",
    ],
    "ui_bold": [
        "segoeuib.ttf",
        "calibrib.ttf",
        "arialbd.ttf",
        "LiberationSans-Bold.ttf",
        "DejaVuSans-Bold.ttf",
    ],
    "ui_mono": [
        "consola.ttf",
        "cour.ttf",
        "LiberationMono-Regular.ttf",
        "DejaVuSansMono.ttf",
    ],
}

FONT_DIRS = [
    Path("assets/fonts"),
    Path(r"C:\Windows\Fonts"),
    Path("/usr/share/fonts/truetype/dejavu"),
    Path("/usr/share/fonts/truetype/liberation"),
    Path("/usr/share/fonts/truetype/noto"),
    Path("/usr/share/fonts/truetype"),
    Path("/usr/share/fonts"),
    Path("/System/Library/Fonts"),
    Path("/Library/Fonts"),
]


def _resolve_font_path(category: str, extra_fonts_dir: Path | None = None) -> Path | None:
    search_dirs: list[Path] = []
    if extra_fonts_dir:
        search_dirs.append(extra_fonts_dir)
    search_dirs.extend(FONT_DIRS)

    for candidate in FONT_CANDIDATES.get(category, FONT_CANDIDATES["grotesque"]):
        target_lower = candidate.lower()
        for directory in search_dirs:
            if not directory.exists():
                continue
            direct = directory / candidate
            if direct.is_file():
                return direct
            # Case-insensitive fallback scan inside directory only
            try:
                for entry in directory.iterdir():
                    if entry.is_file() and entry.name.lower() == target_lower:
                        return entry
            except OSError:
                continue
    return None


def load_font(category: str, size: int, extra_fonts_dir: Path | None = None) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    path = _resolve_font_path(category, extra_fonts_dir=extra_fonts_dir)
    if path is not None:
        try:
            return ImageFont.truetype(str(path), size=size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def _blend(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def _shift(color: tuple[int, int, int], delta: int) -> tuple[int, int, int]:
    return (
        max(0, min(255, color[0] + delta)),
        max(0, min(255, color[1] + delta)),
        max(0, min(255, color[2] + delta)),
    )


def _vertical_gradient(size: tuple[int, int], top: tuple[int, int, int], bottom: tuple[int, int, int]) -> Image.Image:
    w, h = size
    img = Image.new("RGB", (1, h))
    px = img.load()
    for y in range(h):
        px[0, y] = _blend(top, bottom, y / max(1, h - 1))
    return img.resize((w, h), Image.Resampling.BILINEAR)


def _add_grain(img: Image.Image, intensity: int = 12, seed: int = 42) -> Image.Image:
    """Add crisp monochromatic film/paper grain without requiring numpy."""
    rng = random.Random(seed)
    w, h = img.size
    small_w, small_h = max(1, w // 2), max(1, h // 2)
    noise = Image.new("L", (small_w, small_h))
    data = [128 + rng.randint(-intensity, intensity) for _ in range(small_w * small_h)]
    noise.putdata(data)
    noise = noise.resize((w, h), Image.Resampling.NEAREST)
    # Soft overlay blend via ImageChops-free fast alpha composite with tinted noise
    gray = Image.merge("RGB", (noise, noise, noise))
    return Image.blend(img, gray, alpha=0.06)


def _radial_glow(
    size: tuple[int, int],
    center: tuple[float, float],
    radius: float,
    color: tuple[int, int, int],
    alpha: int = 140,
) -> Image.Image:
    """Create a smooth radial glow RGBA overlay."""
    w, h = size
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    cx, cy = center
    steps = 18
    for i in range(steps, 0, -1):
        frac = i / steps
        r = radius * frac
        a = int(alpha * (1.0 - frac) ** 1.8)
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(*color, a))
    return overlay.filter(ImageFilter.GaussianBlur(radius=max(8, int(radius * 0.14))))


def _wrap_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    max_width: int,
    tracking: int = 0,
) -> list[str]:
    words = text.split()
    if not words:
        return []
    lines: list[str] = []
    current = words[0]
    for word in words[1:]:
        candidate = f"{current} {word}"
        if _measure_tracked(draw, candidate, font, tracking) <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines


def _measure_tracked(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    tracking: int = 0,
) -> float:
    if tracking == 0 or not text:
        bbox = draw.textbbox((0, 0), text, font=font)
        return float(bbox[2] - bbox[0])
    total = 0.0
    for ch in text:
        bbox = draw.textbbox((0, 0), ch, font=font)
        total += (bbox[2] - bbox[0]) + tracking
    return max(0.0, total - tracking)


def _draw_tracked(
    draw: ImageDraw.ImageDraw,
    xy: tuple[float, float],
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    fill: tuple[int, int, int] | tuple[int, int, int, int],
    tracking: int = 0,
) -> None:
    x, y = xy
    if tracking == 0:
        draw.text((x, y), text, font=font, fill=fill)
        return
    cursor_x = x
    for ch in text:
        draw.text((cursor_x, y), ch, font=font, fill=fill)
        bbox = draw.textbbox((0, 0), ch, font=font)
        cursor_x += (bbox[2] - bbox[0]) + tracking


def _fit_quote_block(
    draw: ImageDraw.ImageDraw,
    text: str,
    category: str,
    max_width: int,
    max_height: int,
    start_size: int = 76,
    min_size: int = 34,
    line_spacing: float = 1.26,
    tracking: int = 0,
    extra_fonts_dir: Path | None = None,
) -> tuple[ImageFont.FreeTypeFont | ImageFont.ImageFont, list[str], int]:
    """Find the largest font size that fits cleanly inside (max_width, max_height)."""
    for size in range(start_size, min_size - 1, -2):
        font = load_font(category, size, extra_fonts_dir=extra_fonts_dir)
        lines = _wrap_text(draw, text, font, max_width, tracking=tracking)
        line_h = int(size * line_spacing)
        total_h = line_h * len(lines)
        if total_h <= max_height and all(_measure_tracked(draw, ln, font, tracking) <= max_width for ln in lines):
            return font, lines, line_h
    font = load_font(category, min_size, extra_fonts_dir=extra_fonts_dir)
    lines = _wrap_text(draw, text, font, max_width, tracking=tracking)
    return font, lines, int(min_size * line_spacing)


def _draw_music_icon(
    draw: ImageDraw.ImageDraw,
    x: float,
    y: float,
    size: int,
    color: tuple[int, int, int, int],
) -> None:
    """Draw a crisp vector beamed eighth-note icon (font-independent across OSes)."""
    r = max(2, int(size * 0.16))
    # Two noteheads
    draw.ellipse((x, y + size - 2 * r, x + 2.4 * r, y + size), fill=color)
    draw.ellipse((x + size * 0.56, y + size - 2.6 * r, x + size * 0.56 + 2.4 * r, y + size - 0.6 * r), fill=color)
    # Two vertical stems
    stem_w = max(2, size // 9)
    sx1 = x + 2.1 * r
    sx2 = x + size * 0.56 + 2.1 * r
    draw.line((sx1, y + size - r, sx1, y + r * 0.7), fill=color, width=stem_w)
    draw.line((sx2, y + size - 1.6 * r, sx2, y + r * 0.2), fill=color, width=stem_w)
    # Top diagonal beam
    draw.line((sx1 - 1, y + r * 0.8, sx2 + 1, y + r * 0.3), fill=color, width=max(3, size // 6))


def _draw_footer_meta(
    draw: ImageDraw.ImageDraw,
    w: int,
    h: int,
    post: dict[str, Any],
    text_color: tuple[int, int, int],
    accent_color: tuple[int, int, int],
    extra_fonts_dir: Path | None = None,
    margin_x: int = 72,
    bottom_y: int | None = None,
    align: str = "between",
) -> None:
    """Subtle tasteful footer with vector music icon, track info, and post ID."""
    y = bottom_y if bottom_y is not None else h - 76
    meta_font = load_font("ui_regular", 21, extra_fonts_dir=extra_fonts_dir)
    label_font = load_font("ui_mono", 19, extra_fonts_dir=extra_fonts_dir)

    music_label = f"{post['music_track']} — {post['music_artist']}"
    if len(music_label) > 54:
        music_label = music_label[:51].rstrip() + "..."
    tag_label = post["post_id"]

    soft_text = (*text_color, 195)
    soft_accent = (*accent_color, 240)
    icon_size = 18
    icon_gap = 12

    if align == "center":
        mw = _measure_tracked(draw, music_label, meta_font)
        total_w = icon_size + icon_gap + mw
        start_x = (w - total_w) / 2
        _draw_music_icon(draw, start_x, y + 4, icon_size, soft_accent)
        draw.text((start_x + icon_size + icon_gap, y), music_label, font=meta_font, fill=soft_text)
    else:
        _draw_music_icon(draw, margin_x, y + 4, icon_size, soft_accent)
        draw.text((margin_x + icon_size + icon_gap, y), music_label, font=meta_font, fill=soft_text)
        tw = _measure_tracked(draw, tag_label, label_font)
        draw.text((w - margin_x - tw, y + 2), tag_label, font=label_font, fill=soft_accent)


def _smart_truncate(text: str, limit: int = 28) -> str:
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0].rstrip(" ,;:-")
    return f"{cut}…" if cut else text[:limit].rstrip() + "…"


def _pick_typography_category(typography_style: str) -> str:
    lower = typography_style.lower()
    if "mono" in lower or "brutalist" in lower:
        return "monospace"
    if "script" in lower or "brush" in lower or "handwritten" in lower:
        return "script"
    if "condensed" in lower:
        return "condensed"
    if "humanist" in lower:
        return "humanist_serif"
    if "serif" in lower or "editorial" in lower:
        return "editorial_serif"
    if "groovy" in lower or "retro" in lower or "display" in lower or "playful" in lower:
        return "display"
    return "grotesque"


def _pick_layout(composition: str, index: int) -> str:
    lower = composition.lower()
    if "bottom-third" in lower or "caption bar" in lower:
        return "bottom_bar"
    if "radial" in lower or "ringed" in lower:
        return "radial_cosmos"
    if "polaroid" in lower or "inset" in lower:
        return "polaroid_inset"
    if "swiss" in lower or "asymmetric" in lower:
        return "swiss_brutalist"
    if "glass" in lower or "modal" in lower or "translucent" in lower:
        return "glass_card"
    if "split-screen" in lower or "split" in lower:
        return "split_terracotta"
    if "rule" in lower or "centered negative" in lower:
        return "archival_minimal"
    cycle = [
        "bottom_bar",
        "radial_cosmos",
        "polaroid_inset",
        "swiss_brutalist",
        "glass_card",
        "split_terracotta",
        "archival_minimal",
    ]
    return cycle[index % len(cycle)]


def _render_bottom_bar(
    size: tuple[int, int],
    post: dict[str, Any],
    bg: tuple[int, int, int],
    fg: tuple[int, int, int],
    accent: tuple[int, int, int],
    seed: int,
    extra_fonts_dir: Path | None,
) -> Image.Image:
    w, h = size
    # Atmospheric moody horizon / stadium mist scene
    top_sky = _shift(bg, 38)
    mid_mist = _shift(bg, 68)
    turf_dark = _shift(bg, -12)
    img = _vertical_gradient(size, top_sky, turf_dark).convert("RGBA")

    # Soft stadium floodlight glow near horizon
    img = Image.alpha_composite(img, _radial_glow(size, (w * 0.5, h * 0.42), w * 0.62, mid_mist, alpha=155))
    img = Image.alpha_composite(img, _radial_glow(size, (w * 0.22, h * 0.20), w * 0.36, accent, alpha=65))
    img = Image.alpha_composite(img, _radial_glow(size, (w * 0.80, h * 0.18), w * 0.30, accent, alpha=50))

    horizon_y = int(h * 0.50)
    # Composite subtle atmospheric overlays properly via alpha_composite
    fx_layer = Image.new("RGBA", size, (0, 0, 0, 0))
    fdraw = ImageDraw.Draw(fx_layer)

    # Subtle stadium turf stripes in perspective
    for i in range(6):
        y0 = horizon_y + int((i / 6) ** 1.35 * (h - horizon_y))
        y1 = horizon_y + int(((i + 1) / 6) ** 1.35 * (h - horizon_y))
        shade = (255, 255, 255, 10) if i % 2 == 0 else (0, 0, 0, 18)
        fdraw.rectangle((0, y0, w, y1), fill=shade)

    # Subtle soft pitch strip glow & crease
    fdraw.polygon(
        [(w * 0.43, horizon_y + 6), (w * 0.57, horizon_y + 6), (w * 0.68, int(h * 0.58)), (w * 0.32, int(h * 0.58))],
        fill=(*accent, 34),
    )

    # Delicate cinematic rain streaks (kept below kicker text)
    rng = random.Random(seed)
    for _ in range(75):
        rx = rng.randint(0, w)
        ry = rng.randint(140, horizon_y + 40)
        length = rng.randint(24, 58)
        fdraw.line((rx, ry, rx - 9, ry + length), fill=(*fg, 30), width=1)

    img = Image.alpha_composite(img, fx_layer)

    # Soft bottom-third caption bar properly composited
    bar_top = int(h * 0.55)
    bar_layer = Image.new("RGBA", size, (0, 0, 0, 0))
    bdraw = ImageDraw.Draw(bar_layer)
    bdraw.rectangle((0, bar_top, w, h), fill=(*bg, 232))
    bdraw.line((0, bar_top, w, bar_top), fill=(*accent, 110), width=2)
    bdraw.rectangle((72, bar_top + 48, 220, bar_top + 54), fill=(*accent, 255))
    img = Image.alpha_composite(img, bar_layer)

    draw = ImageDraw.Draw(img)

    # Tiny minimalist top editorial tag
    kicker_font = load_font("ui_mono", 22, extra_fonts_dir=extra_fonts_dir)
    kicker = post["trend_topic"].upper()
    kw = _measure_tracked(draw, kicker, kicker_font, tracking=3)
    _draw_tracked(draw, ((w - kw) / 2, 78), kicker, kicker_font, (*accent, 235), tracking=3)

    font_cat = _pick_typography_category(post["typography_style"])
    font, lines, line_h = _fit_quote_block(
        draw,
        post["quote_text"],
        font_cat,
        max_width=w - 144,
        max_height=h - bar_top - 220,
        start_size=78,
        min_size=40,
        line_spacing=1.20,
        extra_fonts_dir=extra_fonts_dir,
    )
    text_y = bar_top + 96
    for line in lines:
        draw.text((72, text_y), line, font=font, fill=(*fg, 255))
        text_y += line_h

    _draw_footer_meta(draw, w, h, post, fg, accent, extra_fonts_dir=extra_fonts_dir)
    return _add_grain(img.convert("RGB"), intensity=18, seed=seed)


def _render_radial_cosmos(
    size: tuple[int, int],
    post: dict[str, Any],
    bg: tuple[int, int, int],
    fg: tuple[int, int, int],
    accent: tuple[int, int, int],
    seed: int,
    extra_fonts_dir: Path | None,
) -> Image.Image:
    w, h = size
    img = _vertical_gradient(size, bg, _shift(bg, 14)).convert("RGBA")

    planet_cx, planet_cy = w * 0.5, h * 0.29
    img = Image.alpha_composite(img, _radial_glow(size, (planet_cx, planet_cy), w * 0.55, accent, alpha=110))
    img = Image.alpha_composite(img, _radial_glow(size, (planet_cx, planet_cy), w * 0.22, fg, alpha=60))

    star_layer = Image.new("RGBA", size, (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(star_layer)
    rng = random.Random(seed)
    # Crisp starfield (kept sparser inside central quote zone for clean legibility)
    for _ in range(180):
        sx = rng.randint(24, w - 24)
        sy = rng.randint(24, h - 24)
        if int(h * 0.48) <= sy <= int(h * 0.80) and 90 <= sx <= w - 90:
            continue
        r = rng.choice([1, 1, 1, 2])
        a = rng.randint(75, 225)
        sdraw.ellipse((sx - r, sy - r, sx + r, sy + r), fill=(*fg, a))
    img = Image.alpha_composite(img, star_layer)

    draw = ImageDraw.Draw(img)

    # Minimal delicate Saturn orbit ring (nearly edge-on!)
    ring_rx, ring_ry = 205, 22
    draw.ellipse(
        (planet_cx - ring_rx, planet_cy - ring_ry, planet_cx + ring_rx, planet_cy + ring_ry),
        outline=(*accent, 210),
        width=3,
    )
    draw.ellipse(
        (planet_cx - ring_rx + 18, planet_cy - ring_ry + 5, planet_cx + ring_rx - 18, planet_cy + ring_ry - 5),
        outline=(*fg, 130),
        width=1,
    )
    # Planet sphere
    pr = 62
    draw.ellipse((planet_cx - pr, planet_cy - pr, planet_cx + pr, planet_cy + pr), fill=(*_blend(accent, bg, 0.35), 255))
    draw.ellipse((planet_cx - pr + 8, planet_cy - pr + 6, planet_cx + pr - 16, planet_cy + pr - 18), fill=(*_blend(fg, accent, 0.5), 145))
    # Front arc of the rings
    draw.arc(
        (planet_cx - ring_rx, planet_cy - ring_ry, planet_cx + ring_rx, planet_cy + ring_ry),
        start=0,
        end=180,
        fill=(*fg, 220),
        width=3,
    )
    # Titan moon due north!
    tx, ty = planet_cx + 12, planet_cy - 122
    draw.ellipse((tx - 24, ty - 24, tx + 24, ty + 24), fill=(*accent, 55))
    draw.ellipse((tx - 11, ty - 11, tx + 11, ty + 11), fill=(*fg, 255))

    # Subtle vertical axis tick
    draw.line((planet_cx, planet_cy + 145, planet_cx, planet_cy + 255), fill=(*accent, 110), width=2)

    font_cat = _pick_typography_category(post["typography_style"])
    font, lines, line_h = _fit_quote_block(
        draw,
        post["quote_text"],
        font_cat,
        max_width=w - 170,
        max_height=int(h * 0.34),
        start_size=72,
        min_size=38,
        line_spacing=1.34,
        extra_fonts_dir=extra_fonts_dir,
    )
    block_h = line_h * len(lines)
    y = int(h * 0.58) - block_h // 4
    for line in lines:
        lw = _measure_tracked(draw, line, font)
        draw.text(((w - lw) / 2, y), line, font=font, fill=(*fg, 255))
        y += line_h

    # Small poetic sub-label
    sub_font = load_font("ui_mono", 20, extra_fonts_dir=extra_fonts_dir)
    sub = post["emotional_tone"].upper()
    sw = _measure_tracked(draw, sub, sub_font, tracking=5)
    _draw_tracked(draw, ((w - sw) / 2, y + 48), sub, sub_font, (*accent, 210), tracking=5)

    _draw_footer_meta(draw, w, h, post, fg, accent, extra_fonts_dir=extra_fonts_dir, align="center", bottom_y=h - 92)
    return _add_grain(img.convert("RGB"), intensity=10, seed=seed)


def _render_polaroid_inset(
    size: tuple[int, int],
    post: dict[str, Any],
    bg: tuple[int, int, int],
    fg: tuple[int, int, int],
    accent: tuple[int, int, int],
    seed: int,
    extra_fonts_dir: Path | None,
) -> Image.Image:
    w, h = size
    img = _vertical_gradient(size, _shift(bg, 8), _shift(bg, -8)).convert("RGBA")

    # Soft diagonal window shadow bands
    shadow_layer = Image.new("RGBA", size, (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow_layer)
    sdraw.polygon([(0, 0), (w * 0.42, 0), (w * 0.12, h), (0, h)], fill=(*fg, 14))
    sdraw.polygon([(w * 0.65, 0), (w, 0), (w, h * 0.55), (w * 0.40, h * 0.55)], fill=(*fg, 10))
    img = Image.alpha_composite(img, shadow_layer.filter(ImageFilter.GaussianBlur(radius=28)))

    # Polaroid frame dimensions
    card_w, card_h = int(w * 0.72), int(h * 0.46)
    card_x = (w - card_w) // 2
    card_y = 104

    # Soft drop shadow behind Polaroid
    drop = Image.new("RGBA", size, (0, 0, 0, 0))
    ddraw = ImageDraw.Draw(drop)
    ddraw.rounded_rectangle((card_x + 10, card_y + 18, card_x + card_w + 10, card_y + card_h + 18), radius=4, fill=(*fg, 40))
    img = Image.alpha_composite(img, drop.filter(ImageFilter.GaussianBlur(radius=20)))

    draw = ImageDraw.Draw(img, "RGBA")
    draw.rectangle((card_x, card_y, card_x + card_w, card_y + card_h), fill=(252, 253, 254, 255))

    # Inner winter pine / serene snow scene inside the Polaroid
    pad = 30
    ix0, iy0 = card_x + pad, card_y + pad
    ix1, iy1 = card_x + card_w - pad, card_y + card_h - 92
    iw, ih = ix1 - ix0, iy1 - iy0

    photo = _vertical_gradient((iw, ih), _blend(bg, accent, 0.32), _blend(bg, (255, 255, 255), 0.7)).convert("RGBA")
    pdraw = ImageDraw.Draw(photo, "RGBA")

    # Layered minimalist snow hills
    pdraw.ellipse((-iw * 0.2, ih * 0.62, iw * 0.9, ih * 1.4), fill=(*_blend(accent, (255, 255, 255), 0.55), 255))
    pdraw.ellipse((iw * 0.25, ih * 0.56, iw * 1.35, ih * 1.35), fill=(*_blend(accent, (255, 255, 255), 0.38), 255))

    # Minimalist pine silhouettes
    tree_specs = [(0.24, 0.76, 130), (0.37, 0.80, 175), (0.74, 0.75, 145)]
    for fx, fy, th in tree_specs:
        tx, ty = int(iw * fx), int(ih * fy)
        for layer in range(3):
            lh = int(th * 0.45)
            lw = int(th * (0.30 + layer * 0.14))
            top_y = ty - th + int(layer * th * 0.22)
            pdraw.polygon([(tx, top_y), (tx - lw, top_y + lh), (tx + lw, top_y + lh)], fill=(*fg, 210))
            # Soft snow cap highlight
            pdraw.polygon([(tx, top_y), (tx - int(lw * 0.55), top_y + int(lh * 0.48)), (tx + int(lw * 0.55), top_y + int(lh * 0.48))], fill=(242, 247, 250, 190))

    # Falling snowflakes
    rng = random.Random(seed)
    for _ in range(55):
        fx = rng.randint(0, iw)
        fy = rng.randint(0, ih)
        r = rng.choice([2, 2, 3, 4])
        pdraw.ellipse((fx - r, fy - r, fx + r, fy + r), fill=(255, 255, 255, rng.randint(120, 230)))

    img.paste(photo, (ix0, iy0), photo)

    # Polaroid caption line (smart word-boundary truncation)
    cap_font = load_font("ui_mono", 20, extra_fonts_dir=extra_fonts_dir)
    cap_text = f"{post['post_id']}  ·  {_smart_truncate(post['trend_topic'], 32)}"
    draw.text((ix0, iy1 + 26), cap_text, font=cap_font, fill=(*accent, 230))

    # Generous lower quote margin (zero extra tracking so italic ligatures stay natural)
    font_cat = _pick_typography_category(post["typography_style"])
    quote_top = card_y + card_h + 76
    font, lines, line_h = _fit_quote_block(
        draw,
        post["quote_text"],
        font_cat,
        max_width=w - 176,
        max_height=h - quote_top - 130,
        start_size=58,
        min_size=34,
        line_spacing=1.34,
        tracking=0,
        extra_fonts_dir=extra_fonts_dir,
    )
    y = quote_top
    for line in lines:
        lw = _measure_tracked(draw, line, font, tracking=0)
        draw.text(((w - lw) / 2, y), line, font=font, fill=(*fg, 255))
        y += line_h

    _draw_footer_meta(draw, w, h, post, fg, accent, extra_fonts_dir=extra_fonts_dir, align="center", bottom_y=h - 72)
    return _add_grain(img.convert("RGB"), intensity=11, seed=seed)


def _render_swiss_brutalist(
    size: tuple[int, int],
    post: dict[str, Any],
    bg: tuple[int, int, int],
    fg: tuple[int, int, int],
    accent: tuple[int, int, int],
    seed: int,
    extra_fonts_dir: Path | None,
) -> Image.Image:
    w, h = size
    img = Image.new("RGBA", size, (*bg, 255))
    draw = ImageDraw.Draw(img, "RGBA")

    # Crisp architectural grid lines
    step = 90
    for gx in range(0, w, step):
        draw.line((gx, 0, gx, h), fill=(*fg, 20), width=1)
    for gy in range(0, h, step):
        draw.line((0, gy, w, gy), fill=(*fg, 20), width=1)

    # Bold Swiss signal-orange vertical stripe along left edge
    draw.rectangle((48, 72, 70, h - 140), fill=(*accent, 255))

    # Top index header bar
    idx_num = post["post_id"].split("-")[-1]
    big_num_font = load_font("monospace", 84, extra_fonts_dir=extra_fonts_dir)
    draw.text((112, 76), idx_num, font=big_num_font, fill=(*accent, 255))

    meta_font = load_font("ui_mono", 22, extra_fonts_dir=extra_fonts_dir)
    draw.text((112, 178), f"// {post['trend_topic'].upper()}", font=meta_font, fill=(*fg, 185))
    draw.line((112, 226, w - 84, 226), fill=(*fg, 70), width=2)

    # Asymmetric left-aligned brutalist monospace quote
    font_cat = _pick_typography_category(post["typography_style"])
    font, lines, line_h = _fit_quote_block(
        draw,
        post["quote_text"],
        font_cat,
        max_width=w - 220,
        max_height=int(h * 0.50),
        start_size=62,
        min_size=36,
        line_spacing=1.30,
        extra_fonts_dir=extra_fonts_dir,
    )
    y = int(h * 0.31)
    for line in lines:
        draw.text((112, y), line, font=font, fill=(*fg, 255))
        y += line_h

    # Sharp geometric accent square motif in bottom right
    draw.rectangle((w - 178, h - 252, w - 84, h - 158), outline=(*accent, 230), width=3)
    draw.rectangle((w - 150, h - 224, w - 112, h - 186), fill=(*accent, 230))

    # Tone label
    draw.text((112, h - 210), f"TONE: {post['emotional_tone'].upper()}", font=meta_font, fill=(*fg, 165))
    draw.line((48, h - 116, w - 48, h - 116), fill=(*fg, 45), width=2)

    _draw_footer_meta(draw, w, h, post, fg, accent, extra_fonts_dir=extra_fonts_dir, margin_x=48, bottom_y=h - 82)
    return _add_grain(img.convert("RGB"), intensity=14, seed=seed)


def _render_glass_card(
    size: tuple[int, int],
    post: dict[str, Any],
    bg: tuple[int, int, int],
    fg: tuple[int, int, int],
    accent: tuple[int, int, int],
    seed: int,
    extra_fonts_dir: Path | None,
) -> Image.Image:
    w, h = size
    img = _vertical_gradient(size, _shift(bg, 6), _blend(bg, accent, 0.16)).convert("RGBA")

    # Soft 3D-like pastel floating orbs
    lilac = _blend(accent, (155, 130, 210), 0.55)
    peach = _blend(accent, (250, 195, 145), 0.50)
    orbs = [
        ((w * 0.18, h * 0.22), 230, accent, 170),
        ((w * 0.85, h * 0.30), 260, lilac, 150),
        ((w * 0.25, h * 0.78), 270, peach, 175),
        ((w * 0.80, h * 0.75), 210, accent, 140),
    ]
    for center, radius, col, alpha in orbs:
        img = Image.alpha_composite(img, _radial_glow(size, center, radius, col, alpha=alpha))

    # Crisp soft floating spheres peeking behind glass
    sphere_layer = Image.new("RGBA", size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(sphere_layer)
    sd.ellipse((w * 0.62, h * 0.15, w * 0.62 + 230, h * 0.15 + 230), fill=(*accent, 215))
    sd.ellipse((w * 0.08, h * 0.66, w * 0.08 + 210, h * 0.66 + 210), fill=(*lilac, 200))
    img = Image.alpha_composite(img, sphere_layer.filter(ImageFilter.GaussianBlur(radius=4)))

    # Centered frosted glass card
    card_w, card_h = int(w * 0.84), int(h * 0.50)
    cx0 = (w - card_w) // 2
    cy0 = (h - card_h) // 2 - 20
    cx1, cy1 = cx0 + card_w, cy0 + card_h

    # Subtle ambient card shadow
    shadow = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle((cx0, cy0 + 26, cx1, cy1 + 26), radius=52, fill=(*fg, 36))
    img = Image.alpha_composite(img, shadow.filter(ImageFilter.GaussianBlur(radius=30)))

    # True blurred backdrop inside the rounded glass card!
    blurred_bg = img.filter(ImageFilter.GaussianBlur(radius=24))
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((cx0, cy0, cx1, cy1), radius=52, fill=255)
    img.paste(blurred_bg, (0, 0), mask)

    # Crisp translucent glass sheen composited via alpha_composite
    glass_layer = Image.new("RGBA", size, (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glass_layer)
    gdraw.rounded_rectangle((cx0, cy0, cx1, cy1), radius=52, fill=(255, 255, 255, 118), outline=(255, 255, 255, 235), width=3)
    img = Image.alpha_composite(img, glass_layer)

    draw = ImageDraw.Draw(img)

    # Small pill tag at top inside card
    pill_font = load_font("ui_bold", 20, extra_fonts_dir=extra_fonts_dir)
    pill_text = post["emotional_tone"].upper()
    pw = int(_measure_tracked(draw, pill_text, pill_font, tracking=2)) + 52
    px0 = (w - pw) // 2
    py0 = cy0 + 58
    draw.rounded_rectangle((px0, py0, px0 + pw, py0 + 46), radius=23, fill=(*accent, 42), outline=(*accent, 140), width=2)
    _draw_tracked(draw, (px0 + 26, py0 + 11), pill_text, pill_font, (*fg, 230), tracking=2)

    font_cat = _pick_typography_category(post["typography_style"])
    font, lines, line_h = _fit_quote_block(
        draw,
        post["quote_text"],
        font_cat,
        max_width=card_w - 110,
        max_height=card_h - 240,
        start_size=64,
        min_size=36,
        line_spacing=1.26,
        extra_fonts_dir=extra_fonts_dir,
    )
    block_h = line_h * len(lines)
    y = cy0 + (card_h - block_h) // 2 + 24
    for line in lines:
        lw = _measure_tracked(draw, line, font)
        draw.text(((w - lw) / 2, y), line, font=font, fill=(*fg, 255))
        y += line_h

    _draw_footer_meta(draw, w, h, post, fg, accent, extra_fonts_dir=extra_fonts_dir, align="center", bottom_y=h - 90)
    return img.convert("RGB")


def _render_split_terracotta(
    size: tuple[int, int],
    post: dict[str, Any],
    bg: tuple[int, int, int],
    fg: tuple[int, int, int],
    accent: tuple[int, int, int],
    seed: int,
    extra_fonts_dir: Path | None,
) -> Image.Image:
    w, h = size
    split_y = int(h * 0.43)
    img = Image.new("RGBA", size, (*bg, 255))

    # Top warm sunlit panel with stylized amber bottle + botanical leaf shadow motif
    top_bg = _blend(fg, accent, 0.48)
    top_grad = _vertical_gradient((w, split_y), _shift(top_bg, 16), _shift(top_bg, -12)).convert("RGBA")

    # Silky sunlit window diagonal beam properly alpha-composited
    beam = Image.new("RGBA", (w, split_y), (0, 0, 0, 0))
    ImageDraw.Draw(beam).polygon(
        [(w * 0.14, 0), (w * 0.68, 0), (w * 0.90, split_y), (w * 0.24, split_y)],
        fill=(255, 248, 232, 68),
    )
    top_grad = Image.alpha_composite(top_grad, beam.filter(ImageFilter.GaussianBlur(radius=8)))

    still_life = Image.new("RGBA", (w, split_y), (0, 0, 0, 0))
    tdraw = ImageDraw.Draw(still_life)

    # Minimalist amber fragrance bottle still life (echoing sensory theme)
    bx0, by0, bx1, by1 = int(w * 0.37), int(split_y * 0.34), int(w * 0.63), int(split_y * 0.88)
    tdraw.rounded_rectangle((bx0, by0, bx1, by1), radius=24, fill=(*_blend(bg, accent, 0.22), 240))
    tdraw.rectangle((int(w * 0.45), by0 - 44, int(w * 0.55), by0 + 10), fill=(*_shift(bg, -20), 255))
    tdraw.rectangle((int(w * 0.42), by0 - 76, int(w * 0.58), by0 - 38), fill=(*_shift(bg, -34), 255))
    # Subtle glass highlight
    tdraw.rounded_rectangle((bx0 + 22, by0 + 30, bx0 + 44, by1 - 36), radius=10, fill=(255, 244, 224, 105))
    # Cream label band
    tdraw.rectangle((bx0 + 18, by0 + 96, bx1 - 18, by1 - 74), fill=(*fg, 242))
    tdraw.line((bx0 + 42, by0 + 132, bx1 - 42, by0 + 132), fill=(*bg, 180), width=3)
    tdraw.line((bx0 + 64, by0 + 156, bx1 - 64, by0 + 156), fill=(*bg, 120), width=2)

    # Stylized botanical branch arcing into upper right
    stem_pts = [(w + 10, split_y * 0.14), (w * 0.82, split_y * 0.34), (w * 0.68, split_y * 0.62)]
    tdraw.line(stem_pts, fill=(*bg, 190), width=5)
    for lx, ly in [(w * 0.86, split_y * 0.24), (w * 0.78, split_y * 0.40), (w * 0.73, split_y * 0.54)]:
        tdraw.ellipse((lx - 42, ly - 16, lx + 42, ly + 16), fill=(*bg, 170))

    top_grad = Image.alpha_composite(top_grad, still_life)
    img.paste(top_grad, (0, 0), top_grad)

    # Dappled botanical shadow wash on lower terracotta plaster panel
    shadow = Image.new("RGBA", size, (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow)
    for i in range(6):
        ang = -0.5 + i * 0.18
        cx = int(w * (0.12 + i * 0.08))
        cy = split_y + int(h * 0.08 + (i % 2) * 55)
        rx, ry = 95, 28
        pts = []
        for k in range(18):
            t = 2 * math.pi * k / 18
            px = rx * math.cos(t)
            py = ry * math.sin(t)
            pts.append((cx + px * math.cos(ang) - py * math.sin(ang), cy + px * math.sin(ang) + py * math.cos(ang)))
        sdraw.polygon(pts, fill=(*accent, 32))
    img = Image.alpha_composite(img, shadow.filter(ImageFilter.GaussianBlur(radius=16)))

    draw = ImageDraw.Draw(img, "RGBA")
    draw.line((0, split_y, w, split_y), fill=(*accent, 190), width=4)

    font_cat = _pick_typography_category(post["typography_style"])
    font, lines, line_h = _fit_quote_block(
        draw,
        post["quote_text"],
        font_cat,
        max_width=w - 150,
        max_height=h - split_y - 210,
        start_size=64,
        min_size=36,
        line_spacing=1.36,
        extra_fonts_dir=extra_fonts_dir,
    )
    block_h = line_h * len(lines)
    y = split_y + (h - split_y - 90 - block_h) // 2
    for line in lines:
        lw = _measure_tracked(draw, line, font)
        draw.text(((w - lw) / 2, y), line, font=font, fill=(*fg, 255))
        y += line_h

    _draw_footer_meta(draw, w, h, post, fg, accent, extra_fonts_dir=extra_fonts_dir)
    return _add_grain(img.convert("RGB"), intensity=16, seed=seed)


def _render_archival_minimal(
    size: tuple[int, int],
    post: dict[str, Any],
    bg: tuple[int, int, int],
    fg: tuple[int, int, int],
    accent: tuple[int, int, int],
    seed: int,
    extra_fonts_dir: Path | None,
) -> Image.Image:
    w, h = size
    img = _vertical_gradient(size, _shift(bg, 4), _shift(bg, -6)).convert("RGBA")
    draw = ImageDraw.Draw(img, "RGBA")

    # Crisp museum-grade inset hairline frame
    m = 56
    draw.rectangle((m, m, w - m, h - m), outline=(*accent, 175), width=2)
    draw.rectangle((m + 14, m + 14, w - m - 14, h - m - 14), outline=(*accent, 65), width=1)

    # Top centered index tag
    top_font = load_font("ui_mono", 22, extra_fonts_dir=extra_fonts_dir)
    kicker = f"EDITION {post['post_id'].split('-')[-1]}"
    kw = _measure_tracked(draw, kicker, top_font, tracking=5)
    _draw_tracked(draw, ((w - kw) / 2, m + 88), kicker, top_font, (*accent, 235), tracking=5)

    font_cat = _pick_typography_category(post["typography_style"])
    font, lines, line_h = _fit_quote_block(
        draw,
        post["quote_text"],
        font_cat,
        max_width=w - 250,
        max_height=int(h * 0.44),
        start_size=74,
        min_size=38,
        line_spacing=1.28,
        extra_fonts_dir=extra_fonts_dir,
    )
    block_h = line_h * len(lines)
    start_y = (h - block_h) // 2 - 20

    # Upper short evergreen rule
    rule_w = 120
    draw.line(((w - rule_w) / 2, start_y - 68, (w + rule_w) / 2, start_y - 68), fill=(*accent, 230), width=3)

    y = start_y
    for line in lines:
        lw = _measure_tracked(draw, line, font)
        draw.text(((w - lw) / 2, y), line, font=font, fill=(*fg, 255))
        y += line_h

    # Lower short evergreen rule
    draw.line(((w - rule_w) / 2, y + 54, (w + rule_w) / 2, y + 54), fill=(*accent, 230), width=3)

    _draw_footer_meta(draw, w, h, post, fg, accent, extra_fonts_dir=extra_fonts_dir, align="center", bottom_y=m + h - 2 * m - 68)
    return _add_grain(img.convert("RGB"), intensity=9, seed=seed)


RENDERERS = {
    "bottom_bar": _render_bottom_bar,
    "radial_cosmos": _render_radial_cosmos,
    "polaroid_inset": _render_polaroid_inset,
    "swiss_brutalist": _render_swiss_brutalist,
    "glass_card": _render_glass_card,
    "split_terracotta": _render_split_terracotta,
    "archival_minimal": _render_archival_minimal,
}


def render_post_image(
    post: dict[str, Any],
    output_path: Path,
    *,
    index: int = 0,
    extra_fonts_dir: Path | None = None,
) -> Path:
    """Render a single quote card PNG tailored to its aspect ratio & visual identity."""
    size = (1080, 1920) if post.get("aspect_ratio") == "9:16" else (1080, 1350)
    palette = post["color_palette"]
    bg = hex_to_rgb(palette["bg"])
    fg = hex_to_rgb(palette["text"])
    accent = hex_to_rgb(palette["accent"])
    layout = _pick_layout(post.get("visual_composition", ""), index)
    renderer = RENDERERS[layout]

    image = renderer(
        size=size,
        post=post,
        bg=bg,
        fg=fg,
        accent=accent,
        seed=101 + index * 37,
        extra_fonts_dir=extra_fonts_dir,
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    image.save(output_path, format="PNG", optimize=True)
    return output_path


def render_batch(
    payload: dict[str, Any],
    output_dir: Path,
    *,
    extra_fonts_dir: Path | None = None,
) -> dict[str, Path]:
    """Render all posts in a batch and return {post_id: png_path}."""
    images_dir = output_dir / "images"
    images_dir.mkdir(parents=True, exist_ok=True)
    rendered: dict[str, Path] = {}
    for index, post in enumerate(payload["daily_posts"]):
        out_path = images_dir / f"{post['post_id']}.png"
        render_post_image(post, out_path, index=index, extra_fonts_dir=extra_fonts_dir)
        rendered[post["post_id"]] = out_path
    return rendered
