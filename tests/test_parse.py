import os
from lib.parse import parse_items

FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "sample_receipt.txt")


def test_parses_code_desc_qty_price():
    txt = open(FIXTURE).read()
    items = parse_items(txt)
    assert items == [
        ("8720169251182", "GLOBE HALOGEN PHILIPS 20W G4 12V CLEAR 2PK", 1, "$7.20"),
        ("0012345678", "HAMMER CLAW 16OZ", 2, "$25.00"),
    ]


def test_no_items_when_no_tax_invoice():
    assert parse_items("just some text\nTotal $5.00") == []
