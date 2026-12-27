"""Other people using Agent HQ: invite links, password-reset links, opt-in remote access and the setup checklist."""
from datetime import timedelta

import pytest
from werkzeug.test import Client

from app import onboarding, wa_brain
from app.accounts import AccountError, Accounts
from tests.test_hub import Browser, make_hub
from tests.test_whatsapp_brain import body, linked, say


@pytest.fixture
def acc(tmp_path):
    clock = {"now": 1_000_000.0}
    a = Accounts(str(tmp_path / "accounts.db"), clock=lambda: clock["now"])
    a.clock_box = clock
    a.add_workspace("main", "pixel", str(tmp_path), str(tmp_path / "b.json"))
    a.admin = a.create_user("boss@example.com", "a-long-password", "Boss", admin=True)
    return a


def test_an_invite_makes_one_account_with_the_chosen_roles_and_works_once(acc):
    token, _ = acc.create_invite(acc.admin, {"main": "approver", "nope": "owner"}, email="Pat@Example.com")
    info = acc.link_info(token)
    assert info == {"kind": "invite", "email": "pat@example.com", "roles": [{"slug": "main", "name": "pixel", "role": "approver"}]}
    uid = acc.redeem_link(token, "pats-long-password", name="Pat")
    assert acc.role(uid, "main") == "approver" and not acc.user(uid)["admin"]
    assert acc.check_login("pat@example.com", "pats-long-password") == uid
    with pytest.raises(AccountError, match="not valid any more"):
        acc.redeem_link(token, "another-long-password")
    assert acc.link_info(token) is None and acc.link_info("garbage") is None


def test_the_link_is_stored_only_as_a_hash_and_expires(acc):
    token, _ = acc.create_invite(acc.admin, {"main": "viewer"}, days=1)
    with acc._conn() as c:
        stored = " ".join(str(dict(r)) for r in c.execute("SELECT * FROM invites"))
    assert token not in stored
    acc.clock_box["now"] += 86400 + 1
    assert acc.link_info(token) is None
    with pytest.raises(AccountError, match="not valid any more"):
        acc.redeem_link(token, "pats-long-password", email="pat@example.com")


def test_a_typo_does_not_use_up_the_link_and_an_invite_needs_a_role(acc):
    token, _ = acc.create_invite(acc.admin, {"main": "editor"})
    with pytest.raises(AccountError, match="at least 10"):
        acc.redeem_link(token, "short", email="pat@example.com")
    with pytest.raises(AccountError, match="real e-mail"):
        acc.redeem_link(token, "pats-long-password", email="not-an-email")
    acc.create_user("taken@example.com", "another-long-password")
    with pytest.raises(AccountError, match="already uses"):
        acc.redeem_link(token, "pats-long-password", email="taken@example.com")
    assert acc.link_info(token) is not None                           # still usable
    assert acc.redeem_link(token, "pats-long-password", email="pat@example.com")
    with pytest.raises(AccountError, match="at least one brand"):
        acc.create_invite(acc.admin, {"nope": "owner"})
    with pytest.raises(AccountError, match="already uses"):
        acc.create_invite(acc.admin, {"main": "viewer"}, email="boss@example.com")


def test_a_reset_link_sets_a_new_password_unlocks_the_account_and_signs_it_out_everywhere(acc):
    uid = acc.create_user("pat@example.com", "old-long-password")
    for _ in range(5):
        with pytest.raises(AccountError):
            acc.check_login("pat@example.com", "wrong")
    with pytest.raises(AccountError, match="Too many"):
        acc.check_login("pat@example.com", "old-long-password")
    before = acc.session_version(uid)
    first, _ = acc.create_reset(acc.admin, uid)
    second, _ = acc.create_reset(acc.admin, uid)                       # the older link stops working
    assert acc.link_info(first) is None and acc.link_info(second)["kind"] == "reset"
    assert acc.redeem_link(second, "brand-new-password") == uid
    assert acc.session_version(uid) == before + 1
    with pytest.raises(AccountError):
        acc.check_login("pat@example.com", "old-long-password")
    assert acc.check_login("pat@example.com", "brand-new-password") == uid
    assert acc.link_info(second) is None


