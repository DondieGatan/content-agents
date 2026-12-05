import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from types import SimpleNamespace

import autostart

ROOT = Path(autostart.__file__).resolve().parent


def test_the_keep_running_task_checks_every_minute_and_is_never_ended_by_windows():
    xml = autostart.task_xml(r"C:\Py\pythonw.exe", r"PC\me & co", Path(r"D:\Projects\content-agents"))
    task = ET.fromstring(xml.split("?>", 1)[1])
    ns = {"t": "http://schemas.microsoft.com/windows/2004/02/mit/task"}
    value = lambda path: task.find(path, ns).text
    assert value(".//t:Repetition/t:Interval") == "PT1M" and task.find(".//t:Repetition/t:Duration", ns) is None
    assert value(".//t:ExecutionTimeLimit") == "PT0S" and value(".//t:MultipleInstancesPolicy") == "IgnoreNew"
    assert value(".//t:StopIfGoingOnBatteries") == "false" and value(".//t:RunLevel") == "LeastPrivilege"
    assert value(".//t:UserId") == r"PC\me & co" and value(".//t:Command") == r"C:\Py\pythonw.exe"
    assert value(".//t:Arguments") == '"D:\\Projects\\content-agents\\run.py" --background'


def test_switching_it_on_and_off_asks_windows_for_this_one_task():
    asked = []

    def run(cmd, **_):
        asked.append(cmd[:4])
        return SimpleNamespace(returncode=0)

    assert autostart.keep_running_on(run) and autostart.keeps_running(run) and autostart.keep_running_off(run)
    assert asked == [["schtasks", verb, "/TN", autostart.TASK] for verb in ("/Create", "/Query", "/Delete")]


def test_only_one_agent_hq_can_hold_the_lock(tmp_path):
    lock = str(tmp_path / "data" / "agent_hq.lock")
    other = ("import sys; sys.path.insert(0, sys.argv[1]); import run; "
             "raise SystemExit(0 if run.single_instance(sys.argv[2]) is None else 1)")
    code = ("import sys; sys.path.insert(0, sys.argv[1]); import run; held = run.single_instance(sys.argv[2]); import subprocess; "
            "raise SystemExit(subprocess.run([sys.executable, '-c', sys.argv[3], sys.argv[1], sys.argv[2]]).returncode)")
    # importing run builds the app, so the check runs only the function, taken from the source
    source = (ROOT / "run.py").read_text(encoding="utf-8")
    start = source.index("def single_instance")
    function = "import os\n" + source[start:source.index("LOCK = ", start)]
    (tmp_path / "run.py").write_text(function, encoding="utf-8")
    assert subprocess.run([sys.executable, "-c", code, str(tmp_path), lock, other], timeout=60).returncode == 0
    assert subprocess.run([sys.executable, "-c", other, str(tmp_path), lock], timeout=60).returncode == 1   # free again afterwards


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
