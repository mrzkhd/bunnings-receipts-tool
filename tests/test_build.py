import os
import pytest
from lib.store import DataStore
from lib.build import receipts_from_store, rebuild_from_disk


def test_receipts_from_store_merges_meta_and_parsed(tmp_path):
    ds = DataStore(str(tmp_path))
    ds.upsert_meta("R1", {"date": "2026-01-02T00:00:00+00:00", "loc": "Kew",
                          "total": 9.0, "qty": 1, "barcode": "PR32HFNFB0G4A7"})
    ds.write_parsed("R1", [["123456", "WIDGET", 1, "$9.00"]])
    receipts = receipts_from_store(ds)
    assert len(receipts) == 1
    r = receipts[0]
    assert r["ref"] == "R1" and r["store"] == "Kew"
    assert r["barcode"] == "PR32HFNFB0G4A7"
    assert r["items"] == [["123456", "WIDGET", 1, "$9.00"]]


def test_rebuild_backfills_missing_meta_from_pdf(tmp_path, corpus_pdf_dir):
    # copy one real PDF in, with NO meta entry -> rebuild must backfill + decode
    ds = DataStore(str(tmp_path))
    ref = "00110953624620241223"
    src = os.path.join(corpus_pdf_dir, ref + ".pdf")
    if not os.path.exists(src):
        pytest.skip("corpus absent")
    import shutil
    shutil.copy(src, ds.pdf_path(ref))
    summary = rebuild_from_disk(ds)
    meta = ds.load_meta()
    assert ref in meta
    assert meta[ref]["barcode"] == "PR32HFNFB0G4A7"
    assert summary["barcodes_decoded"] >= 1
