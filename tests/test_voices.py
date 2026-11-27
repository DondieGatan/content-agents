"""The voice picker: languages and voices, "hear it first" previews, the owner's pick reaching Echo, and translating the text."""
import io
import json
import os

import pytest

from app.translator import TranslateError, Translator
from app.voiceover import KOKORO_VOICES, LANGUAGES, TONES, Echo, voice_catalog
from tests.conftest import HDR
from tests.test_montage import photos, tone
from tests.test_video import post_of


def local(app):
    c = app.test_client()
    c.environ_base["REMOTE_ADDR"] = "127.0.0.1"
    return c


def test_the_catalog_lists_each_language_with_its_own_voices():
    langs = voice_catalog("kokoro")
    assert [l["code"] for l in langs] == ["en-us", "en-gb", "es", "fr-fr", "it", "pt-br"]
    for letter, lang in zip(LANGUAGES, langs):
        ids = [v["id"] for v in lang["voices"]]
        assert lang["default"] in ids and all(i.startswith(letter) for i in ids)
        assert all(v["gender"] in ("male", "female") and v["name"][0].isupper() for v in lang["voices"])
    assert voice_catalog("gemini")[0]["code"] == "auto"            # Gemini reads any language it is given
    assert TONES["calm"]["speed"] < TONES["normal"]["speed"] < TONES["excited"]["speed"] < TONES["fast"]["speed"] <= 1.4


def test_kokoro_gets_the_language_and_speed_of_the_picked_voice(tmp_path):
    calls = []

    class FakeKokoro:
        def get_voices(self):
            return [v for vs in KOKORO_VOICES.values() for v in vs]

        def create(self, text, voice, speed, lang):
            import numpy as np
            calls.append((voice, speed, lang))
            return np.zeros(2400, dtype="float32"), 24000

    for name in ("kokoro-v1.0.onnx", "voices-v1.0.bin"):
        (tmp_path / name).write_bytes(b"x")
    echo = Echo(engine="kokoro", kokoro_dir=str(tmp_path), voice="am_adam", speed=1.1)
    echo._kokoro = FakeKokoro()
    echo.speak(["Hola amigos."], str(tmp_path / "a"), voice="ef_dora", speed=0.88)
    echo.speak(["Hello."], str(tmp_path / "b"))                   # nothing picked: the default voice and speed
    echo.speak(["Ciao."], str(tmp_path / "c"), voice="im_nicola", speed=9)
    assert calls == [("ef_dora", 0.88, "es"), ("am_adam", 1.1, "en-us"), ("im_nicola", 1.4, "it")]


def test_the_form_gets_the_voices_and_whether_translating_works(make_app):
    c = local(make_app(VOICE_ENGINE="kokoro", GENERATE_VOICE=lambda t: tone(0.2)))
    d = c.get("/api/voices").get_json()
    assert d["engine"] == "kokoro" and d["available"] is True and d["translate"] is False
    assert len(d["languages"]) == 6 and [t["key"] for t in d["tones"]] == ["calm", "normal", "excited", "fast"]
    outside = c.get("/api/voices", environ_base={"REMOTE_ADDR": "10.0.0.9"})
    assert outside.status_code == 403


def test_a_voice_preview_is_made_once_and_played_back_as_audio(make_app, tmp_path):
    made = []
    app = make_app(VOICE_ENGINE="kokoro", GENERATE_VOICE=lambda t: made.append(t) or tone(0.5))
    c = local(app)
    r = c.get("/api/voices/ef_dora/sample?tone=excited")
    assert r.status_code == 200 and r.mimetype == "audio/wav" and r.data[:4] == b"RIFF"
    assert made == [LANGUAGES["e"]["sample"]]                     # the preview speaks the voice's own language
    assert c.get("/api/voices/ef_dora/sample?tone=excited").status_code == 200 and len(made) == 1   # kept, not made again
    assert c.get("/api/voices/ef_dora/sample?tone=calm").status_code == 200 and len(made) == 2
    assert c.get("/api/voices/not_a_voice/sample").status_code == 400
    assert c.get("/api/voices/..%2F..%2Fsecret/sample").status_code in (400, 404)
    assert sorted(os.listdir(tmp_path / "data" / "voice_samples")) ==["kokoro_ef_dora_calm.wav", "kokoro_ef_dora_excited.wav"]


def test_without_any_voice_the_preview_says_how_to_set_one_up(make_app):
    c = local(make_app(VOICE_ENGINE="kokoro"))
    r = c.get("/api/voices/am_adam/sample")
    assert r.status_code == 503 and "Kokoro" in r.get_json()["error"]


