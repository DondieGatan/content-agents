"""When Gemini gives nothing, the model on this computer writes the caption and hashtags; otherwise the template does."""
import json

import pytest
import requests

from app import local_ai
from app.captioner import Captioner
from app.seo import Scout, schema
from tests.conftest import SAMPLE_BRAND

with open(SAMPLE_BRAND, encoding="utf-8") as f:
    BRAND = json.load(f)


class Reply:
    def __init__(self, data, status=200):
        self.status_code, self._data = status, data

    def json(self):
        return self._data


class Ollama:
    def __init__(self, answer="A cosy new drink.", models=(local_ai.MODEL,), done="stop"):
        self.answer, self.models, self.done, self.calls = answer, models, done, []

    def get(self, url, timeout=None):
        return Reply({"models": [{"name": m} for m in self.models]})

    def post(self, url, json=None, timeout=None):
        self.calls.append(json)
        if isinstance(self.answer, Exception):
            raise self.answer
        return Reply({"message": {"content": self.answer}, "done_reason": self.done})


def writer(ollama, busy=lambda: False, **kw):
    return local_ai.LocalWriter(http=ollama, busy=busy, **kw)


def test_it_asks_with_thinking_off():
    ollama = Ollama("<think>hmm</think>\nHello.")
    assert writer(ollama).ask("system", "prompt") == "Hello."
    body = ollama.calls[0]
    assert body["model"] == "qwen3.5:4b" and body["think"] is False and body["stream"] is False and "format" not in body


@pytest.mark.parametrize("ollama", [Ollama(models=("other:1b",)), Ollama(requests.Timeout()), Ollama(""), Ollama(done="length")])
def test_when_it_cannot_help_it_says_nothing(ollama):
    assert writer(ollama).ask("s", "p") is None


def test_it_waits_for_a_render_to_finish():
    renders, naps = [True, True, False], []
    assert writer(Ollama("Hi."), busy=lambda: renders.pop(0), sleep=naps.append).ask("s", "p") == "Hi."
    assert naps == [15, 15]


def test_it_gives_up_on_a_render_that_does_not_end():
    ollama = Ollama()
    assert writer(ollama, busy=lambda: True, sleep=lambda s: None, wait=30).ask("s", "p") is None and ollama.calls == []


def test_a_caption_gemini_could_not_write_comes_from_this_computer():
    ollama = Ollama("Purple and green in one cup.")
    captioner = Captioner(BRAND, generate=lambda s, p: None, local=writer(ollama))
    assert captioner.write("Blueberry Tea", "new drink") == ("Purple and green in one cup.", "local")


def test_gemini_comes_first_and_a_rejected_draft_goes_to_the_template():
    ollama = Ollama()
    first = Captioner(BRAND, generate=lambda s, p: "From Gemini.", local=writer(ollama))
    assert first.write("Blueberry Tea", "new drink") == ("From Gemini.", "ai") and ollama.calls == []
    retry = Captioner(BRAND, generate=lambda s, p: None, local=writer(ollama))
    assert retry.write("Blueberry Tea", "x", issues=[{"message": "no links"}])[1] == "template" and ollama.calls == []


def test_titles_and_hashtags_come_from_this_computer_too():
    answer = {"tiktok_caption": "Would you try it? #newdrink"}
    ollama = Ollama(json.dumps(answer))
    scout = Scout(BRAND, generate=lambda s, p: None, local=writer(ollama))
    seo, source = scout.write("Blueberry Tea", "new drink", ["tiktok"])
    assert source == "local" and seo["tiktok"]["caption"] == answer["tiktok_caption"]
    assert ollama.calls[0]["format"] == schema(["tiktok"]) and ollama.calls[0]["format"]["required"] == ["tiktok_caption"]


def test_forgotten_hashtags_are_added_and_written_ones_are_kept():
    answer = {"youtube_title": "A new drink", "youtube_description": "Have a look.", "youtube_tags": ["tea"],
              "tiktok_caption": "Would you try it?"}
    seo = Scout(BRAND, generate=lambda s, p: None, local=writer(Ollama(json.dumps(answer)))).write("Tea", "new", ["youtube", "tiktok"])[0]
    assert "#" in seo["tiktok"]["caption"] and "#Shorts" in seo["youtube"]["description"]
    own = {"tiktok_caption": "Try it #mine"}
    seo = Scout(BRAND, generate=lambda s, p: None, local=writer(Ollama(json.dumps(own)))).write("Tea", "new", ["tiktok"])[0]
    assert seo["tiktok"]["caption"] == "Try it #mine"


def test_an_unreadable_reply_leaves_the_template():
    scout = Scout(BRAND, generate=lambda s, p: None, local=writer(Ollama("not json")))
    assert scout.write("Blueberry Tea", "new drink", ["youtube", "tiktok"])[1] == "template"


def test_the_app_switches_it_on_only_outside_the_test_mode(make_app):
    def captioner(app):
        return app.extensions["hq"]["pipeline"].captioner
    assert captioner(make_app()).local is None
    assert captioner(make_app(LOCAL_MODEL="qwen3.5:4b", LOCAL_HTTP=Ollama())).local.model == "qwen3.5:4b"
    assert captioner(make_app(LOCAL_MODEL="off", LOCAL_HTTP=Ollama())).local is None
