"""Create: pick who writes the picture prompts (Gemini, this computer) and draw a picture here, only ever on Cloudflare's free plan."""
import base64
import io
import json

import pytest

from app import prompts
from app.accounts import required_role
from tests.conftest import HDR, png_bytes
from tests.test_local_ai import Ollama, Reply

LINES = ["I joined a strange town.", "Every door was locked.", "Then one opened."]


@pytest.fixture(autouse=True)
def no_real_keys(monkeypatch):
    monkeypatch.delenv("CLOUDFLARE_ACCOUNT_ID", raising=False)
    monkeypatch.delenv("CLOUDFLARE_API_TOKEN", raising=False)


def client_for(app):
    c = app.test_client()
    c.environ_base["REMOTE_ADDR"] = "127.0.0.1"
    return c


def ask(client, **body):
    return client.post("/api/prompts", json={"writer": "gemini", "lines": LINES, **body}, headers=HDR)


def test_gemini_writes_one_scene_per_line(make_app):
    seen = []

    def gemini(system, prompt, json_mode):
        seen.append((prompt, json_mode))
        return '```json\n{"scenes": ["a town gate", "a locked door", "an open door"]}\n```'

    out = ask(client_for(make_app(GENERATE_TEAM=gemini)), characters="Rin: a pink bow", style="stick")
    assert out.status_code == 200 and out.get_json() == {"start": 0, "scenes": ["a town gate", "a locked door", "an open door"]}
    prompt, json_mode = seen[0]
    assert json_mode and "Rin: a pink bow" in prompt and "stick figures" in prompt and "3. Then one opened." in prompt


def test_this_computer_writes_a_few_lines_at_a_time(make_app, monkeypatch):
    monkeypatch.setattr("app.local_ai.rendering", lambda: False)
    lines = [f"Line {i}" for i in range(6)]
    ollama = Ollama(json.dumps({"scenes": ["e", "f"]}))
    app = make_app(LOCAL_MODEL="qwen3.5:4b", LOCAL_HTTP=ollama)
    app.extensions["hq"]["pipeline"].captioner.local.busy = lambda: False
    out = ask(client_for(app), writer="local", lines=lines, start=4)
    assert out.get_json() == {"start": 4, "scenes": ["e", "f"]}
    assert ollama.calls[0]["format"] == prompts.SCHEMA and "lines 5 to 6" in ollama.calls[0]["messages"][1]["content"]
    assert prompts.check({"writer": "local", "lines": lines})[3] == prompts.BATCH["local"]


def test_it_says_why_it_cannot_write(make_app):
    client = client_for(make_app())
    assert "no Gemini key" in ask(client).get_json()["error"]
    assert "Ollama" in ask(client, writer="local").get_json()["error"]
    silent = client_for(make_app(GENERATE_TEAM=lambda s, p, j: None))
    assert ask(silent).status_code == 409


def test_a_render_is_not_waited_for(make_app):
    ollama = Ollama()
    app = make_app(LOCAL_MODEL="qwen3.5:4b", LOCAL_HTTP=ollama)
    app.extensions["hq"]["pipeline"].captioner.local.busy = lambda: True
    out = ask(client_for(app), writer="local")
    assert out.status_code == 409 and "rendering" in out.get_json()["error"] and not ollama.calls


@pytest.mark.parametrize("body", [{"writer": "other"}, {"lines": []}, {"lines": ["one", "  "]}, {"lines": ["x"] * 31}, {"start": 3},
                                  {"start": "0"}])
def test_bad_requests_are_refused(make_app, body):
    assert ask(client_for(make_app(GENERATE_TEAM=lambda s, p, j: "{}")), **body).status_code == 400


def test_missing_scenes_stay_blank():
    assert prompts.scenes('{"scenes": ["a"]}', 3) == ["a", "", ""]
    assert prompts.scenes("no json here", 3) is None and prompts.scenes('{"scenes": []}', 3) is None


class Cloudflare:
    def __init__(self, status=200, errors=()):
        self.status, self.errors, self.calls = status, list(errors), []

    def post(self, url, headers=None, files=None, timeout=None):
        self.calls.append((url, files))
        if self.status != 200:
            return Reply({"errors": self.errors}, self.status)
        return Reply({"result": {"image": base64.b64encode(png_bytes()).decode()}})


def with_keys(monkeypatch):
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "a" * 32)
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "t" * 40)


def draw(client, **data):
    return client.post("/api/picture", data={"prompt": "A locked door.", **data}, headers=HDR, content_type="multipart/form-data")


def test_a_picture_is_drawn_and_the_first_one_keeps_the_characters(make_app, monkeypatch):
    with_keys(monkeypatch)
    cf = Cloudflare()
    out = draw(client_for(make_app(HTTP=cf)), reference=(io.BytesIO(png_bytes()), "first.png"))
    assert out.status_code == 200 and out.get_json()["type"] == "image/png"
    assert base64.b64decode(out.get_json()["image"]) == png_bytes()
    files = cf.calls[0][1]
    assert "input_image_0" in files and "same characters" in files["prompt"][1]


def test_drawing_never_falls_back_to_a_service_that_can_cost(make_app, monkeypatch):
    paid = []
    app = make_app(GEMINI_API_KEY="key-not-used", GENERATE_IMAGE=lambda p, r: paid.append(p), HTTP=Cloudflare())
    out = draw(client_for(app))
    assert out.status_code == 409 and "Cloudflare" in out.get_json()["error"] and not paid


def test_a_used_up_allowance_is_said_plainly_without_the_token(make_app, monkeypatch):
    with_keys(monkeypatch)
    out = draw(client_for(make_app(HTTP=Cloudflare(429, [{"code": 3036, "message": "daily free allocation"}]))))
    assert out.status_code == 409 and "used up" in out.get_json()["error"] and "t" * 40 not in out.get_data(as_text=True)


def test_a_broken_reference_or_an_empty_prompt_is_refused(make_app, monkeypatch):
    with_keys(monkeypatch)
    client = client_for(make_app(HTTP=Cloudflare()))
    assert draw(client, reference=(io.BytesIO(b"not a picture"), "x.png")).status_code == 400
    assert draw(client, prompt="  ").status_code == 400


def test_the_screen_is_told_which_tools_are_there(make_app, monkeypatch):
    assert client_for(make_app()).get("/api/create-tools").get_json() == {"gemini": False, "local": False, "pictures": False}
    with_keys(monkeypatch)
    app = make_app(GENERATE_TEAM=lambda s, p, j: "", LOCAL_MODEL="qwen3.5:4b", LOCAL_HTTP=Ollama())
    assert client_for(app).get("/api/create-tools").get_json() == {"gemini": True, "local": True, "pictures": True}


def test_editors_may_use_them():
    assert required_role("POST", "/api/prompts") == required_role("POST", "/api/picture") == "editor"
