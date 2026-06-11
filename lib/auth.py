"""Authentication: Playwright login (you sign in manually) + token loading.

Security model:
- The tool NEVER asks for, prompts for, stores, or types your password. You sign
  in yourself in the browser window; the tool only reuses the resulting session.
- A token is loaded ONLY from stdin ('-') or a file ('@path') outside the repo.
- A bare token string on the CLI is rejected (it would land in shell history).
- Nothing credential-like is written to disk by this module.
"""
import os
import sys
import time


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


def warn_if_debug_env():
    if os.environ.get("PWDEBUG") or "pw:" in os.environ.get("DEBUG", ""):
        sys.stderr.write("WARNING: Playwright debug env detected — sensitive "
                         "network data may be printed to your terminal.\n")


# --- Playwright login ---
# Land on the site root: it always exists (no 404) and is the right ORIGIN for
# the same-origin /_apis/v1 receipt calls. The receipts page itself lives behind
# login and its path changes; we don't need it — only a logged-in session on
# this origin. The user signs in via the site's own UI.
BUNNINGS_HOME_URL = "https://www.bunnings.com.au/"


class LoginTimeout(Exception):
    pass


def open_logged_in_page(playwright, *, headless=False, token=None,
                        keep_session_dir=None, auth_probe=None,
                        wait_seconds=300, poll_seconds=3):
    """Return (context, page) with an authenticated bunnings.com.au session.

    The browser opens on the Bunnings homepage; you sign in manually (handles
    CAPTCHA/MFA/OnePass reliably). The tool then **auto-detects** when you're
    logged in by polling `auth_probe(page) -> (ok, status)` — no key press
    needed. The tool never asks for or types your password.

    - keep_session_dir: persistent profile dir (default — caches the session so
      later runs skip login); None for an EPHEMERAL in-memory context (--ephemeral).
    - auth_probe: callable(page) -> (ok: bool, status). If None, returns
      immediately without waiting (used with --token / headless).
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
    page.goto(BUNNINGS_HOME_URL, wait_until="domcontentloaded")

    if auth_probe is not None:
        # If a cached session (persisted profile) is still valid, reuse it
        # silently — no sign-in prompt.
        ok, _status = auth_probe(page)
        if ok:
            print(">>> Reusing cached login session.")
            return context, page
        print("\n>>> A Bunnings window is open. Sign in there (Account > Sign in).\n"
              ">>> No need to touch this terminal — I'll detect login automatically.")
        deadline = wait_seconds / poll_seconds
        announced = False
        n = 0
        while n < deadline:
            ok, status = auth_probe(page)
            if ok:
                print(">>> Login detected — continuing.")
                return context, page
            if not announced:
                print("    waiting for sign-in… (this message won't repeat)")
                announced = True
            time.sleep(poll_seconds)
            n += 1
        raise LoginTimeout(
            f"still not logged in after {wait_seconds}s "
            f"(last API status: {status}). Sign in and re-run.")
    return context, page
