"""Assemble receipt dicts from the data store and rebuild derived artifacts.

rebuild_from_disk performs the offline self-heal: clean tmp files, ensure every
PDF on disk has text + parsed sidecars + a meta entry, (re)attempt barcode decode
for any null barcodes, and return a summary. No network.
"""
import logging

from lib.barcode import extract_barcode_payload, BarcodeError
from lib.pdftext import extract_text
from lib.parse import parse_items

log = logging.getLogger("bunnings")


def _store_name(text):
    for l in (x.strip() for x in text.splitlines() if x.strip()):
        if (l != "*** REPRINT ***" and "BUNNINGS" not in l
                and "ABN" not in l and not l.startswith("Ph:")):
            return l
    return ""


def receipts_from_store(ds):
    meta = ds.load_meta()
    receipts = []
    for ref, m in meta.items():
        if ref == "_version":
            continue
        items = ds.read_parsed(ref) or []
        receipts.append({
            "ref": ref,
            "date": m.get("date", ""),
            "store": m.get("store") or m.get("loc", ""),
            "total": m.get("total", ""),
            "barcode": m.get("barcode"),
            "items": items,
        })
    return receipts


def ensure_derived(ds, ref):
    """Make sure text, parsed sidecar, and a meta entry exist for one ref.

    Returns dict flags: {text_extracted, parsed, meta_created, barcode_decoded}.
    """
    flags = {"text_extracted": False, "parsed": False,
             "meta_created": False, "barcode_decoded": False}
    pdf = ds.pdf_path(ref)
    text = ds.read_text(ref)
    if text is None:
        try:
            text = extract_text(pdf)
            ds.write_text(ref, text)
            flags["text_extracted"] = True
        except Exception as e:  # noqa: BLE001 - non-fatal per spec
            log.warning("text extraction failed for %s: %s", ref, e)
            text = ""
    if ds.read_parsed(ref) is None and text:
        ds.write_parsed(ref, parse_items(text))
        flags["parsed"] = True
    meta = ds.load_meta()
    entry = meta.get(ref, {})
    if ref not in meta:
        entry = {"date": "", "store": _store_name(text) if text else "",
                 "total": "", "qty": "", "barcode": None}
        flags["meta_created"] = True
    if entry.get("barcode") is None:
        try:
            entry["barcode"] = extract_barcode_payload(pdf)
            flags["barcode_decoded"] = True
        except BarcodeError as e:
            log.warning("barcode decode failed for %s: %s", ref, e)
            entry["barcode"] = None
    ds.upsert_meta(ref, entry)
    return flags


def verify_cache(ds):
    """Deep-check every cached receipt and re-derive it from the PDF.

    For each PDF on disk: validate it's a real, non-trivial PDF, then re-extract
    text, re-parse line items, and re-decode the barcode (overwriting the
    sidecars/meta). Catches silent corruption and stale/incorrect cached data.
    Returns a summary including any corrupt PDFs (which should be re-downloaded).
    """
    summary = {"checked": 0, "corrupt_pdf": [], "reparsed": 0,
               "barcode_ok": 0, "barcode_null": []}
    for ref in sorted(ds.pdf_refs_on_disk()):
        p = ds.pdf_path(ref)
        try:
            blob = open(p, "rb").read()
        except OSError as e:
            log.warning("cannot read %s: %s", ref, e)
            summary["corrupt_pdf"].append(ref)
            continue
        if blob[:4] != b"%PDF" or len(blob) < 1024:
            log.warning("corrupt/short PDF for %s (%d bytes) — re-download it",
                        ref, len(blob))
            summary["corrupt_pdf"].append(ref)
            continue
        try:
            text = extract_text(p)
            ds.write_text(ref, text)
            ds.write_parsed(ref, parse_items(text))
            summary["reparsed"] += 1
        except Exception as e:  # noqa: BLE001 - non-fatal
            log.warning("text/parse failed for %s: %s", ref, e)
        try:
            ds.upsert_meta(ref, {"barcode": extract_barcode_payload(p)})
            summary["barcode_ok"] += 1
        except BarcodeError as e:
            log.warning("barcode decode failed for %s: %s", ref, e)
            ds.upsert_meta(ref, {"barcode": None})
            summary["barcode_null"].append(ref)
        summary["checked"] += 1
    return summary


def rebuild_from_disk(ds):
    ds.cleanup_tmp()
    summary = {"processed": 0, "meta_created": 0, "barcodes_decoded": 0,
               "still_null": [], "missing_pdf": []}
    refs = ds.pdf_refs_on_disk()
    for ref in sorted(refs):
        f = ensure_derived(ds, ref)
        summary["processed"] += 1
        summary["meta_created"] += int(f["meta_created"])
        summary["barcodes_decoded"] += int(f["barcode_decoded"])
    meta = ds.load_meta()
    for ref, m in meta.items():
        if ref == "_version":
            continue
        if ref not in refs:
            summary["missing_pdf"].append(ref)
        elif m.get("barcode") is None:
            summary["still_null"].append(ref)
    return summary
