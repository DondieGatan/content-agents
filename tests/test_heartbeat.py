"""The timer behind Agent HQ's own work: a failing job leaves a trace and never stops the others; trouble is named; the databases take
many writers at once."""
import sqlite3
import threading
import time

from app.accounts import Accounts
from app.heartbeat import FAIL_STREAK, Heartbeat
from app.store import Store


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def beat(jobs, **kw):
    told, errs = [], []
    clock = kw.pop("clock", None) or Clock()
    return Heartbeat(jobs, clock=clock, log=told.append, err=errs.append, **kw), told, errs, clock


def boom():
    raise RuntimeError("the platform said no")


def test_a_failing_job_never_stops_the_others():
    ran = []
    hb, told, errs, _ = beat([("first", boom), ("second", lambda: ran.append(1)), ("third", lambda: ran.append(2))])
    hb.run_once()
    assert ran == [1, 2]
    assert hb.stats["first"]["fails"] == 1 and hb.stats["second"]["runs"] == 1


def test_a_failure_is_written_to_the_log_with_its_traceback():
    hb, told, errs, _ = beat([("posting", boom)])
    hb.run_once()
    assert "RuntimeError: the platform said no" in errs[0] and "Traceback" in errs[0]
    assert told == ["The posting job failed: RuntimeError: the platform said no"]


def test_a_job_that_keeps_failing_does_not_fill_the_activity_list():
    hb, told, errs, _ = beat([("posting", boom)])
    for _ in range(12):
        hb.run_once()
    assert len(errs) == 12            # every failure is in the log file
    assert len(told) == 3             # but the activity list hears the 1st, 3rd and 10th only
    assert "3 times in a row" in told[1] and "10 times in a row" in told[2]


def test_three_failures_in_a_row_is_a_problem_and_a_success_clears_it():
    state = {"bad": True}
    hb, _, _, _ = beat([("posting", lambda: boom() if state["bad"] else None)])
    for _ in range(FAIL_STREAK - 1):
        hb.run_once()
    assert hb.problems() == []
    hb.run_once()
    assert "posting job has failed 3 times in a row" in hb.problems()[0]
    state["bad"] = False
    hb.run_once()
    assert hb.problems() == [] and hb.stats["posting"]["streak"] == 0 and hb.stats["posting"]["fails"] == 3


def test_a_job_that_runs_too_long_is_named_but_not_interrupted():
    clock = Clock()
    hb, _, _, _ = beat([("posting", lambda: None)], clock=clock, slow=600)
    hb.stats["posting"]["since"] = clock() - 1500     # as if it began 25 minutes ago and is still going
    assert "running for 25 minutes" in hb.problems()[0]


def test_snapshot_says_how_each_job_went():
    clock = Clock()
    hb, _, _, _ = beat([("a", lambda: None), ("b", boom)], clock=clock)
    hb.run_once()
    clock.t += 40
    snap = hb.snapshot()
    assert snap["cycles"] == 1 and snap["last_cycle_ago"] == 40 and snap["ok"] is True and snap["alive"] is False
    a, b = snap["jobs"]
    assert (a["job"], a["runs"], a["fails"], a["ok_ago"]) == ("a", 1, 0, 40)
    assert (b["job"], b["fails"], b["ok_ago"]) == ("b", 1, None) and "RuntimeError" in b["error"]


def test_the_thread_runs_the_jobs_repeatedly_and_stops():
    ran = []
    hb = Heartbeat([("tick", lambda: ran.append(1))], interval=0.01, err=lambda t: None)
    hb.start()
    assert hb.start() is hb._thread          # starting twice does not start a second timer
    deadline = time.time() + 5
    while len(ran) < 3 and time.time() < deadline:
        time.sleep(0.01)
    hb.stop()
    assert len(ran) >= 3 and not hb.alive()
    assert any("stopped" in p for p in hb.problems())     # started once, now dead: that is named


def test_a_timer_that_never_started_is_not_reported_as_stopped():
    hb, _, _, _ = beat([("a", lambda: None)])
    assert hb.problems() == []


def test_a_timer_that_goes_quiet_is_named():
    clock = Clock()
    hb = Heartbeat([("a", lambda: None)], interval=30, clock=clock, err=lambda t: None)
    hb.start()
    deadline = time.time() + 5
    while hb.cycles < 1 and time.time() < deadline:
        time.sleep(0.01)
    hb._stop.set()   # the thread ends, so freeze it as if it were alive but not cycling
    hb.stop()
    hb._thread = type("T", (), {"is_alive": lambda self: True})()
    clock.t += 3600
    assert "has not run for 60 minutes" in hb.problems()[0]


