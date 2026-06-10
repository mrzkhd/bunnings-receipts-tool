from lib.code128 import decode_modules, Code128Error
import pytest

# "PR32HFNFB0G4A7" encoded with Start-B then Code-C as observed in real receipts.
# These module-width sextets are the canonical Code 128 patterns; the decoder
# must turn them back into the payload. Built via the encoder table so the test
# is self-contained and does not depend on a real PDF.
from lib.code128 import encode_to_modules  # implemented in same module


def test_roundtrip_alnum():
    payload = "PR32HFNFB0G4A7"
    mods = encode_to_modules(payload)
    assert decode_modules(mods) == payload


def test_roundtrip_pure_numeric_uses_code_c():
    payload = "12345678"
    mods = encode_to_modules(payload)
    assert decode_modules(mods) == payload


def test_bad_symbol_raises():
    payload = "PR32HFNFB0G4A7"
    mods = encode_to_modules(payload)
    # Replace a data symbol with widths that match no Code 128 pattern.
    mods[1] = [9, 9, 9, 9, 9, 9]
    with pytest.raises(Code128Error):
        decode_modules(mods)


def test_quiet_zone_tolerant_module_list():
    # decode_modules takes ONLY bar/space module widths (no quiet zone);
    # encode_to_modules must not emit quiet zones.
    payload = "A1"
    mods = encode_to_modules(payload)
    # each symbol is 6 module-widths; structure: start + data + check + stop(7)
    assert all(len(s) == 6 for s in mods[:-1])
    assert len(mods[-1]) == 7  # stop pattern has an extra terminating bar
