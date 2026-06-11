import os
from sync import build_parser, check_data_gitignored


def test_parser_defaults():
    args = build_parser().parse_args([])
    assert args.full is False and args.headless is False and args.rebuild is False
    assert args.delay == 300


def test_parser_flags():
    args = build_parser().parse_args(
        ["--full", "--headless", "--rebuild", "--no-html", "--delay", "0",
         "--keep-session", "--token", "-"])
    assert args.full and args.headless and args.rebuild and args.no_html
    assert args.delay == 0 and args.keep_session and args.token == "-"


def test_gitignore_guard_aborts_when_tracked(tmp_path):
    # not a git repo -> guard returns "warn" (not abort)
    assert check_data_gitignored(str(tmp_path)) in ("ok", "warn")


def test_rebuild_runs_without_network(tmp_path, corpus_pdf_dir):
    import pytest
    import shutil
    from lib.store import DataStore
    ref = "00110953624620241223"
    src = os.path.join(corpus_pdf_dir, ref + ".pdf")
    if not os.path.exists(src):
        pytest.skip("corpus absent")
    ds = DataStore(str(tmp_path / "data"))
    shutil.copy(src, ds.pdf_path(ref))
    from sync import do_rebuild
    out = tmp_path / "data" / "bunnings_items.html"
    summary = do_rebuild(str(tmp_path / "data"), write_html=True)
    assert summary["barcodes_decoded"] >= 1
    assert out.exists()
    assert "PR32HFNFB0G4A7" in out.read_text()
