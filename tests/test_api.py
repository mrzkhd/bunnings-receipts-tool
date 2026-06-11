from lib.api import (
    rewrite_serve_url, client_id, search_body, shape_listing, DEFAULT_CLIENT_ID,
)


def test_rewrite_serve_url():
    assert rewrite_serve_url("https://apis.prod.bunnings.com.au/v1/cos/x") == "/_apis/v1/cos/x"


def test_client_id_env_override(monkeypatch):
    monkeypatch.setenv("BUNNINGS_CLIENT_ID", "OVERRIDE")
    assert client_id() == "OVERRIDE"
    monkeypatch.delenv("BUNNINGS_CLIENT_ID")
    assert client_id() == DEFAULT_CLIENT_ID


def test_search_body():
    b = search_body("2026-06-01T00:00:00", "2026-06-11T00:00:00")
    assert b == {"transactionSource": "INSTORE",
                 "start": "2026-06-01T00:00:00", "end": "2026-06-11T00:00:00"}


def test_shape_listing_extracts_fields():
    raw = {"data": {"items": [
        {"transactionRef": "REF1", "transactionDate": "2026-06-02T00:00:00+00:00",
         "locationDescription": "Hawthorn", "totalAmount": 28.9, "itemQuantity": 9}],
        "_meta": {"continuationToken": "TOK"}}}
    items, token = shape_listing(raw)
    assert token == "TOK"
    assert items[0] == {"ref": "REF1", "date": "2026-06-02T00:00:00+00:00",
                        "store": "Hawthorn", "total": 28.9, "qty": 9}
