"""Text extractor scoped to Bunnings receipt PDFs (stdlib only).

These receipts store text as HEX-CODED CID GLYPHS (e.g. `<000D000D…> Tj`), not
literal strings, so plain string-grabbing yields nothing. The extractor:
  1. decompresses every FlateDecode stream,
  2. builds a glyph-code -> Unicode map from the embedded ToUnicode CMap streams
     (`beginbfchar` / `beginbfrange`), unioned across all fonts in the document,
  3. decodes `<hex> Tj` and `[ … ] TJ` operators, breaking a line whenever a
     text-positioning operator (Td/TD/T*/Tm/BT/ET) appears.

This is NOT a general PDF engine; it targets the single-generator receipt layout
and was validated against all 207 corpus PDFs (see Task 6): it reproduces the old
PDFKit output exactly on 189 receipts and is strictly more accurate on the rest
(PDFKit mangled run-on lines). The global-union CMap is safe here because the
font subsets share the Adobe-Identity-UCS code space without conflicting glyphs
in this corpus; a per-font map can be added later if a conflicting PDF appears.
"""
import re
import sys
import zlib

# Hardening caps (defence in depth — these PDFs come from the user's own account,
# but a malformed/hostile PDF must not be able to exhaust memory).
MAX_PDF_BYTES = 64 * 1024 * 1024      # refuse absurdly large input files
MAX_STREAM_BYTES = 32 * 1024 * 1024   # per decompressed stream
MAX_TOTAL_INFLATED = 256 * 1024 * 1024  # across all streams in one PDF
MAX_CMAP_RANGE = 0xFFFF               # ToUnicode source codes are <=4 bytes

_BFCHAR = re.compile(rb"beginbfchar(.*?)endbfchar", re.S)
_BFRANGE = re.compile(rb"beginbfrange(.*?)endbfrange", re.S)
_PAIR = re.compile(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>")
_TRIPLE = re.compile(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>")
_TJ = re.compile(rb"<([0-9A-Fa-f]+)>\s*Tj")
_TJ_ARR = re.compile(rb"\[(.*?)\]\s*TJ", re.S)
_HEX_IN_ARR = re.compile(rb"<([0-9A-Fa-f]+)>")
_SPLIT = re.compile(rb"(?:Td|TD|T\*|Tm|BT|ET)")


def _inflate_capped(blob, remaining):
    """Decompress `blob` in chunks, aborting if it exceeds MAX_STREAM_BYTES or
    `remaining` total budget. Returns bytes, or None if not flate / over cap."""
    cap = min(MAX_STREAM_BYTES, remaining)
    d = zlib.decompressobj()
    out = bytearray()
    try:
        for i in range(0, len(blob), 65536):
            out += d.decompress(blob[i:i + 65536], cap - len(out) + 1)
            if len(out) > cap:
                return None  # decompression bomb — skip this stream
            if d.eof:
                break
    except zlib.error:
        return None  # image or non-flate stream
    return bytes(out)


def _flate_streams(data):
    budget = MAX_TOTAL_INFLATED
    for m in re.finditer(rb"stream\r?\n", data):
        start = m.end()
        end = data.find(b"endstream", start)
        if end == -1:
            continue
        dec = _inflate_capped(data[start:end], budget)
        if dec is None:
            continue
        budget -= len(dec)
        if budget <= 0:
            break  # total inflated cap hit for this PDF
        yield dec


def _build_cmap(streams):
    """Union all ToUnicode bfchar/bfrange entries -> {glyph_code: char}."""
    cmap = {}
    for dec in streams:
        if b"beginbfchar" not in dec and b"beginbfrange" not in dec:
            continue
        for block in _BFCHAR.findall(dec):
            for src, dst in _PAIR.findall(block):
                d = int(dst, 16)
                if d <= sys.maxunicode:
                    cmap[int(src, 16)] = chr(d)
        for block in _BFRANGE.findall(dec):
            for lo, hi, dst in _TRIPLE.findall(block):
                lo, hi, dst = int(lo, 16), int(hi, 16), int(dst, 16)
                # Reject malformed/oversized ranges instead of expanding them.
                if hi < lo or hi - lo > MAX_CMAP_RANGE:
                    continue
                for k in range(lo, hi + 1):
                    val = dst + (k - lo)
                    if val <= sys.maxunicode:
                        cmap[k] = chr(val)
    return cmap


def _decode_hex(h, cmap):
    h = h.decode("ascii")
    return "".join(cmap.get(int(h[i:i + 4], 16), "") for i in range(0, len(h), 4))


def extract_text(pdf_path):
    with open(pdf_path, "rb") as f:
        data = f.read(MAX_PDF_BYTES + 1)
    if len(data) > MAX_PDF_BYTES:
        raise ValueError(f"PDF exceeds {MAX_PDF_BYTES} byte cap: {pdf_path}")
    streams = list(_flate_streams(data))
    cmap = _build_cmap(streams)
    lines = []
    for c in streams:
        if b"BT" not in c:
            continue
        for seg in _SPLIT.split(c):
            hexes = _TJ.findall(seg)
            for arr in _TJ_ARR.findall(seg):
                hexes += _HEX_IN_ARR.findall(arr)
            if hexes:
                line = "".join(_decode_hex(h, cmap) for h in hexes)
                if line.strip():
                    lines.append(line.strip())
    return "\n".join(lines)
