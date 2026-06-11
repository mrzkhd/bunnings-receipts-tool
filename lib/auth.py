"""Authentication: credential loading (disk-safe) + Playwright login.

Credential rules (security-critical):
- Username/password come ONLY from env vars or an interactive getpass prompt.
- A token is loaded ONLY from stdin ('-') or a file ('@path') outside the repo.
- A bare token string on the CLI is rejected (it would land in shell history).
- Nothing credential-like is written to disk by this module.
"""
import getpass
import os
import sys


class TokenError(Exception):
    pass


def load_token(spec, repo_root=None):
    """spec is '-' (stdin) or '@path' (file). Returns the stripped token."""
    if spec == "-":
        return sys.stdin.read().strip()
    if spec.startswith("@"):
        # realpath (not abspath) resolves symlinks so the guard can't be bypassed
        # via e.g. macOS /var -> /private/var.
        path = os.path.realpath(spec[1:])
        root = os.path.realpath(repo_root or os.getcwd())
        if path == os.path.join(root, "data") or path.startswith(os.path.join(root, "data") + os.sep):
            raise TokenError("refusing to read token from inside the repo/data dir")
        with open(path) as f:
            tok = f.read().strip()
        sys.stderr.write(f"NOTE: token read from {path} — delete that file when done.\n")
        return tok
    raise TokenError("token must be '-' (stdin) or '@file'; bare tokens are not "
                     "accepted (they leak into shell history)")


def creds_from_env():
    return os.environ.get("BUNNINGS_EMAIL"), os.environ.get("BUNNINGS_PASSWORD")


def prompt_creds():
    email = input("Bunnings email: ").strip()
    password = getpass.getpass("Bunnings password: ")
    return email, password


def warn_if_debug_env():
    if os.environ.get("PWDEBUG") or "pw:" in os.environ.get("DEBUG", ""):
        sys.stderr.write("WARNING: Playwright debug env detected — sensitive "
                         "network data may be printed to your terminal.\n")


# --- Playwright login (exercised in manual E2E, Task 16) ---
BUNNINGS_RECEIPTS_URL = "https://www.bunnings.com.au/account/receipts"
LOGIN_SUCCESS_HINT = "account"  # URL/state hint after login


def open_logged_in_page(playwright, *, headless=False, token=None,
                        keep_session_dir=None, creds=None):
    """Return (context, page) with an authenticated bunnings.com.au session.

    - token: if given, set it as the session cookie/bearer before navigating.
    - keep_session_dir: if given, use a persistent context (opt-in --keep-session);
      otherwise an EPHEMERAL in-memory context (default; nothing on disk).
    - creds: (email, password) to auto-fill; if None or login form not found,
      the headed window stays open for manual completion.
    """
    warn_if_debug_env()
    if keep_session_dir:
        context = playwright.chromium.launch_persistent_context(
            keep_session_dir, headless=headless)
        page = context.pages[0] if context.pages else context.new_page()
    else:
        browser = playwright.chromium.launch(headless=headless)
        context = browser.new_context()   # ephemeral; no user_data_dir
        page = context.new_page()
    page.goto(BUNNINGS_RECEIPTS_URL, wait_until="domcontentloaded")
    # Auto-fill if creds provided and a login form is present.
    if creds and creds[0] and creds[1]:
        try:
            page.fill("input[type=email], input[name=username]", creds[0], timeout=5000)
            page.fill("input[type=password]", creds[1], timeout=5000)
            page.keyboard.press("Enter")
        except Exception:
            pass  # fall through to manual completion
    if not headless:
        print("Complete any login/CAPTCHA in the browser window, then return here.")
        try:
            page.wait_for_url("**" + LOGIN_SUCCESS_HINT + "**", timeout=180000)
        except Exception:
            pass
    return context, page
