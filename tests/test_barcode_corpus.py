import glob
import os
import pytest
from lib.barcode import extract_barcode_payload, BarcodeError


@pytest.mark.corpus
def test_all_corpus_pdfs_decode(corpus_pdf_dir):
    pdfs = sorted(glob.glob(os.path.join(corpus_pdf_dir, "*.pdf")))
    assert len(pdfs) >= 200
    failures = []
    payloads = {}
    for p in pdfs:
        ref = os.path.basename(p)[:-4]
        try:
            payloads[ref] = extract_barcode_payload(p)
        except BarcodeError as e:
            failures.append((ref, str(e)))
    # Every payload is a "PR..." token (14 or 15 chars in this corpus, verified
    # against macOS Vision). The decoder only returns a payload when the mod-103
    # checksum passes, so a returned value is already strong evidence of a correct
    # read; the shape check is a secondary guard.
    bad_shape = [(r, v) for r, v in payloads.items()
                 if not (v.startswith("PR") and 12 <= len(v) <= 18)]
    assert not failures, f"{len(failures)} decode failures: {failures[:5]}"
    assert not bad_shape, f"unexpected payload shapes: {bad_shape[:5]}"
