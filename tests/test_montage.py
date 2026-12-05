"""Montage: photos to a vertical video, then the video team (Splice, Proof, Frame, Scout, Judge) as for any clip."""
import io
import os
import wave
from datetime import timedelta

from PIL import Image

from app import montage, video_editor
from tests.conftest import HDR, png_bytes
from tests.test_video import post_of, state


def photos(n, size=(600, 400)):
    colors = [(200, 60, 60), (60, 160, 90), (60, 90, 200), (220, 180, 40), (120, 60, 160)]
    return [png_bytes(colors[i % len(colors)], size) for i in range(n)]


def send(client, images, texts="Things every player has done\nSaid brb and never came back\nFell off on the LAST jump",
         platforms=("tiktok", "youtube"), sound="beat", title="Things every Roblox player has done", narration=None):
    data = {"title": title, "brief": "A relatable list.", "platforms": list(platforms), "sound": sound, "texts": texts,
            "photos": [(io.BytesIO(b), f"p{i}.png") for i, b in enumerate(images)]}
    if narration:
        data["narration"] = narration
    return client.post("/api/montages", headers=HDR, data=data, content_type="multipart/form-data")


def test_text_is_cleaned_and_slide_times_are_planned():
    assert montage.clean_text("  Things 😭  EVERY   player️ has done ") == "Things EVERY player has done"
    assert len(montage.clean_text("x" * 200)) == 90
    assert montage.plan_seconds(3, 2.6, 2.0) == [2.0, 2.6, 2.6]
    layer = montage.text_layer("Said brb and never came back")
    assert layer.size == (1080, 1920) and layer.getbbox()[1] > 250 and layer.getbbox()[3] < 900   # upper third, clear of the buttons
    assert montage.text_layer("").getbbox() is None


def test_photos_become_a_checked_vertical_video_with_text_and_a_beat(client, app):
    r = send(client, photos(3))
    assert r.status_code == 202, r.get_json()
    pid = r.get_json()["id"]
    p = post_of(client, pid)
    assert p["status"] == "ready_for_approval", (p["status"], p["error"])
    rep = p["edit"]["montage"]["report"]
    assert rep["photos"] == 3 and abs(rep["seconds"] - 6.5) < 0.05 and rep["sound"] == "beat"
    assert p["edit"]["settings"]["jump_cuts"] is False and p["edit"]["settings"]["hook"] == ""
    m = p["edit"]["measured"]
    assert m["size"] == "1080x1920" and abs(m["seconds"] - 6.5) < 0.2 and abs(m["lufs"] - -14) < 1.5   # Splice levelled the beat
    assert p["edit"]["montage"]["texts"] == ["Things every player has done", "Said brb and never came back", "Fell off on the LAST jump"]
    agents = [e["agent"] for e in state(client)["events"]]
    assert agents.count("montage") >= 2 and all(a in agents for a in ("splice", "proof", "frame", "scout", "judge"))
    media_dir = app.extensions["hq"]["media_dir"]
    assert sorted(n for n in os.listdir(media_dir) if n.startswith(f"{pid}_photo")) == [f"{pid}_photo{i}.jpg" for i in range(3)]
    assert not os.listdir(os.path.join(media_dir, f"{pid}_slides"))      # the working slides are cleaned up
    assert client.post(f"/api/posts/{pid}/approve", headers=HDR).status_code == 200


def test_a_silent_montage_and_slides_without_text(client):
    pid = send(client, photos(2), texts="", sound="none").get_json()["id"]
    p = post_of(client, pid)
    assert p["status"] == "ready_for_approval" and any(i["code"] == "silent" for i in p["edit"]["issues"])


def test_bad_photo_sets_are_refused_and_nothing_is_kept(client, app):
    assert send(client, photos(1)).status_code == 400
    assert send(client, photos(31)).status_code == 400
    r = send(client, [*photos(2), b"not an image at all"])
    assert r.status_code == 400
    assert send(client, photos(2), platforms=()).status_code == 400
    assert send(client, photos(2), title="  ").status_code == 400
    assert state(client)["posts"] == []
    media_dir = app.extensions["hq"]["media_dir"]
    assert not os.path.exists(media_dir) or not os.listdir(media_dir)


