from pathlib import Path

import autostart


def test_launcher_runs_agent_hq_in_the_background():
    text = autostart.launcher_text(r"C:\Py\pythonw.exe", Path(r"D:\Projects\content-agents"))
    assert 'cd /d "D:\\Projects\\content-agents"' in text
    assert '"C:\\Py\\pythonw.exe" "D:\\Projects\\content-agents\\run.py" --background' in text
    assert text.startswith("@echo off\r\n")


def test_the_tunnel_starts_too_when_a_domain_is_set(tmp_path):
    text = autostart.launcher_text(r"C:\Py\pythonw.exe", Path(r"D:\P"), ngrok=r"C:\ngrok.exe", domain="calm-bird.ngrok-free.app")
    assert 'http --domain=calm-bird.ngrok-free.app 5057' in text
    assert "ngrok" not in autostart.launcher_text(r"C:\Py\pythonw.exe", Path(r"D:\P"))
    (tmp_path / ".env").write_text("A=1\nNGROK_DOMAIN=https://Calm-Bird.ngrok-free.app/\n", encoding="utf-8")
    assert autostart.tunnel_domain(tmp_path) == "calm-bird.ngrok-free.app"
    (tmp_path / ".env").write_text("NGROK_DOMAIN=evil.example.com & del *\n", encoding="utf-8")
    assert autostart.tunnel_domain(tmp_path) == ""


def test_install_and_remove_only_touch_the_given_folder(tmp_path):
    target = autostart.install(tmp_path, start=False)
    assert target == tmp_path / autostart.NAME and target.exists()
    assert "run.py" in target.read_text(encoding="utf-8")
    assert autostart.remove(tmp_path) is True
    assert not target.exists()
    assert autostart.remove(tmp_path) is False


def test_windowless_python_falls_back_to_the_same_python(tmp_path):
    exe = tmp_path / "python.exe"
    exe.write_text("")
    assert autostart.windowless_python(str(exe)) == str(exe)
    (tmp_path / "pythonw.exe").write_text("")
    assert autostart.windowless_python(str(exe)) == str(tmp_path / "pythonw.exe")
