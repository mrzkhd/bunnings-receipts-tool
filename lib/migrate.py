"""One-time migration of the prototype corpus into the data store.

Copies PDFs and text into data/, and normalises the old receipts_meta.json
(keys=ref, values {date, loc, total, qty}) into the new schema (adds store,
barcode=None, keeps ISO date). Idempotent: copying is skip-if-exists.
"""
import glob
import json
import os


def migrate_corpus(ds, old_pdf_dir, old_text_dir, old_meta_path):
    old_meta = json.load(open(old_meta_path))
    count = 0
    for p in glob.glob(os.path.join(old_pdf_dir, "*.pdf")):
        ref = os.path.basename(p)[:-4]
        if not os.path.exists(ds.pdf_path(ref)):
            with open(p, "rb") as f:
                ds.write_pdf(ref, f.read())   # validates %PDF magic + atomic write
        # copy text sidecar if present
        tsrc = os.path.join(old_text_dir, ref + ".txt")
        if os.path.exists(tsrc) and ds.read_text(ref) is None:
            ds.write_text(ref, open(tsrc).read())
        m = old_meta.get(ref, {})
        ds.upsert_meta(ref, {
            "date": m.get("date", ""),
            "store": m.get("loc", m.get("store", "")),
            "total": m.get("total", ""),
            "qty": m.get("qty", ""),
            "barcode": None,
        })
        count += 1
    return count
