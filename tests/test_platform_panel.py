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
