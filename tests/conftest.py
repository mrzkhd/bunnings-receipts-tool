import os
import pytest

# Absolute path to the existing real-receipt corpus used for validation tests.
CORPUS_PDF = "/Users/rez/projects/bunnings-tool/receipts/pdf"
CORPUS_TEXT = "/Users/rez/projects/bunnings-tool/receipts/text"
CORPUS_META = "/Users/rez/projects/bunnings-tool/receipts_meta.json"


def _have_corpus():
    return os.path.isdir(CORPUS_PDF) and os.path.isdir(CORPUS_TEXT)


@pytest.fixture
def corpus_pdf_dir():
    if not _have_corpus():
        pytest.skip("real corpus not present")
    return CORPUS_PDF


@pytest.fixture
def corpus_text_dir():
    if not _have_corpus():
        pytest.skip("real corpus not present")
    return CORPUS_TEXT
