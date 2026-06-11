import os
import pytest
from lib.store import DataStore, SCHEMA_VERSION
from lib.migrate import migrate_corpus


def test_migrate_copies_and_normalises(tmp_path, corpus_pdf_dir):
    old_meta = "/Users/rez/projects/bunnings-tool/receipts_meta.json"
    if not os.path.exists(old_meta):
        pytest.skip("corpus absent")
    ds = DataStore(str(tmp_path))
    n = migrate_corpus(
        ds,
        old_pdf_dir=corpus_pdf_dir,
        old_text_dir="/Users/rez/projects/bunnings-tool/receipts/text",
        old_meta_path=old_meta,
    )
    assert n >= 200
    meta = ds.load_meta()
    assert meta["_version"] == SCHEMA_VERSION
    # every migrated entry has a barcode key (None until rebuild decodes)
    sample = next(k for k in meta if k != "_version")
    assert "barcode" in meta[sample]
    assert "store" in meta[sample]               # renamed from loc
    # PDFs copied into the store
    assert len(ds.pdf_refs_on_disk()) >= 200
