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
