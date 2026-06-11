import io
import pytest
from lib.auth import load_token, TokenError, creds_from_env


def test_token_from_stdin(monkeypatch):
    monkeypatch.setattr("sys.stdin", io.StringIO("  my-token-value\n"))
    assert load_token("-") == "my-token-value"


def test_token_from_file_outside_repo(tmp_path):
    f = tmp_path / "tok.txt"
    f.write_text("  filetoken\n")
    assert load_token("@" + str(f)) == "filetoken"


def test_token_file_inside_data_refused(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    f = data / "tok.txt"
    f.write_text("x")
    with pytest.raises(TokenError):
        load_token("@" + str(f), repo_root=str(tmp_path))


def test_bare_token_rejected():
    with pytest.raises(TokenError):
        load_token("rawtokenstring")  # no '-' and no '@' prefix


def test_creds_from_env(monkeypatch):
    monkeypatch.setenv("BUNNINGS_EMAIL", "a@b.com")
    monkeypatch.setenv("BUNNINGS_PASSWORD", "pw")
    e, p = creds_from_env()
    assert e == "a@b.com" and p == "pw"
