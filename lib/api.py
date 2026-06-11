"""Bunnings website BFF access. Network calls execute INSIDE the logged-in page
via page.evaluate(fetch(...)) so the HttpOnly cookie + Cloudflare clearance
attach automatically. Pure helpers here are unit-tested; the in-page calls are
validated in the manual end-to-end run.
"""
import base64
import json
import os
import time

# Public website client id. NOT a secret: it is embedded in Bunnings' own
# public website JavaScript. If Bunnings rotates it, find the current value in
# the site's JS (search the page source for "clientid") and set BUNNINGS_CLIENT_ID.
DEFAULT_CLIENT_ID = "mHPVWnzuBkrW7rmt56XGwKkb5Gp9BJMk"

SEARCH_PATH = ("/_apis/v1/cos/transaction/transactions/search"
               "?$fullPage=true&$top=50&$orderby=transactionDate desc")
DETAIL_PATH = "/_apis/v1/cos/transaction/receipts/{ref}"


def client_id():
    return os.environ.get("BUNNINGS_CLIENT_ID") or DEFAULT_CLIENT_ID


def rewrite_serve_url(url):
    return url.replace("https://apis.prod.bunnings.com.au/v1/", "/_apis/v1/")


def search_body(start_iso, end_iso):
    return {"transactionSource": "INSTORE", "start": start_iso, "end": end_iso}


def shape_listing(raw):
    data = raw.get("data", {})
    items = []
    for it in data.get("items", []):
        items.append({
            "ref": it.get("transactionRef"),
            "date": it.get("transactionDate", ""),
            "store": it.get("locationDescription", ""),
            "total": it.get("totalAmount", ""),
            "qty": it.get("itemQuantity", ""),
        })
    token = data.get("_meta", {}).get("continuationToken")
    return items, token


# --- in-page fetch helpers (used by sync.py with a real page) ---
# Each fetch is bounded by an AbortController timeout so a stalled request fails
# loudly instead of hanging the whole sync forever.
FETCH_TIMEOUT_MS = 30000

_FETCH_JS = """
async ([path, method, body, cid, timeoutMs]) => {
  const ctl = new AbortController();
  const t = setTimeout(() => ctl.abort(), timeoutMs);
  try {
    const opts = {method, headers: {clientid: cid}, credentials: 'include', signal: ctl.signal};
    if (body) { opts.headers['content-type'] = 'application/json'; opts.body = JSON.stringify(body); }
    const r = await fetch(path, opts);
    return {status: r.status, text: await r.text()};
  } catch (e) {
    return {status: 0, text: '', error: String(e)};
  } finally { clearTimeout(t); }
}
"""

_FETCH_BIN_JS = """
async ([path, cid, timeoutMs]) => {
  const ctl = new AbortController();
  const t = setTimeout(() => ctl.abort(), timeoutMs);
  try {
    const r = await fetch(path, {headers: {clientid: cid}, credentials: 'include', signal: ctl.signal});
    if (r.status !== 200) return {status: r.status, b64: null};
    const buf = await r.arrayBuffer();
    let bin = ''; const bytes = new Uint8Array(buf);
    for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
    return {status: r.status, b64: btoa(bin)};
  } catch (e) {
    return {status: 0, b64: null, error: String(e)};
  } finally { clearTimeout(t); }
}
"""


class AuthExpired(Exception):
    pass


def _eval(page, js, arg):
    res = page.evaluate(js, arg)
    if res.get("status") == 401:
        raise AuthExpired()
    if res.get("status") == 0:  # network error / aborted by timeout
        raise RuntimeError("request failed/timed out: " + str(res.get("error")))
    return res


def probe_authenticated(page):
    """Cheap in-page call to tell whether the session is logged in yet.

    Returns (ok, status): ok=True when the receipts BFF answers 200 (we have a
    valid session). 401/403/redirect => not logged in yet. Never raises.
    """
    import datetime
    today = datetime.date.today()
    body = search_body(
        (today - datetime.timedelta(days=1)).isoformat() + "T00:00:00",
        today.isoformat() + "T00:00:00")
    try:
        res = page.evaluate(_FETCH_JS, [SEARCH_PATH, "POST", body, client_id(), FETCH_TIMEOUT_MS])
    except Exception:
        return False, None
    # Require a real JSON API response, not just any 200 (a Cloudflare/login
    # interstitial can return 200 with HTML — that is NOT "logged in").
    if res.get("status") != 200:
        return False, res.get("status")
    try:
        json.loads(res.get("text") or "")
    except ValueError:
        return False, "200/non-json"
    return True, 200


def search_page(page, body, continuation):
    path = SEARCH_PATH
    b = dict(body)
    if continuation:
        b["continuationToken"] = continuation
    res = _eval(page, _FETCH_JS, [path, "POST", b, client_id(), FETCH_TIMEOUT_MS])
    text = res.get("text") or ""
    try:
        return json.loads(text)
    except ValueError:
        snippet = text[:300].replace("\n", " ")
        raise RuntimeError(
            f"receipts search returned non-JSON (HTTP {res.get('status')}). "
            f"Body starts with: {snippet!r}") from None


def fetch_pdf(page, ref, delay_ms=300):
    detail = _eval(page, _FETCH_JS, [DETAIL_PATH.format(ref=ref), "GET", None, client_id(), FETCH_TIMEOUT_MS])
    serve = json.loads(detail["text"])["data"]["serveUrl"]
    path = rewrite_serve_url(serve)
    res = _eval(page, _FETCH_BIN_JS, [path, client_id(), FETCH_TIMEOUT_MS])
    if delay_ms:
        time.sleep(delay_ms / 1000.0)
    if not res.get("b64"):
        raise AuthExpired() if res.get("status") == 401 else RuntimeError(
            f"PDF fetch failed for {ref}: status {res.get('status')}")
    return base64.b64decode(res["b64"])
