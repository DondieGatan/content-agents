"""Uptime: a dead man's switch (visit an outside address only while healthy) and /healthz."""
import requests

from app.uptime import Uptime, valid
from tests.test_hub import Browser, make_hub


class Http:
    def __init__(self, answer=200, boom=None):
        self.calls, self.answer, self.boom = [], answer, boom

    def get(self, url, timeout=None):
        self.calls.append(url)
        if self.boom:
            raise self.boom
        return type("R", (), {"status_code": self.answer})()


class Clock:
    now = 1_000_000.0

    def __call__(self):
        return self.now


def test_it_visits_the_address_only_while_healthy_and_only_an_https_one():
    http, wrong = Http(), []
    up = Uptime("https://hc-ping.com/abc-123", lambda: wrong, http=http, clock=Clock())
    assert up.ping() is True and http.calls == ["https://hc-ping.com/abc-123"] and up.status()["recent"] is True
    wrong.append("The posting job has failed 3 times in a row")
    assert up.ping() is False and len(http.calls) == 1 and up.status()["skipped"] == 1       # silence is the alarm
    assert not valid("http://hc-ping.com/abc") and not valid("") and not valid("https://a b.com")
    off = Uptime("http://insecure.example/abc", lambda: [], http=http)
    assert off.configured() is False and off.ping() is False and len(http.calls) == 1


def test_a_failing_visit_or_a_failing_check_never_raises_and_is_remembered():
    up = Uptime("https://hc-ping.com/abc", lambda: [], http=Http(boom=requests.ConnectionError("no internet")), clock=Clock())
    assert up.ping() is False and up.status()["error"] == "ConnectionError" and up.status()["last_ok"] == ""
    up2 = Uptime("https://hc-ping.com/abc", lambda: [], http=Http(answer=500), clock=Clock())
    assert up2.ping() is False and "500" in up2.status()["error"]
    broken = Uptime("https://hc-ping.com/abc", lambda: 1 / 0, http=Http(), clock=Clock())
    assert broken.ping() is False                                                             # a failed health check is not "healthy"


def test_the_recent_flag_goes_false_when_visits_stop():
    clock = Clock()
    up = Uptime("https://hc-ping.com/abc", lambda: [], http=Http(), clock=clock)
    up.ping()
    assert up.status()["recent"] is True
    clock.now += 5 * 300
    assert up.status()["recent"] is False


def test_healthz_says_ok_or_problem_and_nothing_else_even_through_the_tunnel(tmp_path, clock):
    hub = make_hub(tmp_path, clock, UPTIME_HTTP=Http())
    r = Browser(hub).get("/healthz")
    assert r.status_code == 200 and r.get_data(as_text=True) == "ok"
    from werkzeug.test import Client
    tunnel = Client(hub).get("/healthz", headers={"Host": "calm-bird.ngrok-free.app", "X-Forwarded-For": "8.8.8.8"})
    assert tunnel.status_code in (200, 404)                                                  # 404 only if the host is not known: never data
    hub.apps["main"].extensions["hq"]["heartbeat"].stats["posting"]["streak"] = 5
    bad = Browser(hub).get("/healthz")
    assert bad.status_code == 503 and bad.get_data(as_text=True) == "problem"
    assert "posting" not in bad.get_data(as_text=True)


def test_the_setup_checklist_shows_the_alert_step_until_pings_arrive(tmp_path, clock):
    http = Http()
    hub = make_hub(tmp_path, clock, HEARTBEAT_URL="https://hc-ping.com/abc-123", UPTIME_HTTP=http)
    hq = hub.apps["main"].extensions["hq"]
    from app import onboarding
    step = [s for s in onboarding.steps(hq, hub.accounts, "main") if s["id"] == "alert"][0]
    assert step["done"] is False and "healthchecks.io" in step["hint"]
    hub.uptime.ping()
    step = [s for s in onboarding.steps(hq, hub.accounts, "main") if s["id"] == "alert"][0]
    assert step["done"] is True
