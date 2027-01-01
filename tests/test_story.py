"""Storyteller: the series file, the checks on it, and the pieces that need no Blender, no voice and no network."""
import json
import os
import shutil

import pytest

from app import story

REAL = os.path.join(story.STORIES, "best_friend")


def make_series(tmp_path, parts, scenes=None):
    folder = tmp_path / "tale"
    folder.mkdir()
    (folder / "series.json").write_text(json.dumps({"series": "tale", "voice": "am_adam", "parts": parts}), encoding="utf-8")
    for name, body in (scenes or {}).items():
        (folder / name).write_text(body, encoding="utf-8")
    return story.Series(str(folder))


def part(n=1, shots=("a", "b"), **extra):
    p = {"part": n, "title": f"Part {n}", "scene": f"part{n}.py", "impacts": [], "brief": "b",
         "shots": [{"shot": s, "text": f"words of {s}"} for s in shots],
         "posting": {"youtube": {"title": "t", "description": "d"}, "tiktok": {"caption": "c"}}}
    p.update(extra)
    return p


SCENE = 'SHOTS = {"a": a, "b": b}\n'


def test_the_real_best_friend_series_is_ready_to_build():
    series = story.Series(REAL)
    numbers = [p["part"] for p in series.parts]
    assert len(numbers) >= 6 and numbers == list(range(1, len(numbers) + 1))      # new parts may be added (also from WhatsApp)
    assert series.problems() == []
    assert series.next_number() == len(numbers) + 1


def test_every_real_part_ends_on_a_cliffhanger():
    series = story.Series(REAL)
    assert all(series.ends_on_cliffhanger(p["part"]) for p in series.parts)


def test_the_real_scenes_are_in_the_repo_not_in_data():
    for p in story.Series(REAL).parts:
        assert os.path.exists(os.path.join(REAL, f"part{p['part']}.py"))
    assert os.path.exists(os.path.join(REAL, "night.py"))
    for name in ("base.py", "toys.py", "avatar.py"):
        assert os.path.exists(os.path.join(story.ROOT, "app", "blender", "story", name))
    for folder, _, files in os.walk(os.path.join(story.ROOT, "stories")):
        for f in files:
            if f.endswith(".py"):
                assert "previews" not in open(os.path.join(folder, f), encoding="utf-8").read(), f


def test_scene_shots_reads_the_shots_without_running_blender(tmp_path):
    p = tmp_path / "s.py"
    p.write_text('x = 1\nSHOTS = {"one": one, "two": two}\nrun()\n', encoding="utf-8")
    assert story.scene_shots(str(p)) == ["one", "two"]
    p.write_text("x = 1\n", encoding="utf-8")
    with pytest.raises(story.StoryError):
        story.scene_shots(str(p))


def test_a_good_series_has_no_problems(tmp_path):
    assert make_series(tmp_path, [part()], {"part1.py": SCENE}).problems() == []


def test_problems_say_what_is_wrong(tmp_path):
    s = make_series(tmp_path, [part(1, shots=("a", "a", "z"), impacts=["nope"], title="")], {"part1.py": 'SHOTS = {"a": a, "extra": e}\n'})
    text = " | ".join(s.problems())
    assert "names a shot twice" in text
    assert "no title" in text
    assert "shot 'z' is not drawn" in text
    assert "draws 'extra' but the story never uses it" in text
    assert "impact 'nope'" in text


def test_a_missing_scene_empty_words_and_missing_posting_text_are_caught(tmp_path):
    p = part(2)
    p["shots"][0]["text"] = "  "
    p["posting"] = {}
    s = make_series(tmp_path, [p])
    text = " | ".join(s.problems(2))
    assert "scene file part2.py is missing" in text
    assert "no words" in text
    assert "no YouTube and TikTok text" in text


