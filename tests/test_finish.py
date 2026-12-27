"""Done without a platform: part of a video is out and the owner will not post the rest (against the fakes of the booking tests)."""
import os

import pytest

from app.accounts import required_role
from app.platforms import BOOKED_REF
from app.pipeline import WorkflowError
from tests.conftest import HDR
from tests.test_youtube_booking import one, queued, yt  # noqa: F401  (yt is a fixture)

BOTH = ("tiktok", "youtube")


def partly_out(pipeline, store, clock, tiktok="inbox", youtube="posted"):
    pid, _ = queued(pipeline, store, clock, platforms=BOTH)
    store.update_delivery(one(store, pid, "youtube")["id"], status=youtube, ref="youtube:VID123")
    store.update_delivery(one(store, pid, "tiktok")["id"], status=tiktok, ref="sent to your TikTok inbox")
    return pid


@pytest.mark.parametrize("left", ["inbox", "scheduled", "failed"])
def test_what_is_missing_is_dropped_and_never_called_posted(yt, clock, left):  # noqa: F811
    pipeline, store, client, http, video, told = yt()
    pid = partly_out(pipeline, store, clock, tiktok=left)
    assert client.post(f"/api/posts/{pid}/finish", headers=HDR).status_code == 200
    assert one(store, pid, "tiktok")["status"] == "cancelled" and one(store, pid, "youtube")["status"] == "posted"
    assert store.get_post(pid)["status"] == "posted"
    assert not os.path.exists(os.path.join(pipeline.media_dir, f"{pid}_video.mp4"))   # finished: the space is freed
    assert pipeline.tick() == 0


def test_nothing_posted_yet_is_refused(yt, clock):  # noqa: F811
    pipeline, store, client, http, video, told = yt()
    pid = partly_out(pipeline, store, clock, youtube="scheduled")
    with pytest.raises(WorkflowError, match="Nothing of this video"):
        pipeline.finish(pid)
    assert store.get_post(pid)["status"] == "scheduled" and one(store, pid, "tiktok")["status"] == "inbox"


def test_a_copy_that_will_publish_itself_is_not_dropped(yt, clock):  # noqa: F811
    pipeline, store, client, http, video, told = yt()
    pid = partly_out(pipeline, store, clock, tiktok="posted", youtube="inbox")
    store.update_delivery(one(store, pid, "youtube")["id"], ref=f"youtube:VID123 {BOOKED_REF}")
    with pytest.raises(WorkflowError, match="publishes by itself"):
        pipeline.finish(pid)
    assert one(store, pid, "youtube")["status"] == "inbox"


def test_an_approver_may_finish():
    assert required_role("POST", "/api/posts/7/finish") == "approver"


def test_a_video_whose_platforms_have_all_posted_stops_being_called_scheduled(yt, clock):  # noqa: F811
    pipeline, store, client, http, video, told = yt()
    pid = partly_out(pipeline, store, clock, tiktok="posted", youtube="posted")
    store.update_post(pid, status="scheduled")                                   # the update that was missed
    pipeline.tick()
    assert store.get_post(pid)["status"] == "posted"
    still, _ = queued(pipeline, store, clock, platforms=BOTH)                    # one that really is still waiting is left alone
    store.update_delivery(one(store, still, "youtube")["id"], status="posted", ref="youtube:V2")
    pipeline.tick()
    assert store.get_post(still)["status"] == "scheduled"
