# bunnings-receipts

Sync your own Bunnings in-store e-receipts to your computer and browse them in a
single searchable page. Click any receipt to show the **scannable barcode** from
the bottom of the receipt — the one the returns desk scans — right on screen.

- Logs into **your** account in a real browser window (you sign in; the tool
  never sees your password).
- Downloads new receipt PDFs incrementally and decodes each barcode in pure
  Python — no cloud, no third-party services.
- Builds an offline `data/bunnings_items.html` you can search by item or store.
- All personal data stays in a git-ignored `data/` folder. Nothing is uploaded.

---

## Install

Requires Python 3.10+.

```bash
./setup.sh          # creates a venv, installs Playwright + Chromium
```

<sub>Manual alternative: `pip install -r requirements.txt && playwright install chromium`</sub>

---

## Usage

```bash
.venv/bin/python sync.py            # sync new receipts, then open the page
```

A Bunnings window opens — **sign in there** (handle any CAPTCHA/MFA). The tool
detects login automatically, downloads anything new, rebuilds the page, and
opens it. Your session is cached so future runs skip the login while it's valid.

Browse the result any time:

```bash
open data/bunnings_items.html       # macOS  (xdg-open on Linux)
```

### Commands

| Command | What it does |
|---|---|
| `sync.py` | Incremental sync — fetch only receipts newer than your last sync. The everyday command. |
| `sync.py --start 2024-01-01` | Backfill history from a date: walks month-by-month and verifies every cached receipt. |
| `sync.py --full` | Full history walk from the earliest date, plus a full cache verify. |
| `sync.py --verify` | No network — deep-check every cached receipt (revalidate PDFs, re-derive barcodes) and rebuild the page. |
| `sync.py --rebuild` | No network — regenerate the page and backfill anything missing from the PDFs on disk. |
| `sync.py --migrate` | One-time import of an existing receipt corpus from the parent folder into `data/`. |
| `sync.py --clear-session` | Delete the cached login session and exit. |

### Parameters

| Flag | Effect |
|---|---|
| `--start YYYY-MM-DD` | Earliest date to fetch from (implies a full windowed walk + cache verify). |
| `--ephemeral` | Don't cache the login session on disk — sign in fresh every run. |
| `--headless` | Run the browser with no window (only works if no login challenge appears). |
| `--delay N` | Milliseconds between PDF downloads (default 300). |
| `--no-html` | Sync only; don't regenerate the HTML. |
| `--no-open` | Don't open the page in a browser when done. |
| `--token -` / `--token @file` | Inject a session token from stdin or a file instead of logging in (advanced escape hatch). |

---

## How login works

You sign in yourself in the browser; the tool only **reuses** the resulting
session. It never asks for, types, or stores your password.

The session (an HttpOnly cookie that code can't read directly) is cached as a
Playwright browser profile under `data/browser_profile/`. The tool reuses it
while it's valid and re-prompts only when it expires. Disable with `--ephemeral`,
wipe with `--clear-session`.

---

## Privacy

This repo ships **code only**. Your receipts, metadata, the generated HTML, and
the login session all live in the git-ignored `data/` folder and are never
committed. The tool makes no network calls other than to `bunnings.com.au`, and
has no telemetry.

Two cautions:
- `data/bunnings_items.html` and `receipts_meta.json` contain every barcode
  payload (effectively a returns-desk token) plus your full purchase history —
  treat them as sensitively as the original receipts. Don't host or share them.
- `data/browser_profile/` is a live login session — treat it like a password.

This tool is for accessing **your own** account only.

---

## Notes & scope

- The barcode shown on screen is verified to scan to the exact value printed on
  the receipt, so it's valid for returns.
- Covers in-store (`INSTORE`) e-receipts on the Australian Bunnings site. Online
  order invoices and non-AU sites are out of scope.
- `tools/verify_barcodes.py` cross-checks the decoder against macOS Vision
  (developer aid, macOS only).

## License

MIT — see [LICENSE](LICENSE).
