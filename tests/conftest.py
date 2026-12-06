import io
import os
import sys
from datetime import datetime, timezone

import pytest
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app  # noqa: E402

# a made-up shop with a price list, so the price, menu and handle rules can be tested (the app itself defaults to brand/pixel.json)
SAMPLE_BRAND = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "sample-cafe.json")


class FakeClock:
    """A clock the tests can move: 2026-11-23 09:00 UTC is 17:00 in Manila."""

    def __init__(self):
        self.now = datetime(2026, 11, 23, 9, 0, 0, tzinfo=timezone.utc)

    def __call__(self):
        return self.now


def png_bytes(color=(40, 140, 60), size=(600, 400), fmt="PNG"):
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, fmt)
    return buf.getvalue()


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def make_app(tmp_path, clock):
    def build(**cfg):
        base = {"DATA_DIR": str(tmp_path / "data"), "SYNC": True, "CLOCK": clock, "GEMINI_API_KEY": "", "LOCAL_MODEL": "off", "BRAND_FILE": SAMPLE_BRAND,
                "EAR": False}   # the real speech model is not run in tests: a test passes its own TRANSCRIBE
        base.update(cfg)
        return create_app(base)
    return build


@pytest.fixture
def app(make_app):
    return make_app()


@pytest.fixture
def client(app):
    c = app.test_client()
    c.environ_base["REMOTE_ADDR"] = "127.0.0.1"
    return c


HDR = {"X-Requested-With": "agent-hq"}


def upload(client, title="Blueberry Tea is here", brief="New drink, purple and green.", data=None, name="a.png"):
    return client.post(
        "/api/posts", headers=HDR,
        data={"title": title, "brief": brief, "image": (io.BytesIO(data or png_bytes()), name)},
        content_type="multipart/form-data",
    )


def pytest_collection_modifyitems(items):
    from tests.slow_tests import SLOW
    for item in items:
        if item.nodeid in SLOW:
            item.add_marker(pytest.mark.slow)
