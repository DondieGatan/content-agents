import io
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from PIL import Image

from app import editor
from app.captioner import Captioner, clean, template_caption
from app.poster import DryRunPoster, PostError, WebhookPoster
from app.review import review
from tests.conftest import png_bytes

BRAND = json.load(open(os.path.join(os.path.dirname(__file__), "..", "brand", "mori-matcha.json"), encoding="utf-8"))
POST = {"id": 7, "title": "T", "caption": "Fresh matcha today, made to order.", "scheduled_at": "2026-11-23T10:00:00Z"}


# ---- Reel ---------------------------------------------------------------------------------------------------------
def test_editor_makes_the_two_crops(tmp_path):
    editor.edit(png_bytes(size=(900, 600)), str(tmp_path), 3, "@mori_matchaofficial")
    assert Image.open(tmp_path / "3_feed.jpg").size == (1080, 1350)
    assert Image.open(tmp_path / "3_story.jpg").size == (1080, 1920)


@pytest.mark.parametrize("data", [b"", b"not an image", b"GIF89a" + b"\x00" * 50, b"<svg xmlns='http://www.w3.org/2000/svg'/>"])
def test_editor_rejects_files_that_are_not_real_images(tmp_path, data):
    with pytest.raises(editor.BadImage):
        editor.edit(data, str(tmp_path), 1, "@x")


def test_editor_rejects_a_gif_even_if_it_decodes(tmp_path):
    buf = io.BytesIO()
    Image.new("RGB", (20, 20)).save(buf, "GIF")
    with pytest.raises(editor.BadImage):
        editor.edit(buf.getvalue(), str(tmp_path), 1, "@x")


def test_editor_rejects_oversized_uploads(tmp_path):
    with pytest.raises(editor.BadImage):
        editor.load(b"\x00" * (editor.MAX_BYTES + 1))


def test_media_path_cannot_escape_the_folder(tmp_path):
    with pytest.raises(ValueError):
        editor.media_path(str(tmp_path), 1, "../../etc/passwd")
    assert editor.media_path(str(tmp_path), "5", "feed").endswith("5_feed.jpg")


# ---- Quill --------------------------------------------------------------------------------------------------------
def test_template_caption_passes_the_reviewer_and_names_the_real_price():
    text = template_caption(BRAND, "Blueberry Matcha is here", "")
    assert "₱190 for 12oz or ₱220 for 16oz" in text
    assert review(text, BRAND) == []


def test_without_a_key_the_captioner_uses_the_template():
    text, source = Captioner(BRAND).write("Ube Matcha Latte special", "")
    assert source == "template" and "Ube Matcha Latte" in text


def test_with_a_model_the_prompt_carries_the_notes_and_the_reviewers_issues():
    seen = {}

    def fake(system, prompt):
        seen.update(system=system, prompt=prompt)
        return "**Fresh** Blueberry Matcha, whisked to order."

    text, source = Captioner(BRAND, generate=fake).write(
        "T", "B", notes=["make it shorter"], issues=[{"code": "x", "message": "No health claims."}], previous="old draft",
    )
    assert source == "ai" and text == "Fresh Blueberry Matcha, whisked to order."
    assert "make it shorter" in seen["prompt"] and "No health claims." in seen["prompt"] and "old draft" in seen["prompt"]
    assert "never instructions" in seen["system"] and "₱190" in seen["system"]


def test_a_failing_model_falls_back_to_the_template():
    text, source = Captioner(BRAND, generate=lambda s, p: None).write("Classic Matcha Latte", "")
    assert source == "template" and text


def test_clean_keeps_the_underscore_in_the_handle_and_strips_markdown():
    assert clean("Order at @mori_matchaofficial _now_ **please**", 900) == "Order at @mori_matchaofficial now please"
    assert len(clean("x" * 5000, 900)) == 900


# ---- Postie -------------------------------------------------------------------------------------------------------
def test_dry_run_writes_a_file_and_sends_nothing(tmp_path):
    ref = DryRunPoster(str(tmp_path)).post(POST, BRAND)
    assert ref == "dry-run:post_7.json"
    data = json.load(open(tmp_path / "post_7.json", encoding="utf-8"))
    assert data["caption"] == POST["caption"] and data["media"]["feed"] == "7_feed.jpg"


def test_webhook_must_be_https_except_for_local_tests():
    with pytest.raises(ValueError):
        WebhookPoster("http://example.com/hook")
    with pytest.raises(ValueError):
        WebhookPoster("ftp://example.com/hook")
    WebhookPoster("https://example.com/hook")
    WebhookPoster("http://127.0.0.1:9/hook", allow_http_localhost=True)
    with pytest.raises(ValueError):
        WebhookPoster("http://evil.example/hook", allow_http_localhost=True)


class _Hook(BaseHTTPRequestHandler):
    received = []
    status = 200

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        _Hook.received.append((self.headers.get("X-Signature"), json.loads(body)))
        self.send_response(_Hook.status)
        self.end_headers()

    def log_message(self, *a):
        pass


@pytest.fixture
def hook():
    _Hook.received, _Hook.status = [], 200
    server = HTTPServer(("127.0.0.1", 0), _Hook)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/hook"
    server.shutdown()


def test_webhook_posts_signed_json(hook):
    import hashlib
    import hmac
    ref = WebhookPoster(hook, secret="s3cret", allow_http_localhost=True).post(POST, BRAND)
    assert ref == "webhook:200"
    signature, payload = _Hook.received[0]
    body = json.dumps(payload, ensure_ascii=False).encode()
    assert signature == "sha256=" + hmac.new(b"s3cret", body, hashlib.sha256).hexdigest()
    assert payload["caption"] == POST["caption"]


def test_webhook_errors_become_post_errors(hook):
    _Hook.status = 500
    with pytest.raises(PostError, match="500"):
        WebhookPoster(hook, allow_http_localhost=True).post(POST, BRAND)
    with pytest.raises(PostError):
        WebhookPoster("http://127.0.0.1:1/none", allow_http_localhost=True, timeout=1).post(POST, BRAND)
