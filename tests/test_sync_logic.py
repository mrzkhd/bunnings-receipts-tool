from lib.sync_logic import compute_window, MAX_PAGES, redact


def test_full_window_when_no_state():
    start, end = compute_window(state={}, today="2026-06-10", full=False)
    assert start == "2019-01-01T00:00:00"          # earliest sane default
    assert end == "2026-06-11T00:00:00"            # today + 1


def test_incremental_window_overlaps_three_days():
    state = {"latest_receipt": "2026-06-02"}
    start, end = compute_window(state=state, today="2026-06-10", full=False)
    assert start == "2026-05-30T00:00:00"          # latest - 3 days
    assert end == "2026-06-11T00:00:00"


def test_full_flag_forces_full_window_even_with_state():
    state = {"latest_receipt": "2026-06-02"}
    start, _ = compute_window(state=state, today="2026-06-10", full=True)
    assert start == "2019-01-01T00:00:00"


def test_max_pages_is_bounded():
    assert 50 <= MAX_PAGES <= 1000


def test_redact_hides_secrets():
    assert redact("Bearer abc.def.ghi") == "Bearer ***"
    assert redact("clientid: SECRET token=XYZ") == "clientid: *** token=***"