# ---- wired into the app ----------------------------------------------------------------------------------------
def test_the_app_has_a_heartbeat_and_a_health_endpoint(client, app):
    from tests.conftest import HDR
    hq = app.extensions["hq"]
    assert hq["heartbeat"] is hq["chief"].heartbeat
    got = client.get("/api/health", headers=HDR).get_json()
    assert got["ok"] is True and {j["job"] for j in got["jobs"]} >= {"posting", "manager", "lookout", "autopilot", "learning"}
    assert "health" in client.get("/api/state", headers=HDR).get_json()


def test_chief_reports_a_job_that_keeps_failing(client, app):
    hq = app.extensions["hq"]
    hb = hq["heartbeat"]
    hb.err = lambda text: None
    hb.jobs = [("posting", boom)]
    hb.stats["posting"] = dict(hb.stats["posting"])
    for _ in range(3):
        hb.run_once()
    found = hq["chief"].inspect()
    assert any("posting job has failed 3 times" in f["text"] and f["level"] == "warn" for f in found["findings"])
    errors = [e["message"] for e in hq["store"].events(20) if e["level"] == "error"]
    assert any("posting job failed" in m for m in errors)


def test_start_ticker_starts_the_apps_heartbeat(app):
    from app import start_ticker
    hb = app.extensions["hq"]["heartbeat"]
    hb.jobs = []
    start_ticker(app, 0.01)
    assert hb.alive()
    hb.stop()


# ---- the databases ---------------------------------------------------------------------------------------------
def test_the_databases_use_write_ahead_logging(tmp_path):
    store = Store(str(tmp_path / "agents.db"))
    accounts = Accounts(str(tmp_path / "accounts.db"))
    for path in (store.path, accounts.path):
        c = sqlite3.connect(path)
        try:
            assert c.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
        finally:
            c.close()


def test_many_threads_can_write_at_once_without_database_is_locked(tmp_path):
    store = Store(str(tmp_path / "agents.db"))
    errors = []

    def work(n):
        try:
            for i in range(40):
                store.log("chief", None, f"{n}-{i}")
        except Exception as exc:     # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=work, args=(n,)) for n in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == []
    assert len(store.events(1000)) == 320


def test_a_reader_is_not_blocked_by_a_writer_in_the_middle_of_a_write(tmp_path):
    store = Store(str(tmp_path / "agents.db"))
    store.log("chief", None, "before")
    writer = sqlite3.connect(store.path)
    writer.execute("BEGIN IMMEDIATE")
    writer.execute("INSERT INTO events (ts, agent, message) VALUES ('2026-01-01T00:00:00Z', 'chief', 'half done')")
    try:
        started = time.time()
        seen = [e["message"] for e in store.events(10)]     # with the old journal this waited for the writer to finish
        assert time.time() - started < 2
        assert seen == ["before"]
    finally:
        writer.rollback()
        writer.close()


# ---- failures that must not stop the work still leave a trace ----------------------------------------------------
def test_trace_note_writes_the_traceback_to_the_log(capsys):
    from app import trace
    try:
        raise ValueError("no way")
    except ValueError:
        trace.note("somewhere")
    err = capsys.readouterr().err
    assert "[somewhere] failed, carrying on" in err and "ValueError: no way" in err


def test_a_delivery_hook_that_breaks_is_logged_and_does_not_stop_posting(app, capsys):
    pipe = app.extensions["hq"]["pipeline"]

    def broken(*a):
        raise RuntimeError("whatsapp is down")

    pipe.delivery_hooks.append(broken)
    pipe._told({"id": 1, "title": "x"}, "youtube", "posted")      # must not raise
    assert "[delivery hook] failed" in capsys.readouterr().err


# ---- keys never reach the log (CLAUDE.md rule 7) ------------------------------------------------------------------
def test_scrub_removes_keys_and_tokens():
    from app.trace import scrub
    gemini = "AIza" + "x" * 35
    cases = [f"POST failed key={gemini}", f"Authorization: Bearer abcdefgh12345678", 'headers={"x-goog-api-key": "' + gemini + '"}',
             "access_token=ya29.a0AfH6SMBabcdefghijklmnop", "client_secret: s3cr3t-value-123456", "password=hunter2hunter2",
             "token " + "A1b2C3d4" * 6]
    for text in cases:
        out = scrub(text)
        assert "***" in out, text
        for secret in (gemini, "abcdefgh12345678", "ya29.a0AfH6SMBabcdefghijklmnop", "s3cr3t-value-123456", "hunter2hunter2", "A1b2C3d4" * 6):
            assert secret not in out, (text, out)


