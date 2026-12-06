"""What every part of the workflow shares: the limits, WorkflowError and where a video post keeps its files."""
import os

from datetime import timedelta


BOOK_AHEAD = timedelta(minutes=15)        # a YouTube time at least this far off is booked on YouTube; nearer ones are just waited for
BOOKED_CHECK = timedelta(minutes=2)       # after the booked time, how long before asking YouTube whether it went public
BOOKED_ASK_EVERY = timedelta(minutes=10)
BOOKED_GIVE_UP = timedelta(hours=1)       # still not public by then: tell the owner
BUFFER_ASK_EVERY = timedelta(minutes=1)
BUFFER_GIVE_UP = timedelta(hours=2)       # Buffer still has not published it: tell the owner
WRITTEN_BY = {"ai": "AI", "local": "AI on this computer", "template": "template", "mixed": "AI and template",
              "local-mixed": "AI on this computer and template"}
MAX_AUTO_FIXES = 2
MAX_EDIT_FIXES = 2
MAX_NOTE_CHARS = 300
def video_files(media_dir, post_id):
    """Where a video post's files live. Our own names only: the uploaded file's name is never used."""
    pid = int(post_id)
    source = next((os.path.join(media_dir, f"{pid}_source.{e}") for e in ("mp4", "webm")
                   if os.path.exists(os.path.join(media_dir, f"{pid}_source.{e}"))), None)
    return {"source": source, "video": os.path.join(media_dir, f"{pid}_video.mp4"), "thumbnail": os.path.join(media_dir, f"{pid}_thumb.jpg"),
            "cover": os.path.join(media_dir, f"{pid}_cover.jpg"), "work": os.path.join(media_dir, f"{pid}_work"),
            "captions": os.path.join(media_dir, f"{pid}_captions.srt")}
class WorkflowError(Exception):
    """A request that the current state of the post does not allow (the API turns it into a 409)."""
