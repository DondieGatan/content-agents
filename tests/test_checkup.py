"""Checkup: asks the real services (here, stand-ins) whether they still work, read-only, saying what to do and never showing a secret."""
import shutil

import pytest

from app import checkup
from tests.test_platforms_chief import Resp, connect, live, tiktok_routes, youtube_routes  # noqa: F401  (live is a fixture)
from tests.test_whatsapp_brain import body, linked, say


def by_name(rows):
    return {r["name"]: r for r in rows}


def test_a_working_youtube_is_read_for_real_and_the_report_hides_secrets(live):  # noqa: F811
    app, client, http = live(youtube_routes())
    connect(client, "youtube")
    rows = by_name(app.extensions["hq"]["checkup"].run())
    assert rows["YouTube"]["ok"] is True and "Sample Cafe" in rows["YouTube"]["detail"]
    report = checkup.text(list(rows.values()))
    assert "RT-secret" not in report and "AT-" not in report and "Bearer" not in report
    assert any("youtube/v3/channels" in u for m, u, k in http.calls)               # it really asked YouTube


def test_a_revoked_youtube_sign_in_is_reported_with_the_fix_whichever_way_google_shows_it(live):  # noqa: F811
    # 1. Google already rejects the access token (what removing the app's access does at once)
    refused = [("youtube/v3/channels", lambda m, u, k: Resp(401, {"error": {"message": "Invalid Credentials"}}))] + youtube_routes()
    app, client, http = live(refused)
    connect(client, "youtube")
    row = by_name(app.extensions["hq"]["checkup"].run())["YouTube"]
    assert row["ok"] is False and ("Reconnect" in row["fix"] or "Disconnect then Connect" in row["fix"])
    assert "⚠️ YouTube" in checkup.text([row])
    # 2. the stored token has expired and the refresh is refused
    revoked = [("oauth2.googleapis.com/token", lambda m, u, k: Resp(400, {"error": "invalid_grant", "error_description": "Token has been expired or revoked."})
                if k["data"]["grant_type"] == "refresh_token" else None)] + youtube_routes()
    app, client, http = live(revoked)
    connect(client, "youtube")
    store = app.extensions["hq"]["store"]
    conn = store.get_connection("youtube")
    store.save_connection("youtube", {**conn["data"], "expires_at": 0}, conn["account"])
    row = by_name(app.extensions["hq"]["checkup"].run())["YouTube"]
    assert row["ok"] is False and "Disconnect then Connect" in row["fix"]


def test_a_channel_that_cannot_be_read_is_not_called_fine(live):  # noqa: F811
    nochannel = [("youtube/v3/channels", lambda m, u, k: Resp(200, {"items": []}))] + youtube_routes()
    app, client, http = live(nochannel)
    connect(client, "youtube")
    assert by_name(app.extensions["hq"]["checkup"].run())["YouTube"]["ok"] is False


def test_what_is_not_set_up_is_shown_as_unused_not_as_broken(live):  # noqa: F811
    app, client, http = live(youtube_routes() + tiktok_routes())
    rows = by_name(app.extensions["hq"]["checkup"].run())
    assert rows["YouTube"]["ok"] is None and rows["TikTok"]["ok"] is None and rows["Buffer"]["ok"] is None
    assert not any(r["ok"] is False and r["name"] in ("YouTube", "TikTok", "Buffer") for r in rows.values())


def test_a_nearly_full_disk_and_a_backup_only_on_this_disk_are_flagged(live, monkeypatch):  # noqa: F811
    app, client, http = live(youtube_routes())
    hq = app.extensions["hq"]
    monkeypatch.setattr(shutil, "disk_usage", lambda p: shutil._ntuple_diskusage(100 * 1024 ** 3, 99 * 1024 ** 3, 1024 ** 3))
    hq["backup"].run()
    rows = by_name(hq["checkup"].run())
    assert rows["Disk space"]["ok"] is False and "GB free" in rows["Disk space"]["detail"]
    assert rows["Backup"]["ok"] is False and "BACKUP_DIR" in rows["Backup"]["fix"]
    assert rows["Video tools (ffmpeg)"]["ok"] is True


def test_a_check_that_breaks_is_itself_a_finding_not_a_crash(live):  # noqa: F811
    app, client, http = live(youtube_routes())
    ck = app.extensions["hq"]["checkup"]
    ck.extra.append(lambda: 1 / 0)
    rows = ck.run()
    assert any(r["ok"] is False and "the check itself failed" in r["detail"] for r in rows)


def test_whatsapp_checkup_reports_in_the_chat_and_needs_the_approver_role(tmp_path, clock):
    hub, bot, http, admin = linked(tmp_path, clock)
    say(bot, "checkup")
    report = body(http.sent[-1])
    assert report.startswith("🔎 Checkup") and "WhatsApp" in report and "Disk space" in report
    assert "EAA" not in report                                                   # no token text
    admin.post("/api/hub/people", {"email": "view@example.com", "name": "V", "password": "viewer-long-password", "roles": {"main": "viewer"}})
    hub.webprompt.say(next(u for u in hub.accounts.users() if u["email"] == "view@example.com"), "checkup", local=True)
    texts = [m["text"] for m in hub.webprompt.inbox(next(u for u in hub.accounts.users() if u["email"] == "view@example.com")["id"]) if m["who"] == "bot"]
    assert any("approver role" in t for t in texts)


def test_whatsapp_live_check_distinguishes_a_refused_token_from_a_working_one(tmp_path, clock):
    hub, bot, http, _ = linked(tmp_path, clock)
    bot.http = type("H", (), {"get": lambda s, *a, **k: Resp(401, {})})()
    assert bot.live_check()["ok"] is False and "refused" in bot.live_check()["detail"]
    bot.http = type("H", (), {"get": lambda s, *a, **k: Resp(200, {"display_phone_number": "+971 50 000 0000"})})()
    assert bot.live_check()["ok"] is True


def test_the_api_returns_the_same_report(live):  # noqa: F811
    app, client, http = live(youtube_routes())
    connect(client, "youtube")
    r = client.get("/api/checkup")
    assert r.status_code == 200
    data = r.get_json()
    assert data["text"].startswith("🔎 Checkup") and any(x["name"] == "YouTube" and x["ok"] is True for x in data["rows"])
