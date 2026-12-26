# Autonomous Quote Studio

A free-tier ($0/month) automated social media content engine that turns daily trending topics into **5–10 visually distinct quote images**, complete with **music pairings**, **captions**, **balanced hashtags (3 broad + 4 niche + 3 aesthetic)**, **RFC 4180 CSV export**, **JSON output**, and a **one-click HTML review dashboard**.

> **Reach reality note:** No tool, audio track, or hashtag set can *guarantee* 1M views in 1 day. This engine stacks the odds for organic reach by pairing trend-grounded hooks, crisp 2-second readable quotes (8–22 words), WCAG AA+ contrast, anti-repetition visual layouts (`4:5` feed + `9:16` Reels/Shorts covers), save/share CTAs, mood-matched recognizable audio, and balanced hashtag discovery.

## Features

- **Live Trend Grounding (`src/generator.py`):** Uses Gemini API (`google-genai`) with Google Search Grounding anchored to today's date (`YYYY-MM-DD`).
- **Strict Quality & Anti-Repetition Validator (`src/validator.py`):** Enforces 5–10 posts, 8–22 word quotes, 8–12 hashtags, WCAG AA+ contrast (`>= 4.5:1`), and zero duplicate `trend_topic`, `typography_style`, `background_style`, `emotional_tone`, or `visual_composition`.
- **7 Distinct Pillow Image Renderers (`src/renderer.py`):** Zero paid image APIs needed—generates crisp `1080x1350` (`4:5`) and `1080x1920` (`9:16`) PNGs locally:
  1. Overcast stadium film-grain gradient + bottom-third caption bar
  2. Deep midnight cosmos radial glow + Saturn/Titan illustration
  3. Frosted linen paper texture + Polaroid winter inset
  4. Swiss brutalist architectural grid + signal accent bar
  5. Blurred glassmorphism card over floating 3D-like pastel orbs
  6. Split-screen warm sunlit still life + terracotta botanical shadows
  7. Archival ivory stationery with inset hairline border & rule dividers
- **Interactive Preview Dashboard (`src/dashboard.py`):** Generates `output/YYYY-MM-DD/preview.html` with download links and one-click copy buttons for audio, captions, and hashtags.
- **Free Cloud Automation (`.github/workflows/daily_social_machine.yml`):** GitHub Actions cron (`0 2 * * *` / 7:30 AM IST), optional Google Sheets 3-day deduplication & row logging, optional Google Drive asset upload, and optional Telegram/Discord daily ping.

## Quick Start (Instant Offline Demo — No API Key Needed)

```bash
pip install -r requirements.txt
python -m src.pipeline --sample samples/2026-12-26.json --skip-cloud
```

Outputs land in `output/2026-12-26/`:
- `images/*.png` — 7 distinct high-resolution quote cards
- `social_posts.json` — full structured batch
- `social_posts.csv` — RFC 4180 escaped sheet ready to import into Google Sheets
- `preview.html` — open in any browser to inspect images & copy music/caption/hashtags

## Live Daily Run (with Gemini Search Grounding)

1. Copy `.env.example` to `.env` and add `GEMINI_API_KEY` (free tier from Google AI Studio).
2. Run:
   ```bash
   python -m src.pipeline --skip-cloud
   ```
   (Or omit `--skip-cloud` after configuring `GOOGLE_SHEET_ID`, `GOOGLE_DRIVE_FOLDER_ID`, and `GOOGLE_SERVICE_ACCOUNT_JSON`.)

## 24/7 Mobile-Only Automation (GitHub Actions → Google Drive, $0/month)

Once set up, **you never need your PC again**. Every morning at **7:30 AM IST (2:00 AM UTC)**, GitHub Actions fetches brand-new trending topics, checks your last 3 Drive folders so nothing repeats, renders 7 unique PNGs, and uploads everything into **`Social_Machine / YYYY-MM-DD/`** on your Google Drive:
- `YYYY-MM-DD-01.png` … `YYYY-MM-DD-07.png` — ready to download & post on Instagram
- `POST_GUIDE.txt` — plain-text mobile copy guide (image filename, Instagram audio track, caption + hashtags)
- `social_posts.csv`, `social_posts.json`, and `preview.html`

### One-Time Setup (5 Minutes)

1. **Create a GitHub repo** and push this folder to it.
2. **Get a free Gemini API key** from Google AI Studio (`GEMINI_API_KEY`).
3. **Create a Google Drive OAuth token** *(needed so uploads work with your free 15 GB personal `@gmail.com` Drive quota — Service Accounts can’t own files in personal My Drive)*:
   - In Google Cloud Console, enable **Google Drive API** and create an **OAuth 2.0 Client ID → Desktop app**, then download `client_secret.json`.
   - Run once:
     ```bash
     pip install -r requirements.txt
     python scripts/get_drive_token.py path/to/client_secret.json
     ```
   - Copy the single-line JSON output.
4. **Add 3 GitHub Secrets** (`Repo → Settings → Secrets and variables → Actions`):
   - `GEMINI_API_KEY` — your Gemini API key
   - `GOOGLE_DRIVE_FOLDER_ID` — ID of your `Social_Machine` folder (`1KFtma7erGpKt_v54nlzsWnPM_P1eMbdg`)
   - `GOOGLE_DRIVE_OAUTH_TOKEN_JSON` — the JSON line printed by `get_drive_token.py`
   - *(Optional)* `TELEGRAM_BOT_TOKEN` + `TELEGRAM_CHAT_ID` or `DISCORD_WEBHOOK_URL` to ping your phone with the Drive folder link every morning.
5. **Test it immediately:** Go to **GitHub → Actions → Daily Social Machine → Run workflow**. Your new daily folder will appear in the Google Drive app on your phone automatically!

> **Keep tokens safe:** Never commit `.env` or `client_secret.json` to GitHub (both should stay local; only paste values into GitHub Secrets).

## Project Structure

```text
├── .github/workflows/daily_social_machine.yml
├── samples/2026-12-26.json
├── src/
│   ├── config.py          # Environment & default config
│   ├── prompt_builder.py  # Date-anchored prompt with 3-day DO_NOT_REPEAT list
│   ├── generator.py       # Gemini + Google Search Grounding client
│   ├── validator.py       # Schema, uniqueness, WCAG contrast, RFC 4180 CSV
│   ├── renderer.py        # 7 distinct Pillow quote-card layouts (4:5 & 9:16)
│   ├── dashboard.py       # Standalone HTML preview & copy board
│   ├── cloud_sync.py      # Optional Sheets / Drive / Telegram / Discord
│   └── pipeline.py        # CLI entry point
├── tests/test_pipeline.py
├── requirements.txt
└── .env.example
```

## Run Tests

```bash
pytest
```
