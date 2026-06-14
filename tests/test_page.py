from lib.page import render_page


def _sample():
    receipts = [
        {"ref": "00110953624620241223", "date": "2024-12-23", "store": "Hawthorn",
         "total": 7.20, "barcode": "PR32HFNFB0G4A7",
         "items": [["8720169251182", "GLOBE HALOGEN PHILIPS 2PK", 1, "$7.20"]]},
        {"ref": "NOBARCODE", "date": "2024-01-01", "store": "Box Hill",
         "total": 5.00, "barcode": None,
         "items": [["0012345678", "HAMMER", 1, "$5.00"]]},
    ]
    return receipts


def test_render_contains_payload_and_modal_hooks():
    html = render_page(_sample())
    assert "PR32HFNFB0G4A7" in html
    assert "GLOBE HALOGEN" in html
    # barcode payload carried as a data attribute for the JS SVG generator
    assert 'data-barcode="PR32HFNFB0G4A7"' in html
    # null barcode receipts still render, flagged for "unavailable"
    assert 'data-barcode=""' in html
    # offline: no external resources are LOADED (the SVG xmlns http URL is fine —
    # it is a namespace identifier, not a fetched resource).
    assert "<script src" not in html
    assert "<link" not in html
    assert 'src="http' not in html and "@import" not in html
    # client-side Code 128 generator present
    assert "code128svg" in html


def test_barcode_svg_is_responsive_on_mobile():
    html = render_page(_sample())
    # the modal barcode SVG must scale down to fit narrow (mobile) viewports
    # instead of overflowing off-screen at its intrinsic pixel width
    assert "#mbbc svg{max-width:100%;height:auto" in html
    # the modal box must clamp its width so max-width:90vw is actually enforced
    # and a wide SVG can't stretch the box past it (order-independent checks)
    mb_rule = html.split("#mb{", 1)[1].split("}", 1)[0]
    assert "max-width:90vw" in mb_rule and "overflow:hidden" in mb_rule


def test_render_is_deterministic():
    assert render_page(_sample()) == render_page(_sample())
