"""The .env file is read at start-up, but never overrides what is already set in the shell."""
import os

from app.envfile import load_env


def test_env_file_fills_in_missing_settings_only(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text('# a comment\n\nHQ_T_ONE=abc\nexport HQ_T_TWO="quoted value"\nHQ_T_SHELL=from-file\nHQ_T_EMPTY=\nnot a setting\n',
                   encoding="utf-8")
    for k in ("HQ_T_ONE", "HQ_T_TWO", "HQ_T_EMPTY"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("HQ_T_SHELL", "from-shell")
    load_env(str(env))
    assert os.environ["HQ_T_ONE"] == "abc" and os.environ["HQ_T_TWO"] == "quoted value"
    assert os.environ["HQ_T_SHELL"] == "from-shell" and "HQ_T_EMPTY" not in os.environ
    for k in ("HQ_T_ONE", "HQ_T_TWO"):
        monkeypatch.delenv(k)
    load_env(str(tmp_path / "missing.env"))           # no file: nothing happens
