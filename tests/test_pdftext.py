import glob
import os
import pytest
from lib.pdftext import extract_text


@pytest.mark.corpus
def test_extract_contains_key_tokens(corpus_pdf_dir):
    # On a known receipt, the extracted text must contain the human-visible
    # tokens the parser relies on: a total, the TAX INVOICE marker, and an
    # item code. Whitespace may differ from PDFKit; presence must not.
    p = os.path.join(corpus_pdf_dir, "00110953624620241223.pdf")
    txt = extract_text(p)
    flat = txt.replace(" ", "").replace("\n", "")
    assert "TAXINVOICE" in flat.upper()
    assert "Total" in txt
    assert "8720169251182" in flat  # an item code on this receipt


@pytest.mark.corpus
def test_extract_runs_on_sample(corpus_pdf_dir):
    pdfs = sorted(glob.glob(os.path.join(corpus_pdf_dir, "*.pdf")))[:10]
    for p in pdfs:
        txt = extract_text(p)
        assert isinstance(txt, str) and len(txt) > 50
