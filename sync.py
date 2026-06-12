#!/usr/bin/env python3
"""Bunnings receipts sync CLI.

Re-running is always safe: it only adds new receipts. See docs/specs.
"""
import argparse
import logging
import os
import subprocess
import sys

from lib import api, auth, build, sync_logic
from lib.store import DataStore
from lib.page import render_page

log = logging.getLogger("bunnings")
REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(REPO_ROOT, "data")


def build_parser():
    p = argparse.ArgumentParser(description="Sync Bunnings receipts locally.")
    p.add_argument("--full", action="store_true",
                   help="pull full history (walks date windows from the start)")
    p.add_argument("--start", metavar="YYYY-MM-DD", default=None,
                   help="earliest date to fetch from (implies a full walk from there)")
    p.add_argument("--verify", action="store_true",
                   help="deep-check every cached receipt (re-derive from PDF) and rebuild; no network")
    p.add_argument("--rebuild", action="store_true", help="no network; rebuild from disk")
    p.add_argument("--no-html", action="store_true", help="sync only; skip HTML")
    p.add_argument("--headless", action="store_true", help="run browser headless")
    p.add_argument("--ephemeral", action="store_true",
                   help="don't cache the login session on disk (log in every run)")
    p.add_argument("--clear-session", action="store_true",
                   help="delete the cached login session and exit")
    p.add_argument("--token", metavar="SPEC", default=None,
                   help="'-' to read a session token from stdin, or '@file'")
    p.add_argument("--delay", type=int, default=300,
                   help="ms between PDF downloads (default 300)")
    p.add_argument("--migrate", action="store_true",
                   help="import the prototype corpus from ../ into data/")
    p.add_argument("--no-open", action="store_true",
                   help="do not open the generated HTML in a browser when done")
    return p


HTML_PATH = os.path.join(DATA_DIR, "bunnings_items.html")


def open_html(path=HTML_PATH):
    """Open the generated page in the default browser (best effort)."""
    if not os.path.exists(path):
        return
    import webbrowser
    if webbrowser.open("file://" + os.path.abspath(path)):
        print(f"opened {path}")
    else:
        print(f"open it manually: {path}")


def check_data_gitignored(repo_root):
    """Return 'ok' if data/ is ignored, abort the program if tracked, 'warn' if
    git is unavailable / not a repo."""
    # --no-index makes check-ignore work on paths that do not exist yet (first run).
    probe = os.path.join(repo_root, "data", "receipts_meta.json")
    try:
        r = subprocess.run(["git", "-C", repo_root, "check-ignore", "--no-index", probe],
                           capture_output=True, text=True)
    except FileNotFoundError:
        log.warning("git not found — cannot verify data/ is ignored; ensure it is not tracked")
        return "warn"
    if r.returncode == 0:
        return "ok"
    # exit 1 = not ignored; but if not a git repo, git prints a fatal error on stderr
    if "not a git repository" in r.stderr.lower():
        log.warning("not a git repository — skipping data/ ignore check")
        return "warn"
    sys.stderr.write("ABORT: data/ is NOT gitignored. Refusing to run to avoid "
                     "committing personal receipts. Fix .gitignore first.\n")
    raise SystemExit(2)


def do_rebuild(data_dir, write_html=True):
    ds = DataStore(data_dir)
    summary = build.rebuild_from_disk(ds)
    if summary["missing_pdf"]:
        log.warning("%d meta entries have no PDF on disk: %s",
                    len(summary["missing_pdf"]), summary["missing_pdf"][:5])
    if write_html:
        html = render_page(build.receipts_from_store(ds))
        out = os.path.join(data_dir, "bunnings_items.html")
        tmp = out + ".tmp"
        with open(tmp, "w") as f:
            f.write(html)
        os.replace(tmp, out)
    return summary


def save_state_from_store(ds):
    """Recompute state.json from the corpus on disk: latest_receipt = newest
    receipt date, receipts = count. Never blanks an existing latest_receipt if
    the corpus is unexpectedly empty (defensive against wiping the sync window).
    """
    receipts = build.receipts_from_store(ds)
    dates = [r["date"][:10] for r in receipts if r.get("date")]
    prior = ds.load_state().get("latest_receipt", "")
    latest = max(dates) if dates else prior
    ds.save_state({"latest_receipt": latest, "receipts": len(receipts)})
    return latest, len(receipts)


