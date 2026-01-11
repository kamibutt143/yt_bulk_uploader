# YouTube Bulk Uploader

Small automation utility to scan exported video folders, schedule uploads, and publish videos to YouTube. It reads video packages from an export folder (each package has `video.mp4` and `metadata.json`), uploads via the YouTube API, updates a Google Sheet, and moves uploaded folders into `uploaded/`.

**Contents**
- `uploader.py` — main entrypoint that scans, schedules, uploads, and updates sheets.
- `modules/` — reusable helpers (`youtube_uploader.py`, `sheets.py`, `folder_scanner.py`, `logger.py`, ...).
- `requirements.txt` — Python dependencies.
- `service_account.json`, `.env` — example credentials (these are ignored by `.gitignore`).

**Prerequisites**
- Python 3.10+ (project code indicates 3.11 bytecode may be present).
- Install dependencies:

```bash
python -m pip install -r requirements.txt
```

**Required credentials and configuration**
- You need credentials for Google APIs and OAuth credentials for YouTube uploads.

- Service account JSON (for Google Sheets / Drive access used by `modules/sheets.py`). Set the path using:

- `GOOGLE_SERVICE_ACCOUNT_JSON_PATH` — path to the service account JSON file (defaults to `credentials.json`).

- YouTube OAuth client credentials / refresh token. The `YouTubeUploader` implementation expects:

- `CLIENT_ID` — OAuth client ID (optional if provided to constructor)
- `CLIENT_SECRET` — OAuth client secret (optional if provided to constructor)
- `<CHANNEL>_YOUTUBE_REFRESH_TOKEN` — a refresh token for the channel (environment-var prefixed by `CHANNEL` value)

You can set environment variables in a `.env` file (this project already uses `python-dotenv`). Example `.env` entries:

```env
CHANNEL=LightOfDiscipline
LightOfDiscipline_EXPORTS_PATH=/path/to/exported/folders
LightOfDiscipline_GOOGLE_SHEET_ID=your_sheet_id_here
LightOfDiscipline_YOUTUBE_REFRESH_TOKEN=your_refresh_token_here
CLIENT_ID=your_oauth_client_id
CLIENT_SECRET=your_oauth_client_secret
GOOGLE_SERVICE_ACCOUNT_JSON_PATH=/path/to/service_account.json
```

**Usage**
1. Populate the export directory (`<CHANNEL>_EXPORTS_PATH`) with subfolders containing `video.mp4` and `metadata.json`.
2. Ensure the sheet id and credentials are available and environment variables set.
3. Run the uploader:

```bash
python uploader.py
```

This will:
- Find video packages in the configured exports folder.
- Schedule a publish time using the strategy in `uploader.py` (via `modules.scheduler`).
- Upload the video using the YouTube API.
- Update the configured Google Sheet row for the folder.
- Move the processed folder into `uploaded/<CHANNEL>/`.

**Metadata format**
Each export folder should contain a `metadata.json` file. The uploader uses fields like `title`, `description`, `tags`, and `fbtags`. Example:

```json
{
  "title": "My Video Title",
  "description": "Long description...",
  "tags": ["tag1", "tag2"],
  "fbtags": "#tag1 #tag2"
}
```

**Security & Git**
- `.gitignore` was added to exclude `.env`, service account files (`service_account.json`), `uploaded/`, and caches. If sensitive files were already committed, consider rotating credentials and removing them from history with tools like `git filter-repo` or `git filter-branch`.

**Troubleshooting**
- If the uploader raises authentication errors, verify your `CLIENT_ID`, `CLIENT_SECRET`, and refresh token. For Sheets errors, ensure the service account has access to the spreadsheet.
- If no videos are found, check the value of `EXPORTS_PATH` and that each folder includes `metadata.json` and `video.mp4`.

**Possible next tasks**
- Add a CLI wrapper to pass a dry-run flag or limit number of uploads.
- Add unit tests around the `modules/` helpers.
- Add a small script to obtain YouTube refresh tokens (OAuth flow) and store them securely.

If you want, I can add one of these next items — which would you like me to do?