def test_chief_restarts_an_unfinished_montage_from_its_kept_photos(client, app, clock):
    store = app.extensions["hq"]["store"]
    pid = send(client, photos(2)).get_json()["id"]
    media_dir = app.extensions["hq"]["media_dir"]
    os.remove(os.path.join(media_dir, f"{pid}_source.mp4"))                 # as if the app stopped before the clip was made
    edit = store.get_post(pid)["edit"]
    edit["montage"].pop("report")
    store.update_post(pid, status="editing", edit=edit)
    clock.now += timedelta(minutes=5)
    report = client.post("/api/chief/check", headers=HDR).get_json()["chief"]
    assert any(f["acted"] and "Montage" in f["text"] and "from the photos" in f["text"] for f in report["findings"])
    assert post_of(client, pid)["status"] == "ready_for_approval"


# ---- Echo: the voiceover ------------------------------------------------------------------------------------------------
import math  # noqa: E402
import struct  # noqa: E402

from app.voiceover import Echo, sentences, subtitle_times  # noqa: E402


def tone(seconds):
    """What a fake voice returns: 24 kHz 16-bit mono PCM of a soft tone, `seconds` long."""
    return b"".join(struct.pack("<h", int(6000 * math.sin(2 * math.pi * 220 * i / 24000))) for i in range(int(24000 * seconds)))


def test_subtitles_are_short_pieces_timed_by_length():
    parts = sentences("So a stranger offered me free Robux. This is the craziest thing that has ever happened to me in a game, so stay till the end, because the twist is wild.")
    assert parts[0] == "So a stranger offered me free Robux." and all(len(p) <= 70 for p in parts) and len(parts) == 3
    times = subtitle_times("One two. Three four five six.", 6.0)
    assert times[0][1] == 0 and times[-1][2] == 6.0 and times[0][2] < times[1][2]


def test_echo_waits_out_a_busy_voice_service_and_never_shows_the_key():
    calls, slept = [], []

    class Busy:
        def __init__(self):
            self.n = 0

        def post(self, url, **kw):
            self.n += 1
            calls.append(kw["headers"]["x-goog-api-key"])
            if self.n == 1:
                return type("R", (), {"status_code": 429, "json": lambda s: {}})()
            import base64
            body = {"candidates": [{"content": {"parts": [{"inlineData": {"data": base64.b64encode(tone(0.5)).decode()}}]}}]}
            return type("R", (), {"status_code": 200, "json": lambda s: body})()

    import tempfile
    out = Echo("secret-key", http=Busy(), sleep=slept.append).speak(["Hello there."], tempfile.mkdtemp())
    assert out[0]["seconds"] == 0.5 and slept and calls == ["secret-key", "secret-key"]
    class Refused:
        def post(self, url, **kw):
            return type("R", (), {"status_code": 403, "json": lambda s: {}})()
    import pytest
    from app.voiceover import VoiceError
    with pytest.raises(VoiceError) as err:
        Echo("secret-key", http=Refused(), sleep=lambda s: None).speak(["Hello."], tempfile.mkdtemp())
    assert "secret-key" not in str(err.value)


def test_a_narrated_montage_times_each_slide_to_its_voice(make_app):
    lengths = iter([4.0, 6.0])
    app = make_app(GENERATE_VOICE=lambda text: tone(next(lengths)))
    client = app.test_client(); client.environ_base["REMOTE_ADDR"] = "127.0.0.1"
    r = send(client, photos(2), texts="", narration="It was a Friday night. We were stuck.\nThen a stranger walked up, with a crown and a dragon.")
    assert r.status_code == 202, r.get_json()
    pid = r.get_json()["id"]
    p = post_of(client, pid)
    assert p["status"] == "ready_for_approval", (p["status"], p["error"])
    rep = p["edit"]["montage"]["report"]
    assert rep["voice"] is True and abs(rep["seconds"] - (4.0 + 6.0 + 2 * 0.15 + 2 * 0.45 + 0.6)) < 0.1
    assert p["edit"]["settings"]["max_seconds"] == 180                       # a story may run to the Shorts limit
    assert abs(p["edit"]["measured"]["lufs"] - -14) < 1.5
    assert any(e["agent"] == "echo" and "narration" in e["message"] for e in state(client)["events"])


