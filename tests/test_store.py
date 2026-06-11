import json
import os
import pytest
from lib.store import (
    DataStore, SCHEMA_VERSION,
)


def test_atomic_meta_roundtrip(tmp_path):
    ds = DataStore(str(tmp_path))
    ds.upsert_meta("REF1", {"date": "2026-01-01T00:00:00+00:00",
                            "loc": "Test", "total": 9.5, "qty": 2, "barcode": None})
    ds2 = DataStore(str(tmp_path))
    meta = ds2.load_meta()
    assert meta["_version"] == SCHEMA_VERSION
    assert meta["REF1"]["loc"] == "Test"


def test_state_roundtrip(tmp_path):
    ds = DataStore(str(tmp_path))
    ds.save_state({"latest_receipt": "2026-06-02", "receipts": 207})
    assert ds.load_state()["latest_receipt"] == "2026-06-02"
    assert ds.load_state()["_version"] == SCHEMA_VERSION


def test_pdf_refs_on_disk_and_missing_meta(tmp_path):
    ds = DataStore(str(tmp_path))
    os.makedirs(ds.pdf_dir, exist_ok=True)
    open(os.path.join(ds.pdf_dir, "AAA.pdf"), "wb").write(b"%PDF")
    open(os.path.join(ds.pdf_dir, ".BBB.tmp"), "wb").write(b"partial")
    ds.upsert_meta("AAA", {"barcode": None})
    # CCC has neither pdf nor meta; AAA has both; .BBB.tmp is junk
    ds.cleanup_tmp()
    assert not os.path.exists(os.path.join(ds.pdf_dir, ".BBB.tmp"))
    assert ds.pdf_refs_on_disk() == {"AAA"}
    assert ds.refs_missing_meta() == set()  # AAA has meta


def test_write_pdf_atomic_validates_magic(tmp_path):
    ds = DataStore(str(tmp_path))
    ds.write_pdf("GOOD", b"%PDF-1.7\n" + b"x" * 2000)
    assert os.path.exists(os.path.join(ds.pdf_dir, "GOOD.pdf"))
    with pytest.raises(ValueError):
        ds.write_pdf("BAD", b"not a pdf")
