"""The Platforms panel gets what it needs to explain itself: the posting mode, the exact redirect URI to register, and the privacy."""
def local(app):
    c = app.test_client()
    c.environ_base["REMOTE_ADDR"] = "127.0.0.1"
    return c


def test_platforms_report_mode_redirect_uri_and_privacy(make_app):
    plats = local(make_app(APP_URL="http://127.0.0.1:5057")).get("/api/state").get_json()["platforms"]
    yt, tt = plats["youtube"], plats["tiktok"]
    assert yt["mode"] == tt["mode"] == "dry-run" and not yt["configured"] and not tt["configured"]
    assert yt["redirect_uri"] == "http://127.0.0.1:5057/connect/youtube/callback" and yt["privacy"] == "private"
    assert tt["redirect_uri"] == "http://127.0.0.1:5057/connect/tiktok/callback" and tt["privacy"] == "SELF_ONLY"


def test_tiktok_uses_its_own_https_redirect_when_set(make_app):
    app = make_app(TIKTOK_REDIRECT_URI="https://hq.example.com/connect/tiktok/callback", TIKTOK_CLIENT_KEY="tt-key-123", TIKTOK_CLIENT_SECRET="tt-secret-456",
                   VIDEO_POSTING="live")
    r = local(app).get("/api/state")
    tt = r.get_json()["platforms"]["tiktok"]
    assert tt["configured"] and tt["mode"] == "live" and tt["redirect_uri"].startswith("https://hq.example.com/")
    assert b"tt-secret-456" not in r.data and b"tt-key-123" not in r.data     # the app keys never reach the page


def test_app_keys_pasted_in_the_dashboard_are_checked_kept_and_never_shown(make_app):
    from tests.conftest import HDR
    app = make_app(VIDEO_POSTING="live")
    c = local(app)
    bad = c.post("/api/platforms/youtube/keys", headers=HDR, json={"id": "nope", "secret": "GOCSPX-abcdefghijklmnopqrst"})
    assert bad.status_code == 400 and "Client ID" in bad.get_json()["error"]
    ok = c.post("/api/platforms/youtube/keys", headers=HDR,
                json={"id": " 123-abc.apps.googleusercontent.com ", "secret": "GOCSPX-abcdefghijklmnopqrst"})
    assert ok.status_code == 200 and ok.get_json() == {"ok": True, "configured": True}
    r = c.get("/api/state")
    assert r.get_json()["platforms"]["youtube"]["configured"] is True and b"GOCSPX" not in r.data and b"123-abc" not in r.data
    assert c.post("/api/platforms/tiktok/keys", headers=HDR, json={"id": "awabc12345", "secret": "awabc12345"}).status_code == 400
    assert c.post("/api/platforms/tiktok/keys", json={"id": "awabc12345", "secret": "s" * 32}).status_code == 403   # needs the page's header
    assert c.post("/api/connect/youtube", headers=HDR).get_json()["url"].startswith("https://accounts.google.com/")
    # a restart keeps them (the database holds them; .env would win if it had its own)
    again = make_app(VIDEO_POSTING="live")
    assert local(again).get("/api/state").get_json()["platforms"]["youtube"]["configured"] is True
