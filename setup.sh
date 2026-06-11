#!/usr/bin/env bash
# One-shot environment setup for bunnings-receipts.
#
#   ./setup.sh           install runtime deps (Playwright + Chromium) into .venv
#   ./setup.sh --dev     also install dev deps (pytest)
#
# Idempotent: safe to re-run. Creates a local .venv using the first Python >=3.10
# it finds, installs requirements, and downloads the Chromium browser Playwright
# needs. Nothing is installed system-wide.
set -euo pipefail

cd "$(dirname "$0")"
VENV=".venv"
PY="$VENV/bin/python"

# --- pick a Python >=3.10 for creating the venv (only if .venv is missing) ---
pick_python() {
  for c in python3.13 python3.12 python3.11 python3.10 python3; do
    if command -v "$c" >/dev/null 2>&1; then
      if "$c" -c 'import sys; raise SystemExit(0 if sys.version_info[:2] >= (3,10) else 1)' 2>/dev/null; then
        echo "$c"; return 0
      fi
    fi
  done
  return 1
}

if [ ! -x "$PY" ]; then
  echo "==> Creating virtualenv ($VENV)"
  BASE_PY="$(pick_python)" || {
    echo "ERROR: need Python 3.10+ on PATH (found none). Install it and re-run." >&2
    exit 1
  }
  echo "    using $BASE_PY ($("$BASE_PY" --version 2>&1))"
  "$BASE_PY" -m venv "$VENV"
else
  echo "==> Reusing existing virtualenv ($VENV: $("$PY" --version 2>&1))"
fi

echo "==> Upgrading pip"
"$PY" -m pip install --quiet --disable-pip-version-check --upgrade pip

if [ "${1:-}" = "--dev" ]; then
  echo "==> Installing runtime + dev dependencies (requirements-dev.txt)"
  "$PY" -m pip install --disable-pip-version-check -r requirements-dev.txt
else
  echo "==> Installing runtime dependencies (requirements.txt)"
  "$PY" -m pip install --disable-pip-version-check -r requirements.txt
fi

echo "==> Downloading Chromium for Playwright (~150 MB, first time only)"
"$PY" -m playwright install chromium

echo
echo "==> Verifying"
"$PY" -c "import importlib.metadata as m; print('    playwright', m.version('playwright'), 'OK')"

cat <<EOF

Setup complete. Run the tool with:

  $PY sync.py              # incremental sync of new receipts
  $PY sync.py --full       # re-fetch full history
  $PY sync.py --rebuild    # no network: rebuild HTML from PDFs on disk

View the output (searchable page with click-to-show barcodes):

  open data/bunnings_items.html              # macOS
  xdg-open data/bunnings_items.html          # Linux
  # or just open that file in any web browser
EOF
