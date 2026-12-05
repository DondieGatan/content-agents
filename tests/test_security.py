"""The locks: known addresses only, browser protections, other browsers signed out, and no endless guessing of linking codes."""
import base64
import hashlib
import os
import re

from app import ROOT, security
from app.accounts import Accounts, totp
from tests.test_hub import Browser, make_hub

OWNER = {"email": "boss@example.com", "password": "a-long-password"}


def setup(tmp_path, clock, **extra):
    hub = make_hub(tmp_path, clock, **extra)
    browser = Browser(hub)
    assert browser.post("/auth/setup", dict(OWNER, name="Boss")).status_code == 200
    return hub, browser


def test_only_its_own_names_are_answered(tmp_path, clock):
    _, browser = setup(tmp_path, clock)
    for host in ("127.0.0.1:5057", "localhost:5057", "[::1]:5057"):
        assert browser.get("/login", headers={"Host": host}).status_code == 200
    for host in ("evil.example", "127.0.0.1.evil.example:5057", "evil.example:5057"):
        assert browser.get("/login", headers={"Host": host}).status_code == 404
        assert browser.get("/api/state", headers={"Host": host}).status_code == 404
    assert security.host_allowed("hq.home:5057", "http://hq.home:5057") and security.host_allowed("box", extra="a, Box")


def test_pages_cannot_be_framed_and_only_run_known_scripts(tmp_path, clock):
    _, browser = setup(tmp_path, clock)
    for path in ("/", "/login", "/api/state", "/static/app.js"):
        headers = browser.get(path).headers
        assert headers["X-Frame-Options"] == "DENY" and headers["X-Content-Type-Options"] == "nosniff"
        assert "frame-ancestors 'none'" in headers["Content-Security-Policy"]
    csp = browser.get("/login").headers["Content-Security-Policy"]
    scripts = next(part for part in csp.split("; ") if part.startswith("script-src"))
    assert "unsafe" not in scripts
    page = browser.get("/login").get_data().replace(b"\r\n", b"\n")
    for inline in security.INLINE.findall(page):
        assert base64.b64encode(hashlib.sha256(inline).digest()).decode() in scripts
    assert browser.get("/api/hub/me").headers["Cache-Control"] == "no-store"


def test_a_new_password_signs_the_other_browsers_out(tmp_path, clock):
    hub, first = setup(tmp_path, clock)
    other = Browser(hub)
    assert other.post("/auth/login", OWNER).status_code == 200 and other.get("/api/state").status_code == 200
    assert first.post("/api/hub/password", {"old": OWNER["password"], "new": "an-even-longer-one"}).status_code == 200
    assert first.get("/api/state").status_code == 200
    assert other.get("/api/state").status_code == 401 and other.get("/api/hub/me").get_json()["user"] is None


def test_turning_on_the_second_step_signs_others_out_and_cannot_be_restarted(tmp_path, clock):
    hub, first = setup(tmp_path, clock)
    other = Browser(hub)
    other.post("/auth/login", OWNER)
    secret = first.post("/api/hub/2fa/start", {}).get_json()["secret"]
    assert other.get("/api/state").status_code == 200          # not on yet
    assert first.post("/api/hub/2fa/confirm", {"code": totp(secret, hub.accounts.clock())}).status_code == 200
    assert first.get("/api/state").status_code == 200 and other.get("/api/state").status_code == 401
    again = first.post("/api/hub/2fa/start", {})
    assert again.status_code == 400 and "already on" in again.get_json()["error"]
    assert hub.accounts.users()[0]["totp_on"]


def test_a_huge_request_to_the_front_door_is_refused(tmp_path, clock):
    hub, _ = setup(tmp_path, clock)
    out = Browser(hub).c.post("/webhooks/whatsapp", data=b"x" * (2 * 1024 * 1024), environ_base={"REMOTE_ADDR": "127.0.0.1"})
    assert out.status_code == 413


def test_guessing_a_linking_code_stops(tmp_path):
    now = [1_000_000.0]
    acc = Accounts(str(tmp_path / "a.db"), clock=lambda: now[0])
    uid = acc.create_user(OWNER["email"], OWNER["password"], admin=True)
    code = acc.pairing_code(uid)
    wrong = "000000" if code != "000000" else "111111"
    assert [acc.pair_chat(wrong, "guesser") for _ in range(5)] == [None] * 5
    assert acc.pair_chat(code, "guesser") is False          # even the right code is not looked at now
    assert acc.pair_chat(code, "owner-phone") == uid
    code = acc.pairing_code(uid)
    for n in range(15):                                     # twenty wrong tries in all: the waiting code is dropped
        acc.pair_chat(wrong if code != wrong else "222222", f"number-{n}")
    assert acc.pair_chat(code, "owner-phone") is None
    now[0] += 3601
    assert acc.pair_chat(acc.pairing_code(uid), "guesser") == uid


def test_claude_from_whatsapp_cannot_touch_the_locks():
    from app.dev_desk import DENY
    for name in ("app/security.py", "app/accounts.py", "app/hub.py", "run.py", "autostart.py", ".gitignore"):
        assert f"Edit(./{name})" in DENY


def test_no_page_loads_a_script_from_the_internet():
    for name in ("index.html", "login.html", "app.js", "create.js", "extras.js", "office3d.js"):
        with open(os.path.join(ROOT, "static", name), encoding="utf-8") as f:
            text = f.read()
        assert not re.findall(r'(?:<script[^>]*\bsrc=|\bfrom\s+|\bimport\(\s*|"three":\s*)"https?://', text), name
    for name in ("qrcode.min.js", "three.module.js", "OrbitControls.js"):
        assert os.path.getsize(os.path.join(ROOT, "static", "vendor", name)) > 10_000
    assert "https://cdn" not in security.policy(os.path.join(ROOT, "static"))
