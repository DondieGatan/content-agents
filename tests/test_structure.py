"""The shape of the code: the pieces stay small and each one is where the docs say it is. These fail when a function or a file grows back
into the kind of block that is hard to read, so it is split again instead."""
import ast
import glob
import os

import pytest

from app import pipeline as pipeline_module
from app.flow.delivery import Delivery
from app.flow.housekeeping import Housekeeping
from app.flow.photo import PhotoFlow
from app.flow.video import VideoFlow
from app.pipeline import Pipeline, WorkflowError, video_files

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# every public name the workflow had before it was split into app/flow: callers (the routes, the hub, WhatsApp, Autopilot, the tests) use these
PUBLIC = """submit approve revise edit_caption reject tick mark_posted finish retry submit_video submit_montage submit_translation submit_animation
recut pick_thumbnail edit_seo upload_now set_publish_at publish_at_local asked_time pick_music post_on_approve tiktok_by_hand by_hand youtube_books
can_book booked upload_gap spaced poster_for with_buffer can_post free_space remove_post paused_platforms requeue zone_name tz is_active""".split()


@pytest.mark.parametrize("name", PUBLIC)
def test_the_workflow_kept_every_public_method(name):
    assert callable(getattr(Pipeline, name)), name


def test_the_workflow_is_made_of_its_topics():
    assert Pipeline.__mro__[1:5] == (PhotoFlow, VideoFlow, Delivery, Housekeeping)
    assert pipeline_module.WorkflowError is WorkflowError and callable(video_files)


def test_no_method_is_defined_twice_across_the_topics():
    seen = {}
    for cls in (PhotoFlow, VideoFlow, Delivery, Housekeeping, Pipeline):
        for name, value in vars(cls).items():
            if callable(value) or isinstance(value, staticmethod):
                assert name not in seen, f"{name} is in both {seen[name]} and {cls.__name__}"
                seen[name] = cls.__name__


def _functions(path):
    tree = ast.parse(open(path, encoding="utf-8").read())
    return [(n.name, n.end_lineno - n.lineno + 1) for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]


def test_create_app_is_small_and_the_routes_live_in_app_web():
    sizes = dict(_functions(os.path.join(ROOT, "app", "__init__.py")))
    assert sizes["create_app"] < 100, sizes["create_app"]
    assert sizes["start_ticker"] < 10
    for path in glob.glob(os.path.join(ROOT, "app", "web", "*.py")):
        assert len(open(path, encoding="utf-8").read().splitlines()) < 400, path


def test_the_hub_is_small_and_its_routes_live_in_app_web():
    sizes = dict(_functions(os.path.join(ROOT, "app", "hub.py")))
    assert sizes["_hub_app"] < 40, sizes["_hub_app"]
    for name in ("hub_common", "hub_auth", "hub_admin"):
        assert len(open(os.path.join(ROOT, "app", "web", name + ".py"), encoding="utf-8").read().splitlines()) < 250


def test_the_parts_are_built_in_one_place():
    sizes = dict(_functions(os.path.join(ROOT, "app", "wiring.py")))
    assert sizes["build"] < 200


@pytest.mark.parametrize("path", sorted(glob.glob(os.path.join(ROOT, "app", "flow", "*.py")) + [os.path.join(ROOT, "app", "pipeline.py")]))
def test_no_workflow_file_grows_back_into_a_giant(path):
    assert len(open(path, encoding="utf-8").read().splitlines()) < 650, path


def test_the_route_table_is_complete(app):
    rules = {r.rule for r in app.url_map.iter_rules()}
    for must in ("/", "/api/state", "/api/health", "/api/posts", "/api/videos", "/api/montages", "/api/animate", "/api/autopilot",
                 "/api/posts/<int:post_id>/approve", "/api/posts/<int:post_id>/publish_at", "/api/posts/<int:post_id>/remove",
                 "/api/connect/<platform>", "/connect/<platform>/callback", "/api/chief/check", "/api/tick", "/api/music", "/api/voices",
                 "/api/characters", "/api/prompts", "/api/picture", "/api/learning", "/api/trends", "/api/team",
                 "/api/settings/time_zone", "/api/settings/post_on_approve", "/api/platforms/<platform>/keys"):
        assert must in rules, must
    assert len([r for r in rules if r.startswith(("/api", "/connect"))]) >= 65


def test_every_agent_has_its_claude_code_description():
    from app.agents import AGENTS
    have = {os.path.splitext(f)[0] for f in os.listdir(os.path.join(ROOT, ".claude", "agents"))}
    assert {a["key"] for a in AGENTS} <= have