def test_narration_needs_a_key_and_one_piece_per_photo(make_app, client):
    assert send(client, photos(2), narration="One.\nTwo.").status_code == 400          # no Gemini key in this app
    app = make_app(GENERATE_VOICE=lambda text: tone(1.0))
    c = app.test_client(); c.environ_base["REMOTE_ADDR"] = "127.0.0.1"
    r = send(c, photos(3), narration="Only one line for three photos.")
    assert r.status_code == 400 and "one piece of narration" in r.get_json()["error"]


def test_word_captions_and_beat_drops(make_app):
    from app.montage import beat_drops, word_times
    assert beat_drops(["Somewhere in this town...", "HUSS!", "Huss huss!", "He said hi!"]) == {1, 2}
    words = word_times([("one guy is", 0.0, 3.0)])
    assert [w for w, a, b in words] == ["one", "guy", "is"] and words[0][1] == 0.0 and abs(words[-1][2] - 3.0) < 1e-6
    lengths = iter([2.0, 0.6])
    app = make_app(GENERATE_VOICE=lambda text: tone(next(lengths)))
    c = app.test_client(); c.environ_base["REMOTE_ADDR"] = "127.0.0.1"
    data_texts = ""
    r = c.post("/api/montages", headers=HDR, content_type="multipart/form-data", data={
        "title": "One kid at the court", "platforms": ["tiktok"], "sound": "phonk", "captions": "words", "texts": data_texts,
        "narration": "Somewhere in this town, one kid is still at the court.\nHUSS!",
        "photos": [(io.BytesIO(b), f"p{i}.png") for i, b in enumerate(photos(2))]})
    assert r.status_code == 202, r.get_json()
    p = post_of(c, r.get_json()["id"])
    assert p["status"] == "ready_for_approval", (p["status"], p["error"])
    rep = p["edit"]["montage"]["report"]
    assert rep["captions"] == "words" and rep["impacts"] == [1] and rep["sound"] == "phonk"
    assert abs(p["edit"]["measured"]["lufs"] - -14) < 2


def test_a_title_card_never_prints_over_the_line_captions(tmp_path, monkeypatch):
    drawn = {"title": [], "line": []}              # where each layer's words landed (the layer files are cleared after the build)
    for name, key in (("title_layer", "title"), ("text_layer", "line")):
        def spy(*a, real=getattr(montage, name), key=key, **k):
            img = real(*a, **k)
            drawn[key].append(img.getbbox())
            return img
        monkeypatch.setattr(montage, name, spy)
    shots = []
    for i in range(2):
        shots.append(str(tmp_path / f"p{i}.jpg"))
        Image.new("RGB", (540, 960), (20, 20, 40)).save(shots[-1])
    voice = []
    for i in range(2):
        path = str(tmp_path / f"v{i}.wav")
        with wave.open(path, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(24000)
            w.writeframes(bytes(2 * 24000 * 6))
        long_line = "It was midnight on our blocky server and the four of us were chilling by the campfire when the map went quiet"
        voice.append({"path": path, "seconds": 6.0, "subtitles": [(long_line, 0.0, 2.0), ("Then we heard it.", 4.8, 6.0)]})
    montage.build(shots, [], str(tmp_path / "out.mp4"), str(tmp_path / "slides"), sound="none", voice=voice, captions="lines",
                  title="Huss Huss Huss: The Midnight Sound That Nobody On The Server Expected")
    card_bottom, first, later = drawn["title"][0][3], drawn["line"][0], drawn["line"][1]
    assert first[1] > card_bottom                  # the line under the card, not across it
    assert later[1] < first[1]                     # once the card has gone, the line is back in its usual place


def test_cards_headers_and_captions_stay_below_the_channel_name():
    name = video_editor._band("@a_channel_name").getbbox()
    long_words = "My best friend quit this game two years ago and then an invite arrived"
    for layer in (montage.title_layer(long_words), montage.title_layer(long_words, small=True), montage.title_layer("Short", small=True),
                  montage.header_layer(long_words), montage.text_layer(long_words, limit=160)):
        assert layer.getbbox()[1] > name[3]
    word_top = montage.word_layer("Wgy", impact=True).getbbox()[1]
    for card in (montage.title_layer(long_words), montage.header_layer(long_words)):
        assert card.getbbox()[3] <= word_top