def test_arabic_lines_must_match_the_sentences_and_pair_up_with_them(tmp_path):
    ok = part(shots=("a",))
    ok["shots"][0].update(text="One. Two!", text_ar=["واحد.", "اثنان!"])
    series = make_series(tmp_path, [ok], {"part1.py": 'SHOTS = {"a": a}\n'})
    assert series.problems() == []
    assert story.arabic_lines(series.part(1)) == {"One.": "واحد.", "Two!": "اثنان!"}
    ok["shots"][0]["text_ar"] = ["واحد."]
    (tmp_path / "tale" / "series.json").write_text(json.dumps({"series": "tale", "voice": "am_adam", "parts": [ok]}, ensure_ascii=False), encoding="utf-8")
    assert any("text_ar" in x for x in story.Series(str(tmp_path / "tale")).problems())


def test_without_the_arabic_packages_captions_are_still_made():
    assert story.arabic_shaper() is None or callable(story.arabic_shaper()[0])
    with story.story_look({"One.": "واحد."}):
        pass


def test_part_lookup_and_numbering(tmp_path):
    s = make_series(tmp_path, [part(1), part(2)], {})
    assert s.part(2)["title"] == "Part 2"
    assert s.next_number() == 3
    with pytest.raises(story.StoryError):
        s.part(9)


def test_missing_series_file_is_a_clear_error(tmp_path):
    with pytest.raises(story.StoryError):
        story.Series(str(tmp_path))


def test_cliffhanger_needs_the_follow_invitation(tmp_path):
    p = part(1)
    p["shots"][-1]["text"] = "And that was all."
    q = part(2)
    q["shots"][-1]["text"] = "Follow for part three."
    s = make_series(tmp_path, [p, q])
    assert not s.ends_on_cliffhanger(1)
    assert s.ends_on_cliffhanger(2)


def test_recap_tells_what_happened_so_far(tmp_path):
    s = make_series(tmp_path, [part(1), part(2)])
    assert "Part 1 (Part 1): words of a words of b" in s.recap(1)
    assert "Part 2" not in s.recap(1)
    assert "Part 2" in s.recap()


def test_still_frames_stay_inside_the_shot():
    assert story.still_frames(100) == [15, 45, 72, 95]
    assert story.still_frames(2) == [1, 1, 1, 1]
    assert all(1 <= f <= 10 for f in story.still_frames(10))


def test_shot_job_only_asks_for_stills_when_given_them():
    job = story.shot_job("a", 90, "out", [0.2], ["hi"], [0.0] * 90)
    assert "only_frames" not in job and job["frames"] == 90
    assert story.shot_job("a", 90, "out", [], [], [], [1, 5])["only_frames"] == [1, 5]


def test_story_look_puts_montages_own_look_back():
    from app import montage
    before = montage.text_layer, montage.title_layer
    with story.story_look():
        assert (montage.text_layer, montage.title_layer) != before
        assert montage.text_layer("Hello there").size == (montage.W, montage.H)
    assert (montage.text_layer, montage.title_layer) == before


def test_story_look_restores_even_when_the_build_fails():
    from app import montage
    before = montage.text_layer
    with pytest.raises(RuntimeError):
        with story.story_look():
            raise RuntimeError("boom")
    assert montage.text_layer is before


def test_submit_needs_the_video_first(tmp_path):
    s = make_series(tmp_path, [part()], {"part1.py": SCENE})
    tell = story.Storyteller(s, 1, data_dir=str(tmp_path / "data"))
    with pytest.raises(story.StoryError, match="not made yet"):
        tell.submit(object(), object())


class FakeStore:
    def __init__(self, titles=()):
        self.titles = titles
        self.post = {"status": "ready_for_approval", "seo": {"x": 1}}

    def posts_in(self, statuses):
        return [{"title": t} for t in self.titles]

    def get_post(self, pid):
        return self.post


class FakePipeline:
    def __init__(self):
        self.calls = []

    def submit_video(self, title, brief, data, platforms, options):
        self.calls.append(("submit", title, brief, data, platforms, options))
        return 7

    def edit_seo(self, pid, text):
        self.calls.append(("seo", pid, text))

    def approve(self, *a):
        raise AssertionError("the Storyteller never approves")


