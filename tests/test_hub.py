"""Sign-in, roles, workspaces, two-step codes and WhatsApp approvals (the hub in front of every workspace)."""
import hashlib
import hmac
import io
import json
from datetime import timedelta

from werkzeug.test import Client

from app.accounts import totp
from app.hub import create_hub
from tests.conftest import HDR, SAMPLE_BRAND
from tests.test_montage import photos


class Browser:
    """A browser with its own cookies, on this computer."""

    def __init__(self, hub):
        self.c = Client(hub)

    def get(self, path, **kw):
        return self.c.get(path, environ_base={"REMOTE_ADDR": "127.0.0.1"}, **kw)

    def post(self, path, json_body=None, headers=HDR, **kw):
        if json_body is not None:
            kw["json"] = json_body
        return self.c.post(path, headers=headers, environ_base={"REMOTE_ADDR": "127.0.0.1"}, **kw)


class FakeWhatsApp:
    def __init__(self):
        self.sent = []

    def post(self, url, json=None, data=None, files=None, headers=None, timeout=None):
        if url.endswith("/media"):
            return type("R", (), {"status_code": 200, "json": lambda s: {"id": "MEDIA1"}})()
        self.sent.append(json)
        return type("R", (), {"status_code": 200, "json": lambda s: {"messages": [{"id": "m1"}]}})()


def make_hub(tmp_path, clock, **extra):
    return create_hub({"DATA_DIR": str(tmp_path / "data"), "BRAND_FILE": SAMPLE_BRAND, "SYNC": True, "CLOCK": clock, "GEMINI_API_KEY": "",
                       "EAR": False, **extra})


def test_rfc_6238_codes():
    secret = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"          # "12345678901234567890", the RFC's test key
    assert totp(secret, at=59) == "287082" and totp(secret, at=1111111109) == "081804"


def test_first_admin_then_sign_in_roles_and_brands(tmp_path, clock):
    hub = make_hub(tmp_path, clock)
    admin = Browser(hub)
    assert admin.get("/").status_code == 302 and "/login" in admin.get("/").headers["Location"]
    assert admin.get("/api/state").status_code == 401
    assert admin.get("/api/hub/me").get_json() == {"user": None, "setup": True}
    assert admin.post("/auth/setup", {"email": "boss@example.com", "password": "short"}).status_code == 400
    assert admin.post("/auth/setup", {"email": "boss@example.com", "password": "a-long-password", "name": "Boss"}).status_code == 200
    assert admin.post("/auth/setup", {"email": "x@example.com", "password": "another-long-one"}).status_code == 400   # only once
    st = admin.get("/api/state").get_json()
    assert st["me"]["role"] == "owner" and st["me"]["admin"] and st["me"]["workspace"] == "main"
    # a second brand gets its own Agent HQ at /w/<name>/
    r = admin.post("/api/hub/workspaces", {"name": "Mori Café", "handle": "moricafe", "voice": "Warm and calm.", "hashtags": "#matcha cafe"})
    assert r.status_code == 201 and r.get_json()["url"] == "/w/mori-caf/"
    other = admin.get("/w/mori-caf/api/state").get_json()
    assert other["brand"]["name"] == "Mori Café" and other["brand"]["handle"] == "@moricafe" and other["me"]["workspace"] == "mori-caf"
    assert admin.get("/w/nope/api/state").status_code == 404
    # an approver may decide, not change settings, and sees only their workspaces
    assert admin.post("/api/hub/people", {"email": "pat@example.com", "name": "Pat", "password": "pats-password-1",
                                          "roles": {"main": "approver"}}).status_code == 201
    pat = Browser(hub)
    assert pat.post("/auth/login", {"email": "pat@example.com", "password": "wrong-password"}).status_code == 400
    assert pat.post("/auth/login", {"email": "pat@example.com", "password": "pats-password-1"}).status_code == 200
    assert pat.get("/api/state").status_code == 200
    assert pat.post("/api/settings/notify", {"on": False}).status_code == 403                 # settings: owners only
    assert pat.post("/api/posts/999/approve", {}).status_code in (404, 409)                  # deciding: allowed (no such post)
    assert pat.get("/w/mori-caf/api/state").status_code == 403                                # not a member there
    assert pat.post("/api/hub/workspaces", {"name": "Mine"}).status_code == 400              # only the admin adds brands
    assert [w["slug"] for w in pat.get("/api/state").get_json()["me"]["workspaces"]] == ["main"]


