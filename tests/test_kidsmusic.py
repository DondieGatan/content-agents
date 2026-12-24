import io
import wave

from app import kidsmusic, music
from app.store import Store


def test_each_tune_is_a_real_playable_wav_that_is_not_silent(tmp_path):
    for key in kidsmusic.SONGS:
        data = kidsmusic.render(key, rounds=1)
        assert music.sniff_audio(data) == "wav"
        with wave.open(io.BytesIO(data)) as w:
            seconds = w.getnframes() / w.getframerate()
            frames = w.readframes(w.getnframes())
        assert 10 < seconds < 90
        assert max(abs(int.from_bytes(frames[i:i + 2], "little", signed=True)) for i in range(0, len(frames), 2000)) > 2000


def test_the_tracks_are_put_on_the_shelf_once_with_a_known_mood(tmp_path):
    library = music.Library(Store(str(tmp_path / "s.db")), str(tmp_path / "music"))
    first = kidsmusic.seed(library)
    assert len(first) == 3 and kidsmusic.seed(library) == []
    assert {t["name"] for t in library.tracks()} == set(first)
    assert all(t["mood"] in music.MOODS and library.path(t["id"]) for t in library.tracks())
