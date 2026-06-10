import glob
import json
import os
import pytest
from lib.pdftext import extract_text
from lib.parse import parse_items

PARSED_ALL = "/Users/rez/projects/bunnings-tool/bunnings-receipt-helper/parsed_all.json"

# Receipts where PDFKit run-on lines made the prototype misread a quantity, so a
# prototype (code, qty) pair is NOT a subset of the (correct) stdlib output.
# Verified by line-price/total reconciliation during design — stdlib is correct.
KNOWN_PROTO_QTY_ERRORS = {"00120815624620240420", "01378046624620250125"}


@pytest.mark.corpus
def test_stdlib_is_superset_of_prototype(corpus_pdf_dir):
    if not os.path.exists(PARSED_ALL):
        pytest.skip("prototype parsed_all.json not present")
    proto = json.load(open(PARSED_ALL))
    by_ref = {}
    for date, store, code, desc, qty, price, ref in proto["items"]:
        by_ref.setdefault(ref, []).append((code, qty))

    equal = superset = 0
    not_superset = []
    for p in sorted(glob.glob(os.path.join(corpus_pdf_dir, "*.pdf"))):
        ref = os.path.basename(p)[:-4]
        if ref not in by_ref:
            continue
        mine = set((c, q) for (c, _d, q, _pr) in parse_items(extract_text(p)))
        proto_set = set(by_ref[ref])
        if mine == proto_set:
            equal += 1
        elif proto_set.issubset(mine):
            superset += 1
        elif ref not in KNOWN_PROTO_QTY_ERRORS:
            not_superset.append((ref, sorted(proto_set - mine)))
    # stdlib must never silently lose a real prototype item.
    assert not not_superset, f"stdlib lost items vs prototype: {not_superset[:5]}"
    # sanity: the bulk match exactly and the rest are documented improvements.
    assert equal >= 185, f"unexpectedly few exact matches: {equal}"