def test_through_a_tunnel_only_the_whatsapp_webhook_answers(tmp_path, clock):
    hub = make_hub(tmp_path, clock)
    c = Client(hub)
    tunnel = {"REMOTE_ADDR": "127.0.0.1"}   # what ngrok looks like to the app: a local address, plus its headers / host
    for path in ("/", "/login", "/api/state", "/api/hub/me", "/w/x/"):
        assert c.get(path, environ_base=tunnel, headers={"Host": "calm-bird.ngrok-free.dev"}).status_code == 404
        assert c.get(path, environ_base=tunnel, headers={"X-Forwarded-For": "8.8.8.8"}).status_code == 404
    assert c.post("/auth/setup", environ_base=tunnel, headers={**HDR, "X-Forwarded-For": "8.8.8.8"},
                  json={"email": "a@b.co", "password": "a-long-password"}).status_code == 404
    r = c.get("/webhooks/whatsapp?hub.mode=subscribe&hub.verify_token=wrong&hub.challenge=1", environ_base=tunnel,
              headers={"Host": "calm-bird.ngrok-free.dev", "X-Forwarded-For": "1.2.3.4"})
    assert r.status_code == 403                                                        # reached, and refused the wrong token
    assert c.get("/api/hub/me", environ_base=tunnel).status_code == 200               # this computer itself is still fine


def test_two_step_codes_and_lockout(tmp_path, clock):
    hub = make_hub(tmp_path, clock)
    b = Browser(hub)
    b.post("/auth/setup", {"email": "boss@example.com", "password": "a-long-password"})
    secret = b.post("/api/hub/2fa/start", {}).get_json()["secret"]
    assert b.post("/api/hub/2fa/confirm", {"code": "000000"}).status_code == 400
    assert b.post("/api/hub/2fa/confirm", {"code": totp(secret)}).get_json()["user"]["totp_on"] is True
    b.post("/auth/logout", {})
    r = b.post("/auth/login", {"email": "boss@example.com", "password": "a-long-password"})
    assert r.status_code == 401 and r.get_json()["code_needed"] is True
    assert b.post("/auth/login", {"email": "boss@example.com", "password": "a-long-password", "code": totp(secret)}).status_code == 200
    b.post("/auth/logout", {})
    for _ in range(5):
        b.post("/auth/login", {"email": "boss@example.com", "password": "nope-nope-nope"})
    r = b.post("/auth/login", {"email": "boss@example.com", "password": "a-long-password", "code": totp(secret)})
    assert r.status_code == 400 and "Too many tries" in r.get_json()["error"]