def montage(c, **extra):
    data = {"title": "Una noche en Roblox", "platforms": ["tiktok"], "sound": "none", "texts": "",
            "narration": "Era viernes por la noche.\nY entonces llegó un extraño.",
            "photos": [(io.BytesIO(b), f"p{i}.png") for i, b in enumerate(photos(2))], **extra}
    return c.post("/api/montages", headers=HDR, data=data, content_type="multipart/form-data")


def test_the_picked_voice_and_tone_are_kept_with_the_video(make_app):
    c = local(make_app(VOICE_ENGINE="kokoro", GENERATE_VOICE=lambda t: tone(1.0)))
    r = montage(c, voice="ef_dora", tone="calm")
    assert r.status_code == 202, r.get_json()
    p = post_of(c, r.get_json()["id"])
    assert p["status"] == "ready_for_approval", (p["status"], p["error"])
    assert p["edit"]["montage"]["voice"] == {"id": "ef_dora", "tone": "calm"}
    bad = montage(c, voice="zz_nobody")
    assert bad.status_code == 400 and "listed voices" in bad.get_json()["error"]
    odd = post_of(c, montage(c, voice="am_adam", tone="screaming").get_json()["id"])
    assert odd["edit"]["montage"]["voice"] == {"id": "am_adam", "tone": "normal"}


def fake_translation(answer):
    seen = []

    def gen(prompt):
        seen.append(prompt)
        out = answer(json.loads(prompt.rsplit(chr(10) * 2, 1)[1])) if callable(answer) else answer
        return out if isinstance(out, str) else json.dumps(out)
    return gen, seen


def test_translate_keeps_every_line_in_place(make_app):
    gen, seen = fake_translation(lambda boxes: {k: [f"ES:{line}" if line else "" for line in v] for k, v in boxes.items()})
    c = local(make_app(GENERATE_TRANSLATE=gen))
    assert c.get("/api/voices").get_json()["translate"] is True
    r = c.post("/api/translate", headers=HDR, json={"language": "es", "narration": ["It was Friday.", "", "HUSS!"], "texts": ["Part 1"]})
    assert r.status_code == 200, r.get_json()
    assert r.get_json() == {"narration": ["ES:It was Friday.", "", "ES:HUSS!"], "texts": ["ES:Part 1"]}
    assert "Spanish" in seen[0] and "ALL CAPS" in seen[0]
    only = c.post("/api/translate", headers=HDR, json={"language": "fr-fr", "narration": ["Hello."], "texts": ["", ""]}).get_json()
    assert only == {"narration": ["ES:Hello."], "texts": ["", ""]}          # an empty box is left alone, not sent
    assert '"texts"' not in seen[1].rsplit(chr(10) * 2, 1)[1]


def test_translate_refuses_bad_answers_and_explains_what_is_missing(make_app, client):
    r = client.post("/api/translate", headers=HDR, json={"language": "es", "narration": ["Hi."]})
    assert r.status_code == 400 and "GEMINI_API_KEY" in r.get_json()["error"]            # no key in this app
    gen, _ = fake_translation({"narration": ["only one line"]})
    c = local(make_app(GENERATE_TRANSLATE=gen))
    r = c.post("/api/translate", headers=HDR, json={"language": "es", "narration": ["One.", "Two."]})
    assert r.status_code == 400 and "number of lines" in r.get_json()["error"]
    assert c.post("/api/translate", headers=HDR, json={"language": "klingon", "narration": ["Hi."]}).status_code == 400
    assert c.post("/api/translate", headers=HDR, json={"language": "es", "narration": ["", " "]}).status_code == 400
    assert c.post("/api/translate", json={"language": "es", "narration": ["Hi."]}).status_code == 403   # needs the page's header
    gen, _ = fake_translation("not json at all")
    with pytest.raises(TranslateError):
        Translator(generate=gen).translate("Spanish", {"narration": ["Hi."]})


def test_translate_with_gemini_sends_the_key_only_in_the_header():
    sent = []

    class Http:
        def post(self, url, json=None, headers=None, timeout=None):
            sent.append((url, headers))
            body = {"candidates": [{"content": {"parts": [{"text": '{"narration": ["Hola."]}'}]}}]}
            return type("R", (), {"status_code": 200, "json": lambda s: body})()

    out = Translator("secret-key", http=Http()).translate("Spanish", {"narration": ["Hello."], "texts": []})
    assert out == {"narration": ["Hola."], "texts": []}
    assert "secret-key" not in sent[0][0] and sent[0][1]["x-goog-api-key"] == "secret-key"
