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
import zlib

_BFCHAR = re.compile(rb"beginbfchar(.*?)endbfchar", re.S)
_BFRANGE = re.compile(rb"beginbfrange(.*?)endbfrange", re.S)
_PAIR = re.compile(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>")
_TRIPLE = re.compile(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>")
_TJ = re.compile(rb"<([0-9A-Fa-f]+)>\s*Tj")
_TJ_ARR = re.compile(rb"\[(.*?)\]\s*TJ", re.S)
_HEX_IN_ARR = re.compile(rb"<([0-9A-Fa-f]+)>")
_SPLIT = re.compile(rb"(?:Td|TD|T\*|Tm|BT|ET)")


def _flate_streams(data):
    for m in re.finditer(rb"stream\r?\n", data):
        start = m.end()
        end = data.find(b"endstream", start)
        if end == -1:
            continue
        try:
            yield zlib.decompress(data[start:end])
        except zlib.error:
            continue  # image or non-flate stream


def _build_cmap(streams):
    """Union all ToUnicode bfchar/bfrange entries -> {glyph_code: char}."""
    cmap = {}
    for dec in streams:
        if b"beginbfchar" not in dec and b"beginbfrange" not in dec:
            continue
        for block in _BFCHAR.findall(dec):
            for src, dst in _PAIR.findall(block):
                cmap[int(src, 16)] = chr(int(dst, 16))
        for block in _BFRANGE.findall(dec):
            for lo, hi, dst in _TRIPLE.findall(block):
                lo, hi, dst = int(lo, 16), int(hi, 16), int(dst, 16)
                for k in range(lo, hi + 1):
                    cmap[k] = chr(dst + (k - lo))
    return cmap


def _decode_hex(h, cmap):
    h = h.decode("ascii")
    return "".join(cmap.get(int(h[i:i + 4], 16), "") for i in range(0, len(h), 4))


def extract_text(pdf_path):
    with open(pdf_path, "rb") as f:
        data = f.read()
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