def test_scrub_leaves_ordinary_text_alone():
    from app.trace import scrub
    for text in ("The posting job failed: RuntimeError: the platform said no", "HTTP 403 PERMISSION_DENIED quota exceeded", "post #42 to YouTube"):
        assert scrub(text) == text


def test_a_job_that_fails_with_a_key_in_its_message_does_not_leak_it():
    gemini = "AIza" + "y" * 35
    errs, told = [], []
    hb = Heartbeat([("team_room", lambda: (_ for _ in ()).throw(RuntimeError(f"bad request ?key={gemini}")))],
                   err=lambda t: errs.append(t), log=told.append)
    hb.run_once()
    assert gemini not in " ".join(told) and gemini not in hb.snapshot()["jobs"][0]["error"]


# ---- keeping the computer awake, and telling the owner a late upload ---------------------------------------------------
def awake_of(app, calls):
    from app.awake import Awake
    hq = app.extensions["hq"]
    return Awake(hq["store"], hq["pipeline"], hq["pipeline"].clock, call=calls.append)


def test_awake_is_off_when_nothing_is_due(app):
    calls = []
    a = awake_of(app, calls)
    assert a.keep() is False and a.reason() == ""
    assert calls == [0x80000000]          # ES_CONTINUOUS alone: the computer may sleep


def test_awake_holds_while_a_video_is_being_made_and_says_so_once(app):
    from app.awake import ES_CONTINUOUS, ES_SYSTEM_REQUIRED
    store = app.extensions["hq"]["store"]
    calls = []
    a = awake_of(app, calls)
    pid = store.create_post("x", "y", kind="video")
    store.update_post(pid, status="editing")
    assert a.keep() is True and a.keep() is True
    assert calls[-1] == ES_CONTINUOUS | ES_SYSTEM_REQUIRED
    assert [e["message"] for e in store.events(10) if "awake" in e["message"]] == ["Keeping this computer awake: a video is being made."]
    store.update_post(pid, status="rejected")
    assert a.keep() is False
    assert any("may sleep again" in e["message"] for e in store.events(10))


def test_awake_holds_for_an_upload_due_within_two_hours_only(app, clock):
    from datetime import timedelta
    from app.store import iso
    store = app.extensions["hq"]["store"]
    pid = store.create_post("x", "y", kind="video", platforms=["tiktok"])
    store.update_post(pid, status="scheduled")
    with store._conn() as c:
        c.execute("INSERT INTO deliveries (post_id, platform, status, scheduled_at, updated_at) VALUES (?, 'tiktok', 'scheduled', ?, ?)",
                  (pid, iso(clock.now + timedelta(hours=5)), iso(clock.now)))
    calls = []
    a = awake_of(app, calls)
    assert a.keep() is False                       # five hours away: the computer may sleep meanwhile
    clock.now += timedelta(hours=3, minutes=30)
    assert a.keep() is True and f"#{pid}" in a.why


def test_the_heartbeat_runs_the_awake_job(app):
    assert "awake" in [name for name, _ in app.extensions["hq"]["heartbeat"].jobs]


def test_a_late_upload_is_told_once(app, clock):
    from datetime import timedelta
    from app.store import iso
    hq = app.extensions["hq"]
    store, chief = hq["store"], hq["chief"]
    pid = store.create_post("x", "y", kind="video", platforms=["tiktok"])
    store.update_post(pid, status="scheduled")
    with store._conn() as c:
        c.execute("INSERT INTO deliveries (post_id, platform, status, scheduled_at, updated_at) VALUES (?, 'tiktok', 'scheduled', ?, ?)",
                  (pid, iso(clock.now - timedelta(minutes=25)), iso(clock.now)))
    told = []
    chief.hooks[:] = [told.append]
    chief.inspect()
    chief.inspect()
    assert len(told) == 1 and "25 minutes late" in told[0][0]["text"]


def test_a_broken_late_hook_never_stops_the_manager(app, clock, capsys):
    from datetime import timedelta
    from app.store import iso
    hq = app.extensions["hq"]
    store = hq["store"]
    pid = store.create_post("x", "y", kind="video", platforms=["tiktok"])
    store.update_post(pid, status="scheduled")
    with store._conn() as c:
        c.execute("INSERT INTO deliveries (post_id, platform, status, scheduled_at, updated_at) VALUES (?, 'tiktok', 'scheduled', ?, ?)",
                  (pid, iso(clock.now - timedelta(minutes=30)), iso(clock.now)))

    def broken(late):
        raise RuntimeError("no whatsapp")

    hq["chief"].hooks[:] = [broken]
    assert hq["chief"].inspect()["findings"]
    assert "[chief late hook] failed" in capsys.readouterr().err
