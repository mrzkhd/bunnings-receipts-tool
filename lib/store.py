"""On-disk data store for the receipt corpus. All personal data lives here.

Layout (under data_dir):
  receipts/pdf/{ref}.pdf
  receipts/text/{ref}.txt
  receipts/parsed/{ref}.json   # list of [code, desc, qty, price]
  receipts_meta.json           # {_version, <ref>: {date, loc, total, qty, barcode}}
  state.json                   # {_version, latest_receipt, receipts, ...}
  .listing_tmp.json            # listing checkpoint (transient)

All JSON writes are atomic (temp + os.replace). PDF writes validate magic bytes
and go through a hidden .tmp then os.replace, so an interrupted run never leaves
a named-but-corrupt PDF.
"""
import glob
import json
import os

SCHEMA_VERSION = 1
_PDF_MIN_BYTES = 1024


class DataStore:
    def __init__(self, data_dir):
        self.data_dir = data_dir
        self.pdf_dir = os.path.join(data_dir, "receipts", "pdf")
        self.text_dir = os.path.join(data_dir, "receipts", "text")
        self.parsed_dir = os.path.join(data_dir, "receipts", "parsed")
        self.meta_path = os.path.join(data_dir, "receipts_meta.json")
        self.state_path = os.path.join(data_dir, "state.json")
        self.listing_path = os.path.join(data_dir, ".listing_tmp.json")
        for d in (self.pdf_dir, self.text_dir, self.parsed_dir):
            os.makedirs(d, exist_ok=True)

    # ---- atomic json ----
    def _read_json(self, path, default):
        if not os.path.exists(path):
            return dict(default)
        with open(path) as f:
            return json.load(f)

    def _write_json(self, path, obj):
        tmp = path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(obj, f, ensure_ascii=False, indent=0)
        os.replace(tmp, path)

    # ---- meta ----
    def load_meta(self):
        return self._read_json(self.meta_path, {"_version": SCHEMA_VERSION})

    def upsert_meta(self, ref, entry):
        meta = self.load_meta()
        meta.setdefault("_version", SCHEMA_VERSION)
        existing = meta.get(ref, {})
        existing.update(entry)
        meta[ref] = existing
        self._write_json(self.meta_path, meta)

    # ---- state ----
    def load_state(self):
        return self._read_json(self.state_path, {"_version": SCHEMA_VERSION})

    def save_state(self, state):
        state = dict(state)
        state["_version"] = SCHEMA_VERSION
        self._write_json(self.state_path, state)

    # ---- pdf ----
    def write_pdf(self, ref, content):
        if content[:4] != b"%PDF" or len(content) < _PDF_MIN_BYTES:
            raise ValueError(f"not a valid PDF for {ref} ({len(content)} bytes)")
        tmp = os.path.join(self.pdf_dir, "." + ref + ".tmp")
        with open(tmp, "wb") as f:
            f.write(content)
        os.replace(tmp, os.path.join(self.pdf_dir, ref + ".pdf"))

    def pdf_path(self, ref):
        return os.path.join(self.pdf_dir, ref + ".pdf")

    def pdf_refs_on_disk(self):
        return {os.path.basename(p)[:-4]
                for p in glob.glob(os.path.join(self.pdf_dir, "*.pdf"))}

    def cleanup_tmp(self):
        removed = 0
        for d in (self.pdf_dir, self.text_dir, self.parsed_dir):
            for p in glob.glob(os.path.join(d, ".*.tmp")):
                os.remove(p)
                removed += 1
        for p in (self.meta_path + ".tmp", self.state_path + ".tmp"):
            if os.path.exists(p):
                os.remove(p)
                removed += 1
        return removed

    def refs_missing_meta(self):
        meta = self.load_meta()
        return {r for r in self.pdf_refs_on_disk() if r not in meta}

    # ---- text / parsed sidecars ----
    def write_text(self, ref, text):
        tmp = os.path.join(self.text_dir, "." + ref + ".tmp")
        with open(tmp, "w") as f:
            f.write(text)
        os.replace(tmp, os.path.join(self.text_dir, ref + ".txt"))

    def read_text(self, ref):
        p = os.path.join(self.text_dir, ref + ".txt")
        return open(p).read() if os.path.exists(p) else None

    def write_parsed(self, ref, items):
        tmp = os.path.join(self.parsed_dir, "." + ref + ".tmp")
        with open(tmp, "w") as f:
            json.dump(items, f)
        os.replace(tmp, os.path.join(self.parsed_dir, ref + ".json"))

    def read_parsed(self, ref):
        p = os.path.join(self.parsed_dir, ref + ".json")
        return json.load(open(p)) if os.path.exists(p) else None

    # ---- listing checkpoint ----
    def save_listing(self, refs_meta):
        self._write_json(self.listing_path, refs_meta)

    def load_listing(self):
        if not os.path.exists(self.listing_path):
            return []
        with open(self.listing_path) as f:
            return json.load(f)

    def clear_listing(self):
        if os.path.exists(self.listing_path):
            os.remove(self.listing_path)