def _download_loop(page, ds, refs_meta, delay_ms):
    """Download + derive each new ref. Per-receipt atomic commit."""
    on_disk = ds.pdf_refs_on_disk()
    todo = [m for m in refs_meta if m["ref"] not in on_disk]
    if not todo:
        log.info("no new receipts to download (all %d already on disk)", len(refs_meta))
        return 0
    log.info("downloading %d new receipt(s)…", len(todo))
    new = 0
    for m in todo:
        ref = m["ref"]
        log.info("  [%d/%d] %s", new + 1, len(todo), ref)
        pdf = api.fetch_pdf(page, ref, delay_ms=delay_ms)   # may raise AuthExpired
        ds.write_pdf(ref, pdf)
        ds.upsert_meta(ref, {"date": m["date"], "store": m["store"],
                             "total": m["total"], "qty": m["qty"], "barcode": None})
        build.ensure_derived(ds, ref)   # text + parsed + barcode decode
        new += 1
    return new


def _date_windows(start_iso, end_iso, days=30):
    """Yield (start, end) ISO sub-windows of `days` each, oldest first, covering
    [start_iso, end_iso]. Chunking keeps each request small so we get the full
    history without depending on the API's continuation-token pagination."""
    import datetime as dt
    s = dt.date.fromisoformat(start_iso[:10])
    e = dt.date.fromisoformat(end_iso[:10])
    cur = s
    while cur < e:
        nxt = min(cur + dt.timedelta(days=days), e)
        yield cur.isoformat() + "T00:00:00", nxt.isoformat() + "T00:00:00"
        cur = nxt


def _list_window(page, start_iso, end_iso, seen):
    """Paginate one date window; collect unique refs into `seen`. Returns the
    new receipt dicts found in this window."""
    body = api.search_body(start_iso, end_iso)
    found, token, pages = [], None, 0
    while True:
        raw = api.search_page(page, body, token)
        items, token = api.shape_listing(raw)
        new_here = 0
        for it in items:
            r = it.get("ref")
            if r and r not in seen:
                seen.add(r)
                found.append(it)
                new_here += 1
        pages += 1
        if not token or new_here == 0 or pages >= sync_logic.MAX_PAGES:
            break
    return found


def _list_all(page, start_iso, end_iso):
    """List every receipt in [start_iso, end_iso] by walking date windows."""
    log.info("listing receipts %s … %s", start_iso[:10], end_iso[:10])
    seen, refs = set(), []
    for ws, we in _date_windows(start_iso, end_iso):
        w = _list_window(page, ws, we, seen)
        refs.extend(w)
        if w:
            log.info("  %s..%s: %d receipts (%d total)", ws[:10], we[:10], len(w), len(refs))
    log.info("listed %d unique receipts", len(refs))
    return refs