def test_submit_adds_a_post_that_waits_for_the_owner(tmp_path):
    s = make_series(tmp_path, [part()], {"part1.py": SCENE})
    tell = story.Storyteller(s, 1, data_dir=str(tmp_path / "data"))
    os.makedirs(tell.out)
    with open(tell.video_path, "wb") as f:
        f.write(b"video")
    pipe = FakePipeline()
    assert tell.submit(pipe, FakeStore()) == 7
    kind, title, brief, data, platforms, options = pipe.calls[0]
    assert (title, data, platforms) == ("Part 1", b"video", ["tiktok", "youtube"])
    assert options["max_seconds"] == 180
    assert pipe.calls[1] == ("seo", 7, s.part(1)["posting"])


def test_submit_never_adds_the_same_part_twice(tmp_path):
    s = make_series(tmp_path, [part()], {"part1.py": SCENE})
    tell = story.Storyteller(s, 1, data_dir=str(tmp_path / "data"))
    os.makedirs(tell.out)
    open(tell.video_path, "wb").close()
    pipe = FakePipeline()
    with pytest.raises(story.StoryError, match="already in Agent HQ"):
        tell.submit(pipe, FakeStore(titles=["Part 1"]))
    assert pipe.calls == []


def test_speak_refuses_a_series_with_problems(tmp_path):
    s = make_series(tmp_path, [part(shots=("a", "z"))], {"part1.py": SCENE})
    with pytest.raises(story.StoryError, match="shot 'z'"):
        story.Storyteller(s, 1, data_dir=str(tmp_path / "data")).speak()


def test_check_command_reports_ready(capsys):
    assert story.main(["best_friend", "4", "check"]) == 0
    assert capsys.readouterr().out.strip() == "ready"


def test_new_part_scaffold_writes_the_entry_and_a_scene_check_can_read(tmp_path):
    s = make_series(tmp_path, [part(1)], {"part1.py": SCENE})
    path = story.scaffold(s, 2, ["freeze", "call"], title="PART 2: Test")
    again = story.Series(s.folder)
    assert os.path.basename(path) == "part2.py" and [p["part"] for p in again.parts] == [1, 2]
    assert story.scene_shots(path) == ["freeze", "call"]
    compile(open(path, encoding="utf-8").read(), path, "exec")
    text = " | ".join(again.problems(2))
    assert "no words" in text and "no YouTube and TikTok text" in text      # what is left to write is listed, nothing passes by accident


def test_scaffold_refuses_bad_names_repeats_and_overwrites(tmp_path):
    s = make_series(tmp_path, [part(1)], {"part1.py": SCENE})
    for bad in (["not a name"], ["class"], ["a", "a"], []):
        with pytest.raises(story.StoryError):
            story.scaffold(s, 2, bad)
    with pytest.raises(story.StoryError, match="already in series.json"):
        story.scaffold(s, 1, ["x"])
    (tmp_path / "tale" / "part3.py").write_text("keep me", encoding="utf-8")
    with pytest.raises(story.StoryError, match="already exists"):
        story.scaffold(s, 3, ["x"])
    assert (tmp_path / "tale" / "part3.py").read_text(encoding="utf-8") == "keep me"


def test_a_new_part_over_about_a_minute_is_sent_back_to_be_cut(tmp_path):
    long_words = " ".join(["word"] * (story.MAX_WORDS + 1))
    s = make_series(tmp_path, [part(shots=("a", "b"))], {"part1.py": SCENE})
    s.part(1)["shots"] = [{"shot": "a", "text": long_words}, {"shot": "b", "text": "Follow for part 2."}]
    assert s.problems(1) == []                                           # the file itself is fine
    said = " ".join(s.too_long(1))
    assert "too long" in said and str(story.MAX_WORDS) in said
    s.part(1)["shots"][0]["text"] = "a short one"
    assert s.too_long(1) == []


def test_the_prompts_ask_for_about_a_minute_and_fresh_titles():
    from app import story_desk
    for ask in (story_desk.CONTINUE_ASK, story_desk.NEW_ASK):
        assert "185 words" in ask and "52 to 62 seconds" in ask
    assert "must NOT repeat" in story_desk.CONTINUE_ASK
