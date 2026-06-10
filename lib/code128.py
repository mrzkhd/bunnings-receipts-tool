"""Pure-Python Code 128 encode/decode at the module-width level.

The decoder consumes a list of "symbols", each a list of 6 integer module
widths (bar,space,bar,space,bar,space), except the final STOP symbol which has
7 (the trailing bar). The caller (lib.barcode) is responsible for turning a
barcode image into these normalised module widths. No quiet zones here.
"""

# The 107 Code 128 patterns, index = symbol value 0..106. Each is the module
# widths b,s,b,s,b,s; value 106 = STOP (7 widths). This table is the canonical
# Code 128 set and was VERIFIED end to end: it decodes a real receipt barcode to
# "PR32HFNFB0G4A7" with a passing mod-103 checksum. Do not hand-edit — a single
# misplaced entry silently breaks every real decode while round-trip tests still
# pass. Length MUST be 107.
_PATTERNS = (
    "212222 222122 222221 121223 121322 131222 122213 122312 132212 221213 "
    "221312 231212 112232 122132 122231 113222 123122 123221 223211 221132 "
    "221231 213212 223112 312131 311222 321122 321221 312212 322112 322211 "
    "212123 212321 232121 111323 131123 131321 112313 132113 132311 211313 "
    "231113 231311 112133 112331 132131 113123 113321 133121 313121 211331 "
    "231131 213113 213311 213131 311123 311321 331121 312113 312311 332111 "
    "314111 221411 431111 111224 111422 121124 121421 141122 141221 112214 "
    "112412 122114 122411 142112 142211 241211 221114 413111 241112 134111 "
    "111242 121142 121241 114212 124112 124211 411212 421112 421211 212141 "
    "214121 412121 111143 111341 131141 114113 114311 411113 411311 113141 "
    "114131 311141 411131 211412 211214 211232 2331112"
).split()
assert len(_PATTERNS) == 107, "Code 128 table must have exactly 107 entries"

START_A, START_B, START_C = 103, 104, 105
STOP = 106
_CODE_FNC = {103: "A", 104: "B", 105: "C"}

# Value tables for code set B (values 0..94 map to ASCII 32..126).
_VALUE_TO_B = {i: chr(32 + i) for i in range(95)}


class Code128Error(Exception):
    pass


def _pattern_to_value():
    return {p: i for i, p in enumerate(_PATTERNS)}


_PAT2VAL = _pattern_to_value()


def decode_modules(symbols):
    """symbols: list of lists of module widths. Returns the decoded payload."""
    if len(symbols) < 4:
        raise Code128Error("too few symbols")
    # Map each symbol's widths to a value via the pattern table.
    values = []
    for i, s in enumerate(symbols):
        key = "".join(str(w) for w in s)
        if key not in _PAT2VAL:
            raise Code128Error(f"unknown pattern at symbol {i}: {key}")
        values.append(_PAT2VAL[key])
    if values[-1] != STOP:
        raise Code128Error("missing STOP")
    start = values[0]
    if start not in _CODE_FNC:
        raise Code128Error("missing START")
    data = values[1:-2]          # between START and (check, STOP)
    check = values[-2]
    # Checksum: (start + sum(i*value)) % 103
    total = start + sum((i + 1) * v for i, v in enumerate(data))
    if total % 103 != check:
        raise Code128Error("checksum mismatch")
    # Interpret data with code-set switching.
    out = []
    mode = _CODE_FNC[start]
    i = 0
    while i < len(data):
        v = data[i]
        if mode == "C":
            if v == 99:          # CODE C -> C (no-op)
                i += 1
                continue
            if v == 100:         # CODE B
                mode = "B"
                i += 1
                continue
            if v == 101:         # CODE A
                mode = "A"
                i += 1
                continue
            if v == 102:         # FNC1
                i += 1
                continue
            out.append("%02d" % v)
            i += 1
        else:  # A or B (printable subset is identical for our payloads)
            if v == 99:          # CODE C
                mode = "C"
                i += 1
                continue
            if v == 100:         # CODE B
                mode = "B"
                i += 1
                continue
            if v == 101:         # CODE A
                mode = "A"
                i += 1
                continue
            if v == 102:         # FNC1
                i += 1
                continue
            if v in _VALUE_TO_B:
                out.append(_VALUE_TO_B[v])
            i += 1
    return "".join(out)


def encode_to_modules(payload):
    """Encode an ASCII payload to a symbol list (for tests + the HTML SVG port).

    Uses a simple but valid strategy: Start-C while >=2 leading digits remain,
    else Start-B; switch between B and C as runs of digits appear. Mirrors the
    JS generator in lib/page.py so round-trip tests are meaningful.
    """
    syms = []  # list of integer values

    def is_digit_run(s, i, n):
        return all(i + k < len(s) and s[i + k].isdigit() for k in range(n))

    # Choose start code.
    if is_digit_run(payload, 0, 2):
        mode = "C"
        syms.append(START_C)
    else:
        mode = "B"
        syms.append(START_B)
    i = 0
    while i < len(payload):
        if mode == "C":
            if is_digit_run(payload, i, 2):
                syms.append(int(payload[i:i + 2]))
                i += 2
            else:
                syms.append(100)
                mode = "B"      # CODE B
        else:
            # switch to C if 4+ digits remain (worthwhile)
            if is_digit_run(payload, i, 4):
                syms.append(99)
                mode = "C"        # CODE C
            else:
                syms.append(ord(payload[i]) - 32)
                i += 1
    check = (syms[0] + sum((k + 1) * v for k, v in enumerate(syms[1:]))) % 103
    syms.append(check)
    syms.append(STOP)
    return [[int(c) for c in _PATTERNS[v]] for v in syms]