def test_the_admin_makes_links_in_the_hub_and_the_invited_person_signs_up_by_themselves(tmp_path, clock):
    hub = make_hub(tmp_path, clock)
    admin = Browser(hub)
    admin.post("/auth/setup", {"email": "boss@example.com", "password": "a-long-password", "name": "Boss"})
    r = admin.post("/api/hub/invites", {"roles": {"main": "approver"}, "days": 3})
    assert r.status_code == 201
    url = r.get_json()["url"]
    token = url.rsplit("/", 1)[1]
    guest = Browser(hub)
    assert guest.get(f"/invite/{token}").status_code == 200 and b"invite.js" in guest.get(f"/invite/{token}").data
    assert guest.get(f"/api/hub/invite/{token}").get_json()["kind"] == "invite"
    assert guest.post("/api/hub/invites", {"roles": {"main": "owner"}}).status_code == 401       # nobody else can make links
    done = guest.post(f"/auth/invite/{token}", {"name": "Pat", "email": "pat@example.com", "password": "pats-long-password"})
    assert done.status_code == 200 and done.get_json()["kind"] == "invite"
    me = guest.get("/api/hub/me").get_json()
    assert me["user"]["email"] == "pat@example.com" and me["workspaces"][0]["role"] == "approver" and not me["user"]["admin"]
    assert guest.post("/api/hub/people", {"email": "x@example.com", "password": "x-long-password"}).status_code == 400   # not an admin
    assert guest.post(f"/auth/invite/{token}", {"email": "q@example.com", "password": "pats-long-password"}).status_code == 400
    events = hub.apps["main"].extensions["hq"]["store"].audit()
    assert any(e["actor"] == "pat@example.com" and "invite link" in e["message"] for e in events)
    assert any(e["actor"] == "boss@example.com" and "invite link" in e["message"] for e in events)
    # a reset link does not sign anyone in (their second step, if they have one, still comes first)
    people = admin.get("/api/hub/people").get_json()["users"]
    pat = next(u for u in people if u["email"] == "pat@example.com")
    link = admin.post(f"/api/hub/people/{pat['id']}/reset-link", {}).get_json()["url"]
    again = Browser(hub)
    out = again.post(f"/auth/invite/{link.rsplit('/', 1)[1]}", {"password": "pats-new-password"})
    assert out.get_json() == {"ok": True, "kind": "reset"} and again.get("/api/hub/me").get_json()["user"] is None
    assert again.post("/auth/login", {"email": "pat@example.com", "password": "pats-new-password"}).status_code == 200
    assert guest.get("/api/hub/me").get_json()["user"] is None          # the old sign-in is ended
    # pending links are listed and can be cancelled
    third = admin.post("/api/hub/invites", {"roles": {"main": "viewer"}}).get_json()
    pending = third["invites"]
    assert pending and admin.post(f"/api/hub/invites/{pending[0]['id']}/revoke", {}).get_json()["invites"] == []


def test_wrong_guesses_from_one_address_are_stopped(tmp_path, clock):
    hub = make_hub(tmp_path, clock)
    Browser(hub).post("/auth/setup", {"email": "boss@example.com", "password": "a-long-password"})
    b = Browser(hub)
    for _ in range(20):
        assert b.get("/api/hub/invite/not-a-real-token").status_code == 404
    assert b.get("/api/hub/invite/not-a-real-token").status_code == 400            # blocked now
    other = Browser(hub)
    for _ in range(20):
        other.post("/auth/login", {"email": "boss@example.com", "password": "wrong-password-x"})
    assert "Too many" in other.post("/auth/login", {"email": "boss@example.com", "password": "a-long-password"}).get_json()["error"]


def tunnel(hub, path, host="calm-bird.ngrok-free.app", proto="https", method="get", **kw):
    headers = {"Host": host, "X-Forwarded-For": "8.8.8.8", "X-Forwarded-Proto": proto, **kw.pop("headers", {})}
    c = Client(hub)
    return getattr(c, method)(path, environ_base={"REMOTE_ADDR": "127.0.0.1"}, headers=headers, **kw)


def test_remote_access_is_off_by_default_then_opens_only_the_brands_over_https(tmp_path, clock, monkeypatch):
    monkeypatch.delenv("REMOTE_ACCESS", raising=False)
    monkeypatch.delenv("APP_URL", raising=False)
    off = make_hub(tmp_path / "a", clock, APP_URL="https://calm-bird.ngrok-free.app")
    assert tunnel(off, "/login").status_code == 404                                   # as before: the dashboard stays on this computer
    on = make_hub(tmp_path / "b", clock, APP_URL="https://calm-bird.ngrok-free.app", REMOTE_ACCESS=True)
    Browser(on).post("/auth/setup", {"email": "boss@example.com", "password": "a-long-password"})
    assert tunnel(on, "/login").status_code == 200
    assert tunnel(on, "/login").headers["Strict-Transport-Security"]
    assert tunnel(on, "/login", proto="http").status_code == 404                      # never over plain http
    for path in ("/api/hub/people", "/api/hub/invites", "/api/hub/backup", "/api/hub/whatsapp/keys", "/api/hub/workspaces", "/api/hub/pictures/keys"):
        assert tunnel(on, path).status_code == 404, path                              # the admin's own screens are for this computer only
    signed = tunnel(on, "/auth/login", method="post", json={"email": "boss@example.com", "password": "a-long-password"},
                    headers={"X-Requested-With": "agent-hq"})
    assert signed.status_code == 200
    cookies = signed.headers.getlist("Set-Cookie")
    assert cookies and all("Secure" in c and "HttpOnly" in c for c in cookies)
    no_https = make_hub(tmp_path / "c", clock, APP_URL="http://calm-bird.ngrok-free.app", REMOTE_ACCESS=True)
    assert tunnel(no_https, "/login").status_code == 404                              # an http address is refused even when switched on


def test_the_setup_checklist_shows_what_is_still_missing_on_the_api_and_on_whatsapp(tmp_path, clock):
    hub, bot, http, browser = linked(tmp_path, clock)
    hq = hub.apps["main"].extensions["hq"]
    rows = {r["id"]: r for r in onboarding.steps(hq, hub.accounts, "main")}
    assert rows["whatsapp"]["done"] and not rows["video"]["done"] and not rows["approve"]["done"]
    api = browser.get("/api/onboarding").get_json()
    assert api["total"] == len(api["steps"]) and api["done"] < api["total"]
    assert wa_brain.rule_intent("setup") == {"do": "setup"}
    say(bot, "setup")
    assert "Setup of" in body(http.sent[-1]) and "⬜ Make your first video" in body(http.sent[-1])