def sign(secret, body):
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def test_whatsapp_link_then_approve_with_a_button(tmp_path, clock):
    http = FakeWhatsApp()
    hub = make_hub(tmp_path, clock, WHATSAPP_HTTP=http)
    b = Browser(hub)
    b.post("/auth/setup", {"email": "boss@example.com", "password": "a-long-password"})
    secret = "0123456789abcdef0123456789abcdef"
    st = b.post("/api/hub/whatsapp/keys", {"token": "EAAG" + "x" * 60, "phone_id": "123456789012", "secret": secret}).get_json()
    assert st["ready"] and "x" * 10 not in json.dumps(st)                                   # the keys never come back
    # Meta checks the webhook with the verify token
    assert b.get(f"/webhooks/whatsapp?hub.mode=subscribe&hub.verify_token={st['verify_token']}&hub.challenge=42").data == b"42"
    assert b.get("/webhooks/whatsapp?hub.mode=subscribe&hub.verify_token=wrong&hub.challenge=42").status_code == 403
    body = json.dumps({"entry": []}).encode()
    assert b.post("/webhooks/whatsapp", data=body, headers={"X-Hub-Signature-256": "sha256=bad"}).status_code == 403
    assert b.post("/webhooks/whatsapp", data=body, headers={"X-Hub-Signature-256": sign(secret, body)}).status_code == 200
    # link the number with the code from the Account screen
    code = b.post("/api/hub/whatsapp/link", {}).get_json()["code"]
    bot = hub.whatsapp
    msg = lambda **m: {"entry": [{"changes": [{"value": {"messages": [{"from": "971500000001", **m}]}}]}]}   # noqa: E731
    bot.handle(msg(type="text", text={"body": "LINK 999999"}))
    assert "did not work" in http.sent[-1]["text"]["body"]
    bot.handle(msg(type="text", text={"body": f"link {code}"}))
    assert "Linked" in http.sent[-1]["text"]["body"] and hub.accounts.users()[0]["whatsapp"]
    # a video gets ready: it is sent with three buttons
    r = b.post("/api/montages", headers=HDR, data={"title": "Robot draws", "brief": "x", "platforms": ["youtube"], "sound": "beat",
               "texts": "One\nTwo", "photos": [(io.BytesIO(p), f"p{i}.png") for i, p in enumerate(photos(2))]}, content_type="multipart/form-data")
    pid = r.get_json()["id"]
    hub.apps["main"].extensions["hq"]["notifier"].check()
    last = [m for m in http.sent if m.get("interactive", {}).get("header", {}).get("type") == "video"][-1]
    old_ok, no, change = [x["reply"]["id"] for x in last["interactive"]["action"]["buttons"]]
    assert last["type"] == "interactive" and old_ok.startswith(f"ok|main|{pid}|v") and [no, change] == [f"no|main|{pid}", f"ch|main|{pid}"]
    assert last["interactive"]["header"]["type"] == "video"
    # "Change" asks for a note; then Approve
    bot.handle(msg(type="interactive", interactive={"button_reply": {"id": f"ch|main|{pid}"}}))
    assert "What should change" in http.sent[-1]["text"]["body"]
    bot.handle(msg(type="text", text={"body": "Make the title shorter"}))
    store = hub.apps["main"].extensions["hq"]["store"]
    assert store.get_post(pid)["notes"] == ["Make the title shorter"]
    # the old Approve button belongs to the old version: nothing is approved, and the new one is sent
    n = len(http.sent)
    bot.handle(msg(type="interactive", interactive={"button_reply": {"id": old_ok}}))
    assert store.get_post(pid)["status"] == "ready_for_approval" and "nothing was approved" in http.sent[n]["text"]["body"]
    new_ok = [m for m in http.sent if m.get("interactive", {}).get("header", {}).get("type") == "video"][-1]["interactive"]["action"]["buttons"][0]["reply"]["id"]
    assert new_ok != old_ok
    # while it is being redone, Approve says so in plain words
    store.update_post(pid, status="editing")
    bot.handle(msg(type="interactive", interactive={"button_reply": {"id": new_ok}}))
    assert "being redone" in http.sent[-1]["text"]["body"] and store.get_post(pid)["status"] == "editing"
    # a new cut is announced again, once
    notifier = hub.apps["main"].extensions["hq"]["notifier"]
    store.update_post(pid, status="ready_for_approval", edit=dict(store.get_post(pid)["edit"], cut="another1"))
    assert notifier.check() == 1 and notifier.check() == 0
    # a publish time is part of what is approved: it is sent again, saying when it goes up
    pipeline = hub.apps["main"].extensions["hq"]["pipeline"]
    pipeline.set_publish_at(pid, clock.now + timedelta(hours=2))
    assert notifier.check() == 1 and "Approve and it goes up on" in http.sent[-2]["interactive"]["body"]["text"]
    new_ok = http.sent[-2]["interactive"]["action"]["buttons"][0]["reply"]["id"]
    bot.handle(msg(type="interactive", interactive={"button_reply": {"id": new_ok}}))
    assert store.get_post(pid)["status"] == "scheduled" and "It is scheduled for" in http.sent[-1]["text"]["body"]
    learner = hub.apps["main"].extensions["hq"]["learner"]
    assert [fb["event"] for fb in learner.recent(2)] == ["approved", "revised"]
    # an unknown number can do nothing
    before = len(http.sent)
    bot.handle({"entry": [{"changes": [{"value": {"messages": [{"from": "999", "type": "interactive",
                                                                "interactive": {"button_reply": {"id": f"no|main|{pid}"}}}]}}]}]})
    assert len(http.sent) == before and store.get_post(pid)["status"] == "scheduled"


