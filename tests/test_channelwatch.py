"""Watch reads the channel numbers once a day, notices a channel losing people or views, and tells the owner once."""
from datetime import datetime, timedelta, timezone

from app.channelwatch import ChannelWatch, summary_text
from app.store import Store, iso

T0 = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)


class Clock:
    def __init__(self):
        self.now = T0

    def __call__(self):
        return self.now


class Resp:
    def __init__(self, status=200, body=None, text=""):
        self.status_code, self._body, self.text = status, body or {}, text

    def json(self):
        return self._body


class Net:
    """A fake internet: YouTube's channel numbers and TikTok's public profile page."""
    def __init__(self):
        self.subs, self.views, self.followers, self.tiktok_ok = 36, 1000, 214, True

    def get(self, url, **kw):
        if "googleapis" in url:
            return Resp(body={"items": [{"statistics": {"subscriberCount": str(self.subs), "viewCount": str(self.views), "videoCount": "30"}}]})
        if not self.tiktok_ok:
            return Resp(500)
        return Resp(text='x "statsV2":{"followerCount":"%d","followingCount":"40","heartCount":"5829","videoCount":"245"} y' % self.followers)


class FakeYT:
    configured = True

    def _token(self):
        return "t"


def make(tmp_path, learner=None):
    store = Store(str(tmp_path / "w.db"))
    store.save_connection("youtube", {"refresh_token": "r"}, "Tan Tan")
    clock, net = Clock(), Net()
    w = ChannelWatch(store, clock, {"handle": "@talkingpixel01"}, FakeYT(), net, learner)
    return w, store, clock, net


def day(clock, n=1):
    clock.now += timedelta(days=n)


def test_snapshots_are_kept_once_a_day(tmp_path):
    w, store, clock, net = make(tmp_path)
    assert w.maybe_run() == []
    assert w.maybe_run() is None                       # not again the same day
    day(clock)
    w.maybe_run()
    hist = w.history()
    assert len(hist) == 2 and hist[0]["youtube"]["subs"] == 36 and hist[0]["tiktok"]["followers"] == 214


def test_losing_subscribers_and_followers_is_reported_once(tmp_path):
    w, store, clock, net = make(tmp_path)
    told = []
    w.hooks.append(lambda found, title: told.append([f["text"] for f in found]))
    shown = []
    w.notify = lambda title, text: shown.append(text)
    w.maybe_run()
    day(clock, 8)
    net.subs, net.followers = 33, 205
    found = w.maybe_run()
    assert any("lost 3 subscribers" in f["text"] for f in found) and any("lost 9 followers" in f["text"] for f in found)
    assert len(told) == 1 and len(shown) == 1
    day(clock)
    w.maybe_run()                                      # same problem the next day: not announced again
    assert len(told) == 1


def test_growing_channels_raise_no_alarm(tmp_path):
    w, store, clock, net = make(tmp_path)
    w.maybe_run()
    day(clock, 8)
    net.subs, net.followers = 40, 260
    assert w.maybe_run() == []


def test_a_channel_that_cannot_be_read_is_skipped_then_reported(tmp_path):
    w, store, clock, net = make(tmp_path)
    net.tiktok_ok = False
    for _ in range(4):
        w.maybe_run()
        day(clock)
    hist = w.history()
    assert all("tiktok" not in h for h in hist) and all("youtube" in h for h in hist)
    assert any("could not read the tiktok" in f["text"] for f in w.findings())


def test_views_per_day_falling_is_noticed(tmp_path):
    w, store, clock, net = make(tmp_path)
    for i in range(10):                                 # +100 views a day
        net.views = 1000 + 100 * i
        w.maybe_run()
        day(clock)
    for i in range(8):                                  # then +10 a day
        net.views += 10
        w.maybe_run()
        day(clock)
    assert any(f["kind"] == "views" for f in w.findings())


class FakeLearner:
    def __init__(self, views_by_age):
        self.rows = views_by_age

    def refresh(self):
        pass

    def performance(self, limit=50):
        return [{"post_id": i, "views": v, "posted_at": iso(T0 - timedelta(hours=age)), "title": "t"} for i, (v, age) in enumerate(self.rows)]


def test_a_sudden_fall_in_the_views_of_the_latest_videos_is_noticed_a_day_after_they_went_out(tmp_path):
    older = [(200, 24 * d + 30) for d in range(8, 0, -1)]            # eight videos with about 200 views each
    newest = [(5, 24 * d + 30) for d in range(8, 0, -1)]             # then eight with a handful, a day old or more
    rows = [(v, a + 24 * 9) for v, a in older] + [(v, a) for v, a in newest]
    w, store, clock, net = make(tmp_path, FakeLearner(rows))
    w.maybe_run()
    found = [f for f in w.findings() if f["kind"] == "videos"]
    assert found and "last 8 videos got 5 views" in found[0]["text"] and "before got 200" in found[0]["text"]


def test_a_video_under_a_day_old_is_not_judged_yet(tmp_path):
    rows = [(200, 24 * d + 30) for d in range(16, 8, -1)] + [(5, 24 * d + 30) for d in range(8, 0, -1)] + [(0, 2), (0, 3)]
    w, store, clock, net = make(tmp_path, FakeLearner(rows))
    w.maybe_run()
    assert w.video_trend() == (5, 200)                                   # the two videos posted hours ago left out


def test_the_report_reads_as_a_short_message(tmp_path):
    w, store, clock, net = make(tmp_path)
    w.maybe_run()
    day(clock, 8)
    net.subs = 35
    w.maybe_run()
    text = summary_text(w.report())
    assert "YouTube: 35 subscribers (-1 this week)" in text and "TikTok: 214 followers" in text and "lost 1 subscribers" in text


def test_without_a_given_client_it_uses_the_real_internet_library(tmp_path):
    import requests
    store = Store(str(tmp_path / "w.db"))
    assert ChannelWatch(store, Clock(), {}, None, None).http is requests       # the app passes None unless a test fakes the network
