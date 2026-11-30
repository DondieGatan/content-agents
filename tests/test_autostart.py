from pathlib import Path

import autostart


def test_launcher_runs_agent_hq_in_the_background():
    text = autostart.launcher_text(r"C:\Py\pythonw.exe", Path(r"D:\Projects\content-agents"))
    assert 'cd /d "D:\\Projects\\content-agents"' in text
    assert '"C:\\Py\\pythonw.exe" "D:\\Projects\\content-agents\\run.py" --background' in text
    assert text.startswith("@echo off\r\n")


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
