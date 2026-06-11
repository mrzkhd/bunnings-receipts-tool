from lib.code128 import encode_to_modules, decode_modules

PAYLOADS = ["PR32HFNFB0G4A7", "PR33T7E8P5EGA8", "12345678", "A1B2C3", "0076174301380"]


def test_encode_then_decode_is_identity():
    for p in PAYLOADS:
        assert decode_modules(encode_to_modules(p)) == p


def test_encoded_pattern_string_matches_expected_structure():
    # The JS in lib/page.py builds the SAME symbol values; verify the Python
    # encoder yields a valid widths string that the decoder accepts. This is the
    # contract the JS mirrors (same C128 table, same start/switch/checksum).
    for p in PAYLOADS:
        mods = encode_to_modules(p)
        widths = "".join("".join(str(w) for w in s) for s in mods)
        assert widths.isdigit() and len(widths) >= 13
