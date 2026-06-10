import os
import pytest
from lib.barcode import extract_barcode_payload, BarcodeError

# Known payloads decoded via macOS Vision during design (ground truth).
KNOWN = {
    "00110953624620241223": "PR32HFNFB0G4A7",
    "00112492624620241224": "PR33T7E8P5EGA8",
    "00114393624620240918": "PR35J8CL00U40M",
    "00116245624620240414": "PR377SOUD2TJGU",
}


@pytest.mark.corpus
@pytest.mark.parametrize("ref,expected", list(KNOWN.items()))
def test_known_payloads(corpus_pdf_dir, ref, expected):
    pdf = os.path.join(corpus_pdf_dir, ref + ".pdf")
    assert extract_barcode_payload(pdf) == expected
