"""Parse Bunnings receipt text into line items. Ported from the prototype
parse_receipts.py, refactored into a pure function over a text string.

Returns a list of (code, description, qty, price) tuples.
"""
import re

_price_re = re.compile(r"\$-?\d[\d,]*\.\d{2}")
_code_re = re.compile(r"^\*?\d{6,14}\b")
_qty_re = re.compile(r"(\d+)\s*@\s*\$")


def _is_stop(line):
    if "SubTotal" in line:
        return True
    return bool(re.match(
        r'^(Total |GST|EFT|CASH|CARD|Rounding|Change|VISA|MASTERCARD|AMEX|'
        r'Flybuys|EFTPOS|AMOUNT|"\*")', line))


def parse_items(text):
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    started = False
    cur = None
    raw_items = []
    for l in lines:
        if "** TAX INVOICE **" in l or l in ("Sale", "Refund", "Return"):
            started = True
            continue
        if not started:
            continue
        if _is_stop(l):
            if cur:
                raw_items.append(cur)
                cur = None
            break
        if _code_re.match(l):
            if cur:
                raw_items.append(cur)
            cur = l
        elif cur is not None:
            cur += " " + l
    if cur:
        raw_items.append(cur)

    out = []
    for it in raw_items:
        prices = _price_re.findall(it)
        price = prices[-1] if prices else ""
        cm = _code_re.match(it)
        code = cm.group(0) if cm else ""
        qm = _qty_re.search(it)
        qty = int(qm.group(1)) if qm else 1
        desc = _price_re.sub("", it)
        desc = re.sub(r"^\*?\d{6,14}\s*", "", desc)
        desc = re.sub(r"\b\d+\s*@\s*", "", desc)
        desc = re.sub(r"\(Orig:\s*\)", "", desc)
        desc = re.sub(r"\s+", " ", desc).strip(" -")
        if desc:
            out.append((code, desc, qty, price))
    return out
