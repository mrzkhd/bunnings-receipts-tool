# bunnings-receipts

A personal-use command-line tool that syncs **your own** Bunnings in-store
e-receipts to your computer, then builds a single-file, searchable HTML page of
every line item. Click any receipt and it shows a **scannable barcode** — the
same one printed at the bottom of the receipt, the one the returns desk scans —
rendered on screen so you can present it from your phone or laptop.

It logs into your account in a real browser window (you complete any
CAPTCHA/MFA yourself), downloads new receipt PDFs incrementally, decodes the
Code 128 barcode embedded in each PDF, and regenerates the page. Re-running only
ever adds new receipts; it never re-downloads or corrupts what you already have.

---

## ⚠️ Privacy — read this first

This repository ships **code only**. Everything personal stays in a local,
git-ignored `data/` directory and is **never committed**.

- **`data/`** holds your receipt PDFs, extracted text, `receipts_meta.json`, and
  the generated `bunnings_items.html`. It is git-ignored from the first commit,
  and `sync.py` refuses to run if `data/` is ever not ignored.
- **`receipts_meta.json` and `bunnings_items.html` are as sensitive as the
  receipts themselves.** They contain every barcode payload — which is
  effectively a returns-desk bearer token — plus your full purchase history.
  Treat them like the original PDFs: do not email them, host them on a web
  server, or sync them to a public cloud folder.
- **Your password is never seen by the tool.** You sign in yourself in the
  browser window; the tool only reuses the resulting session.
- **The login session is cached** (by default) under `data/browser_profile/` so
  you don't have to log in every run — the tool silently reuses it while it's
  valid and only re-prompts when it expires. That directory holds a **live login
  session** (cookies) and is as sensitive as a password: it stays in the
  git-ignored `data/` dir, but don't copy or share it. Delete it any time with
  `--clear-session`, or run with `--ephemeral` to never cache it.
- **No telemetry, no external calls** other than to `bunnings.com.au`.

This tool is for accessing **your own** account only.

---

## Install

Requires Python 3.10+. One command sets everything up (creates a local `.venv`,
installs Playwright, and downloads Chromium):

```bash
./setup.sh           # runtime only
./setup.sh --dev     # also install pytest for running the tests
```

It's idempotent — safe to re-run. After it finishes, run the tool with
`.venv/bin/python sync.py` (see Usage below).

<details>
<summary>Manual install (if you'd rather not use the script)</summary>

```bash
pip install -r requirements.txt
playwright install chromium
```
(For development/tests: `pip install -r requirements-dev.txt`.)
</details>

---

## Usage

First run (downloads your full history, then builds the page):

```bash
python3 sync.py --full
```

Routine update (only fetches receipts since the last sync):

```bash
python3 sync.py
```

When it finishes it opens `data/bunnings_items.html` in your browser
automatically (pass `--no-open` to skip). Search by item name or number; click a
receipt (or any item row) to show its scannable barcode.

### How login works

`sync.py` opens a visible Chromium window on the Bunnings homepage. **You sign
in yourself** (Account → Sign in), complete any CAPTCHA/MFA/OnePass step, then
the tool detects it automatically and takes over. The tool never asks for,
prompts for, types, or stores your password; it only reuses the browser session
you create. That session is cached under `data/browser_profile/` so later runs
skip the login while it's still valid (use `--ephemeral` to disable, or
`--clear-session` to wipe it).

### Flags

| Flag | Effect |
|---|---|
| `--full` | Pull the full history — walks the date range in monthly windows so it isn't capped by API pagination. Also deep-verifies every cached receipt. |
| `--start YYYY-MM-DD` | Fetch everything from this date onward (implies a full windowed walk + cache verify). Use this to backfill history from a chosen start. |
| `--verify` | No network: deep-check every cached receipt — revalidate each PDF and re-derive its barcode/items — then rebuild the page. Reports any corrupt PDFs. |
| `--rebuild` | No network. Re-extract text, re-decode any missing barcodes, and regenerate the HTML from the PDFs already on disk. |
| `--no-html` | Sync only; skip regenerating the HTML. |
| `--headless` | Run the browser without a window (only works if no challenge appears). |
| `--ephemeral` | Don't cache the login session on disk — sign in fresh every run. |
| `--clear-session` | Delete the cached login session and exit. |
| `--token -` / `--token @file` | Skip browser automation and inject a session token from stdin or a file (escape hatch if the login page changes). Bare tokens on the command line are rejected — they would leak into shell history. |
| `--delay N` | Milliseconds between PDF downloads (default 300) to avoid rate limits. |
| `--no-open` | Don't open the generated HTML in a browser when done (it opens automatically by default). |
| `--migrate` | One-time import of an existing receipt corpus from the parent prototype directory into `data/`. |

### If Bunnings rotates the API client id

The tool sends a `clientid` header whose default value is taken from Bunnings'
own public website JavaScript (it is not a secret). If Bunnings changes it and
syncing starts returning errors, find the current value in the site's page
source (search for `clientid`) and set it:

```bash
export BUNNINGS_CLIENT_ID="<new value>"
```

---

## How it works

- **Barcode** — each receipt PDF embeds the bottom barcode as an image. The tool
  reads that image, decodes the **Code 128** payload in pure Python (no
  dependencies), and stores it. The on-screen barcode is regenerated from that
  payload and has been verified to scan to the identical value as the original.
- **Text & items** — receipt text is extracted directly from the PDF (pure
  Python, via the embedded ToUnicode font map) and parsed into line items.
- **Safe re-runs** — downloads are per-receipt atomic, metadata is written
  immediately per receipt, the sync window advances only as the final step, and
  every run self-heals orphaned files on startup. Interrupting a run never
  corrupts the corpus.

### macOS-only developer tools

`tools/verify_barcodes.py` cross-checks the pure-Python barcode decoder against
Apple's Vision framework over the whole corpus. It is a development aid and runs
on macOS only.

## Scope

In-store (`INSTORE`) e-receipts from the Australian Bunnings site. Online order
invoices and non-AU sites are out of scope.

## License

MIT — see [LICENSE](LICENSE).
