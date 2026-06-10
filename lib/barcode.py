"""Extract the bottom Code 128 barcode payload from a Bunnings receipt PDF.

Pure stdlib. Finds the wide-short DeviceRGB image XObject, reads its middle
scanline, converts run lengths to module widths (measured per image, not
hardcoded), groups into 6-module symbols, and hands them to lib.code128.
"""
import re
import zlib
from math import gcd
from functools import reduce

from lib.code128 import decode_modules, Code128Error


class BarcodeError(Exception):
    pass


_IMG_RE = re.compile(
    rb"/Subtype\s*/Image\s*/Width\s+(\d+)\s*/Height\s+(\d+)"
    rb"\s*/ColorSpace\s*/DeviceRGB\s*/BitsPerComponent\s+8"
    rb"\s*/Filter\s*/FlateDecode\s*/Length\s+(\d+)\s*>>\s*stream\r?\n",
    re.S,
)


def _find_barcode_image(data):
    """Return (width, height, raw_rgb_bytes) for the wide-short image."""
    best = None
    for m in _IMG_RE.finditer(data):
        w, h, length = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if w > 3 * h:  # barcode strip is much wider than tall
            best = (w, h, m.end(), length)
    if best is None:
        raise BarcodeError("no wide-short image XObject found")
    w, h, off, length = best
    raw = zlib.decompress(data[off:off + length])
    if len(raw) != w * h * 3:
        raise BarcodeError("unexpected decompressed image size")
    return w, h, raw


def _scanline_bits(w, h, raw):
    """Middle row as a list of bits (1 = bar/black)."""
    y = h // 2
    base = y * w * 3
    return [1 if raw[base + x * 3] < 128 else 0 for x in range(w)]


def _runs(bits):
    runs = []
    cur, n = bits[0], 1
    for b in bits[1:]:
        if b == cur:
            n += 1
        else:
            runs.append((cur, n))
            cur, n = b, 1
    runs.append((cur, n))
    return runs


def _to_module_widths(runs):
    # Strip leading/trailing white quiet zones.
    if runs and runs[0][0] == 0:
        runs = runs[1:]
    if runs and runs[-1][0] == 0:
        runs = runs[:-1]
    if not runs:
        raise BarcodeError("no bars after quiet-zone strip")
    lengths = [n for _c, n in runs]
    # Module width = min run, cross-checked against GCD of all runs.
    module = min(lengths)
    g = reduce(gcd, lengths)
    if g and abs(g - module) <= 1:
        module = g
    widths = [max(1, round(n / module)) for n in lengths]
    return widths


def _group_symbols(widths):
    """Group module widths into symbols: 6 each, final STOP is 7."""
    # Total should be 6*k + 7. Validate before grouping.
    if (len(widths) - 7) % 6 != 0 or len(widths) < 13:
        raise BarcodeError(f"bad module-width count: {len(widths)}")
    symbols = []
    i = 0
    while i + 6 <= len(widths) - 7:
        symbols.append(widths[i:i + 6])
        i += 6
    symbols.append(widths[i:i + 7])  # STOP
    return symbols


def extract_barcode_payload(pdf_path):
    """Full pipeline: PDF path -> decoded payload string. Raises BarcodeError."""
    with open(pdf_path, "rb") as f:
        data = f.read()
    w, h, raw = _find_barcode_image(data)
    bits = _scanline_bits(w, h, raw)
    widths = _to_module_widths(_runs(bits))
    symbols = _group_symbols(widths)
    try:
        return decode_modules(symbols)
    except Code128Error as e:
        raise BarcodeError(str(e)) from e
