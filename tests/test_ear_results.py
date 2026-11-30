"""Proof listens to every video (speech to text) and YouTube's real numbers teach the team what works."""
import json
from datetime import timedelta

from app import transcribe
from app.platforms import YouTube
from app.store import iso
from tests.conftest import HDR
from tests.test_montage import photos, send, tone
from tests.test_video import post_of


def local(app):
    c = app.test_client()
    c.environ_base["REMOTE_ADDR"] = "127.0.0.1"
    return c


def test_word_match_and_subtitles():
    assert transcribe.match("The giant is back!", "the giant is back") == 1.0
    assert transcribe.match("The giant is back today", "the dragon left") < 0.5
    assert transcribe.match("", "anything") == 1.0
    out = transcribe.srt([(0, 1.25, "Hello there."), (1.3, 3.0, "It is me.")])
    assert out.startswith("1\n00:00:00,000 --> 00:00:01,250\nHello there.") and "2\n00:00:01,300 --> 00:00:03,000" in out


def heard(text):
    return lambda path: {"language": "en", "text": text, "segments": [(0.0, 2.0, text)]}


def test_proof_listens_and_flags_a_voice_that_does_not_say_the_script(make_app):
    narration = "It was a Friday night and we were stuck.\nThen a stranger walked up with a crown."
    app = make_app(EAR=True, TRANSCRIBE=heard("completely different words about cooking pasta"), GENERATE_VOICE=lambda t: tone(1.0))
    c = local(app)
    pid = send(c, photos(2), texts="", narration=narration).get_json()["id"]
    p = post_of(c, pid)
    assert p["status"] == "ready_for_approval"                                   # a note, not a stop
    assert p["edit"]["transcript"]["match"] < transcribe.MIN_MATCH and p["edit"]["transcript"]["captions"]
    assert any(i["code"] == "voice_mismatch" and not i["blocking"] for i in p["edit"]["issues"])
    media = app.extensions["hq"]["media_dir"]
    assert open(f"{media}/{pid}_captions.srt", encoding="utf-8").read().startswith("1\n")


def test_a_matching_voice_passes_quietly(make_app):
    narration = "It was a Friday night and we were stuck.\nThen a stranger walked up with a crown."
    app = make_app(EAR=True, TRANSCRIBE=heard("It was a Friday night and we were stuck. Then a stranger walked up with a crown."),
                   GENERATE_VOICE=lambda t: tone(1.0))
    c = local(app)
    p = post_of(c, send(c, photos(2), texts="", narration=narration).get_json()["id"])
    assert p["edit"]["transcript"]["match"] == 1.0 and not any(i.get("code") == "voice_mismatch" for i in p["edit"]["issues"])


class FakeHttp:
    def __init__(self, caption_status=200):
        self.calls, self.caption_status = [], caption_status

    def _r(self, status, body=None, headers=None):
        return type("R", (), {"status_code": status, "json": lambda s: body or {}, "headers": headers or {}, "text": json.dumps(body or {})})()

    def post(self, url, **kw):
        self.calls.append(("post", url, kw))
        if "captions" in url:
            return self._r(self.caption_status)
        if "upload/youtube/v3/videos" in url:
            return self._r(200, headers={"Location": "https://upload.example/abc"})
        return self._r(200)

    def put(self, url, **kw):
        self.calls.append(("put", url, kw))
        return self._r(200, {"id": "VID123"})

    def get(self, url, **kw):
        self.calls.append(("get", url, kw))
        return self._r(200, {"items": [{"id": "VID123", "statistics": {"viewCount": "1500", "likeCount": "90", "commentCount": "7"}}]})


def youtube(store, http):
    yt = YouTube(store, "id", "secret", "http://x/cb", privacy="public", http=http, clock=lambda: 0)
    store.save_connection("youtube", {"refresh_token": "r", "access_token": "t", "expires_at": 10 ** 9}, "Me")
    return yt


def test_youtube_gets_the_subtitles_and_a_missing_permission_is_only_a_note(make_app, tmp_path):
    store = make_app().extensions["hq"]["store"]
    video, srt_file = tmp_path / "v.mp4", tmp_path / "c.srt"
    video.write_bytes(b"0" * 100); srt_file.write_text("1\n00:00:00,000 --> 00:00:01,000\nHi\n", encoding="utf-8")
    post = {"seo": {"youtube": {"title": "T", "description": "D", "tags": []}}, "edit": {"transcript": {"language": "en"}}}
    http = FakeHttp()
    ref = youtube(store, http).post(post, "youtube", {}, {"video": str(video), "captions": str(srt_file)})
    assert ref.startswith("youtube:VID123 public") and "+subtitles" in ref
    cap = next(k for m, u, k in http.calls if "captions" in u)
    assert b"Hi" in cap["data"] and b'"videoId": "VID123"' in cap["data"]
    ref = youtube(store, FakeHttp(caption_status=403)).post(post, "youtube", {}, {"video": str(video), "captions": str(srt_file)})
    assert "Connect YouTube again" in ref
    assert youtube(store, FakeHttp()).stats(["VID123"]) == {"VID123": {"views": 1500, "likes": 90, "comments": 7}}


def test_real_results_teach_the_team_hits_and_flops(make_app, clock):
    app = make_app()
    hq = app.extensions["hq"]
    store, learner = hq["store"], hq["learner"]
    views = {}
    for i, (title, n) in enumerate([("Cozy rain story", 5000), ("Boss battle", 100), ("Plain one", 900), ("Another", 1000)]):
        pid = store.create_post(title, "", kind="video", platforms=["youtube"])
        store.update_post(pid, status="posted", posted_at=iso(clock.now), edit={"montage": {"sound": "lofi"}})
        store.add_delivery(pid, "youtube", iso(clock.now))
        d = store.deliveries_for(pid)[0]
        store.update_delivery(d["id"], status="posted", posted_at=iso(clock.now), ref=f"youtube:VIDEO{i:06d} public")
        views[f"VIDEO{i:06d}"] = n
    stats = lambda ids: {v: {"views": views[v], "likes": 1, "comments": 0} for v in ids}   # noqa: E731
    assert learner.check_performance(stats) == 4
    assert not [fb for fb in learner.recent() if fb["event"] in ("hit", "flop")]         # too new to judge
    clock.now += timedelta(days=3)
    learner.check_performance(stats)
    events = {fb["title"]: fb["event"] for fb in learner.recent() if fb["event"] in ("hit", "flop")}
    assert events == {"Cozy rain story": "hit", "Boss battle": "flop"}
    assert learner.performance(1)[0]["title"] == "Cozy rain story"
    assert any("Cozy rain story" in t for t in learner.rule_lessons())
    c = local(app)
    assert c.get("/api/learning").get_json()["results"][0]["views"] == 5000
    assert c.post("/api/learning/results", headers=HDR).status_code == 409                # YouTube is not connected here
