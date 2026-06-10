"""Dev-only: cross-check lib.barcode payloads against macOS Vision ground truth.

macOS only (uses the Vision framework via osascript). Renders each PDF's
barcode strip to a PNG, asks Vision to decode it, and compares to our
pure-Python decode. Exits non-zero on any mismatch.

Usage: python3 tools/verify_barcodes.py /path/to/receipts/pdf
"""
import glob
import os
import platform
import struct
import subprocess
import sys
import tempfile
import zlib

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib.barcode import _find_barcode_image, extract_barcode_payload  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def _png(path, w, h, rgb):
    def chunk(t, d):
        c = t + d
        return struct.pack(">I", len(d)) + c + struct.pack(">I", zlib.crc32(c))
    sl = b"".join(b"\x00" + rgb[y * w * 3:(y + 1) * w * 3] for y in range(h))
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n"
                + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(sl))
                + chunk(b"IEND", b""))


def _vision(png_path):
    out = subprocess.run(
        ["osascript", "-l", "JavaScript", os.path.join(HERE, "_vision_decode.js"), png_path],
        capture_output=True, text=True)
    return out.stdout.strip()


def main(pdf_dir):
    if platform.system() != "Darwin":
        print("macOS-only (uses Vision). Skipping.")
        return 0
    pdfs = sorted(glob.glob(os.path.join(pdf_dir, "*.pdf")))
    mism, errs = [], []
    with tempfile.TemporaryDirectory() as td:
        for p in pdfs:
            ref = os.path.basename(p)[:-4]
            try:
                mine = extract_barcode_payload(p)
                with open(p, "rb") as f:
                    w, h, raw = _find_barcode_image(f.read())
                png = os.path.join(td, ref + ".png")
                # upscale 4x for reliable Vision detection
                S = 4
                up = bytearray(w * S * h * S * 3)
                for y in range(h * S):
                    for x in range(w * S):
                        src = ((y // S) * w + (x // S)) * 3
                        dst = (y * w * S + x) * 3
                        up[dst:dst + 3] = raw[src:src + 3]
                _png(png, w * S, h * S, bytes(up))
                truth = _vision(png)
                if truth and truth != "ERR" and truth != mine:
                    mism.append((ref, mine, truth))
            except Exception as e:  # noqa: BLE001 - dev tool, report everything
                errs.append((ref, repr(e)))
    print(f"checked {len(pdfs)} | mismatches {len(mism)} | errors {len(errs)}")
    for r in mism[:10]:
        print("MISMATCH", r)
    for r in errs[:10]:
        print("ERROR", r)
    return 1 if (mism or errs) else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else
                          "/Users/rez/projects/bunnings-tool/receipts/pdf"))