def test_only_the_admin_saves_picture_keys_and_the_page_never_gets_them_back(tmp_path, clock, monkeypatch):
    monkeypatch.delenv("CLOUDFLARE_ACCOUNT_ID", raising=False)
    monkeypatch.delenv("CLOUDFLARE_API_TOKEN", raising=False)
    hub = make_hub(tmp_path, clock)
    admin = Browser(hub)
    admin.post("/auth/setup", {"email": "boss@example.com", "password": "a-long-password", "name": "Boss"})
    account, token = "0123456789abcdef" * 2, "cf-test-token-0123456789-0123456789"
    assert admin.post("/api/hub/pictures/keys", {"account": "nope", "token": token}).status_code == 400
    r = admin.post("/api/hub/pictures/keys", {"account": f" {account} ", "token": token + "\n"})
    assert r.get_json() == {"ready": True, "has_account": True, "has_token": True}
    me = admin.get("/api/hub/me")
    assert me.get_json()["pictures"]["ready"] and token not in me.get_data(as_text=True) and account not in me.get_data(as_text=True)
    assert hub.apps["main"].extensions["hq"]["pipeline"].pictures.cloud_keys() == (account, token)     # at once, no restart
    admin.post("/api/hub/people", {"email": "pat@example.com", "name": "Pat", "password": "pats-password-1", "roles": {"main": "owner"}})
    pat = Browser(hub)
    pat.post("/auth/login", {"email": "pat@example.com", "password": "pats-password-1"})
    assert pat.post("/api/hub/pictures/keys", {"account": account}).status_code == 400
    assert pat.get("/api/hub/me").get_json()["pictures"] is None
    assert admin.post("/api/hub/pictures/remove", {}).get_json()["ready"] is False


def test_a_late_upload_reaches_whatsapp_and_a_lookout_warning_keeps_its_own_title(tmp_path, clock):
    hub = make_hub(tmp_path, clock)
    said = []
    hub.whatsapp.warn = lambda slug, warnings, title="LOOKOUT": said.append((slug, [w["text"] for w in warnings], title))
    hq = hub.apps["main"].extensions["hq"]
    hq["chief"].hooks[-1]([{"text": "#9 to TikTok is 20 minutes late."}])
    hq["lookout"].hooks[-1]([{"text": "#9 is due soon."}])
    assert said[0][0] == "main" and said[0][1] == ["#9 to TikTok is 20 minutes late."] and "late" in said[0][2]
    assert said[1][2] == "LOOKOUT"


def test_whatsapp_keeps_a_trace_of_what_arrived_and_of_refused_calls(tmp_path, clock):
    http = FakeWhatsApp()
    hub = make_hub(tmp_path, clock, WHATSAPP_HTTP=http)
    b = Browser(hub)
    b.post("/auth/setup", {"email": "boss@example.com", "password": "a-long-password"})
    secret = "0123456789abcdef0123456789abcdef"
    b.post("/api/hub/whatsapp/keys", {"token": "EAAG" + "x" * 60, "phone_id": "123456789012", "secret": secret})
    body = json.dumps({"entry": []}).encode()
    for _ in range(3):
        assert b.post("/webhooks/whatsapp", data=body, headers={"X-Hub-Signature-256": "sha256=bad"}).status_code == 403
    status = hub.whatsapp.status()
    assert status["bad_signatures"]["count"] == 3                  # a wrong or rotated app secret would show up here
    msg = {"entry": [{"changes": [{"value": {"messages": [{"from": "971500000000", "id": "w1", "type": "interactive",
                                                            "interactive": {"button_reply": {"id": "ok|main|42|v12345678"}}}]}}]}]}
    hub.whatsapp.handle(msg)
    got = hub.whatsapp.status()["receipts"][-1]
    assert got["kind"] == "interactive" and got["button"] == "ok|main|42|v12345678" and got["result"] == "handled"
    assert "971500000000" not in json.dumps(hub.whatsapp.status())     # no phone numbers in the trace
