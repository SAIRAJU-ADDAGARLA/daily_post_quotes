"""One-time helper to generate GOOGLE_DRIVE_OAUTH_TOKEN_JSON for GitHub Actions.

Why OAuth instead of a Service Account?
Personal free @gmail.com accounts do not allow Service Accounts to own/create new files
inside My Drive folders (Google rejects them with storageQuotaExceeded). Using your own
OAuth refresh token uploads cleanly into your free 15 GB Google Drive forever.

Usage:
  1. In Google Cloud Console -> APIs & Services -> Credentials:
     Create an OAuth 2.0 Client ID (Desktop app) and download client_secret.json.
  2. Enable the "Google Drive API" in that project.
  3. Run:
       python scripts/get_drive_token.py path/to/client_secret.json
  4. Sign in once in the browser, then copy the printed JSON into GitHub Secret:
       GOOGLE_DRIVE_OAUTH_TOKEN_JSON
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/drive.file", "https://www.googleapis.com/auth/drive"]


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python scripts/get_drive_token.py path/to/client_secret.json")
        return 1

    client_secret = Path(sys.argv[1])
    if not client_secret.is_file():
        print(f"File not found: {client_secret}")
        return 1

    flow = InstalledAppFlow.from_client_secrets_file(str(client_secret), SCOPES)
    creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
    token_json = json.loads(creds.to_json())

    print("\nCopy this ENTIRE single line into GitHub Secret GOOGLE_DRIVE_OAUTH_TOKEN_JSON:\n")
    print(json.dumps(token_json))
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
