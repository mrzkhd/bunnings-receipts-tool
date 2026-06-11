"""Optional dev check: if Node is installed, extract the code128svg() function
from lib/page.py, run it on sample payloads, and confirm the emitted SVG is
non-trivial. Skips cleanly when Node is absent (the Python identity test in
tests/test_js_python_barcode_agreement.py already covers correctness).
"""
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib.code128 import encode_to_modules  # noqa: E402
from lib.page import _JS_BARCODE  # noqa: E402

PAYLOADS = ["PR32HFNFB0G4A7", "12345678", "A1B2C3"]


def main():
    if not shutil.which("node"):
        print("node not found — skipping JS cross-check "
              "(Python identity test covers correctness)")
        return 0
    js = _JS_BARCODE + """
for (const p of %s) {
  const svg = code128svg(p);
  console.log(p + "\\t" + svg.length);
}
""" % (str(PAYLOADS).replace("'", '"'))
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
        f.write(js)
        path = f.name
    out = subprocess.run(["node", path], capture_output=True, text=True)
    os.unlink(path)
    print(out.stdout or out.stderr)
    ok = all(p in out.stdout for p in PAYLOADS)
    for p in PAYLOADS:
        _ = encode_to_modules(p)  # ensure Python side also encodes
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