def run_sync(args):
    ds = DataStore(DATA_DIR)
    ds.cleanup_tmp()
    # Safety: if the corpus on disk is much smaller than the last recorded count,
    # something deleted receipts (e.g. data/ was cleared) — warn loudly.
    prior = ds.load_state().get("receipts", 0)
    have = len(ds.pdf_refs_on_disk())
    if prior and have < prior * 0.9:
        log.warning("WARNING: only %d receipts on disk but %d were recorded "
                    "previously — data/ may have been cleared. Restore with "
                    "`sync.py --migrate` if you have the original corpus.", have, prior)

    full = args.full or bool(args.start)
    # A full/explicit-start run deep-verifies every cached receipt is correct.
    if full:
        log.info("verifying cached receipts…")
        v = build.verify_cache(ds)
        log.info("verified %d cached receipts (%d corrupt PDFs to re-download, "
                 "%d barcodes unreadable)", v["checked"],
                 len(v["corrupt_pdf"]), len(v["barcode_null"]))
        # Drop corrupt PDFs so the sync re-downloads them cleanly.
        for ref in v["corrupt_pdf"]:
            try:
                os.remove(ds.pdf_path(ref))
            except OSError:
                pass
    # self-heal any orphaned PDFs before touching the network
    build.rebuild_from_disk(ds)

    from playwright.sync_api import sync_playwright
    today = __import__("datetime").date.today().isoformat()
    state = ds.load_state()
    if args.start:
        start = args.start[:10] + "T00:00:00"
        end = sync_logic._plus_one_day(today)
    else:
        start, end = sync_logic.compute_window(state, today, full)

    token = auth.load_token(args.token, repo_root=REPO_ROOT) if args.token else None

    # Cache the login session by default (persistent browser profile); --ephemeral
    # opts out. A --token implies the caller manages auth, so no profile.
    keep = None if (args.ephemeral or token) else os.path.join(DATA_DIR, "browser_profile")
    # Auto-detect login by polling the receipts API — unless a token was supplied
    # (already authenticated) or running headless (no manual sign-in possible).
    probe = None if (token or args.headless) else api.probe_authenticated
    new_total = 0
    def _relogin(old_context):
        # Close the old context FIRST — two persistent contexts on the same
        # profile dir would deadlock/corrupt it (C1).
        old_context.close()
        return auth.open_logged_in_page(
            pw, headless=args.headless, token=token, keep_session_dir=keep,
            auth_probe=probe)

    with sync_playwright() as pw:
        context, page = auth.open_logged_in_page(
            pw, headless=args.headless, token=token, keep_session_dir=keep,
            auth_probe=probe)
        cutoff, end_cut = start[:10], end[:10]
        try:
            # listing with one re-login retry on auth expiry
            try:
                refs_meta = _list_all(page, start, end)
            except api.AuthExpired:
                log.warning("session expired during listing — re-logging in")
                context, page = _relogin(context)
                refs_meta = _list_all(page, start, end)
            # Safety net: keep only receipts actually within [start, end].
            before = len(refs_meta)
            refs_meta = [m for m in refs_meta
                         if m.get("date") and cutoff <= m["date"][:10] <= end_cut]
            log.info("listing complete: %d receipts in window %s..%s (from %d listed)",
                     len(refs_meta), cutoff, end_cut, before)
            ds.save_listing(refs_meta)  # checkpoint
            # download with one re-login retry; resume from checkpoint
            try:
                new_total = _download_loop(page, ds, refs_meta, args.delay)
            except api.AuthExpired:
                log.warning("session expired during download — re-logging in and resuming")
                context, page = _relogin(context)
                new_total += _download_loop(page, ds, ds.load_listing(), args.delay)
            ds.clear_listing()
        finally:
            context.close()

    # HTML first, then state.json as the very last write (commit point): if a
    # crash lands between them, the window has NOT advanced, so the next run
    # re-covers the same dates and regenerates the HTML — no receipt is skipped.
    if not args.no_html:
        do_rebuild(DATA_DIR, write_html=True)
    latest, total = save_state_from_store(ds)
    print(f"sync complete: {new_total} new receipts, {total} total (latest {latest}) → "
          f"{os.path.join(DATA_DIR, 'bunnings_items.html')}")


class _RedactFilter(logging.Filter):
    """Defence-in-depth: scrub anything secret-shaped from every log record."""
    def filter(self, record):
        record.msg = sync_logic.redact(str(record.msg))
        return True


def main(argv=None):
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("bunnings").addFilter(_RedactFilter())
    args = build_parser().parse_args(argv)
    check_data_gitignored(REPO_ROOT)

    if args.clear_session:
        import shutil
        prof = os.path.join(DATA_DIR, "browser_profile")
        if os.path.isdir(prof):
            shutil.rmtree(prof); print("cleared", prof)
        else:
            print("no saved session")
        return 0
    if args.migrate:
        from lib.migrate import migrate_corpus
        ds = DataStore(DATA_DIR)
        n = migrate_corpus(
            ds,
            old_pdf_dir=os.path.join(REPO_ROOT, "..", "receipts", "pdf"),
            old_text_dir=os.path.join(REPO_ROOT, "..", "receipts", "text"),
            old_meta_path=os.path.join(REPO_ROOT, "..", "receipts_meta.json"))
        print(f"migrated {n} receipts; running rebuild to decode barcodes…")
        do_rebuild(DATA_DIR, write_html=not args.no_html)
        latest, total = save_state_from_store(ds)
        print(f"corpus now {total} receipts, latest {latest} — future "
              f"`sync.py` runs will fetch only newer ones.")
        if not args.no_html and not args.no_open:
            open_html()
        return 0
    if args.verify:
        ds = DataStore(DATA_DIR)
        v = build.verify_cache(ds)
        do_rebuild(DATA_DIR, write_html=not args.no_html)
        latest, total = save_state_from_store(ds)
        print(f"verify: checked {v['checked']} cached receipts | "
              f"corrupt PDFs: {len(v['corrupt_pdf'])} {v['corrupt_pdf'][:5]} | "
              f"unreadable barcodes: {len(v['barcode_null'])} | total {total}")
        if not args.no_html and not args.no_open:
            open_html()
        return 0
    if args.rebuild:
        s = do_rebuild(DATA_DIR, write_html=not args.no_html)
        print(f"rebuild: processed {s['processed']}, decoded {s['barcodes_decoded']}, "
              f"still null {len(s['still_null'])}, missing pdf {len(s['missing_pdf'])}")
        if not args.no_html and not args.no_open:
            open_html()
        return 0
    run_sync(args)
    if not args.no_html and not args.no_open:
        open_html()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
