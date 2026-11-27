from datetime import datetime, timedelta, timezone

from app.scheduler import MANILA, next_slot

SLOTS = ["12:00", "18:30", "20:00"]


def manila(y, mo, d, h, mi=0):
    return datetime(y, mo, d, h, mi, tzinfo=MANILA)


def test_picks_the_next_slot_today():
    assert next_slot(manila(2026, 11, 23, 9), [], SLOTS) == manila(2026, 11, 23, 12).astimezone(timezone.utc)


def test_needs_a_ten_minute_lead_so_a_slot_a_minute_away_is_skipped():
    assert next_slot(manila(2026, 11, 23, 11, 55), [], SLOTS) == manila(2026, 11, 23, 18, 30).astimezone(timezone.utc)


def test_rolls_to_tomorrow_after_the_last_slot():
    assert next_slot(manila(2026, 11, 23, 21), [], SLOTS) == manila(2026, 11, 24, 12).astimezone(timezone.utc)


def test_skips_taken_slots():
    taken = [manila(2026, 11, 23, 12), manila(2026, 11, 23, 18, 30)]
    assert next_slot(manila(2026, 11, 23, 9), taken, SLOTS) == manila(2026, 11, 23, 20).astimezone(timezone.utc)


def test_the_daily_cap_moves_the_post_to_the_next_day():
    taken = [manila(2026, 11, 23, 12), manila(2026, 11, 23, 18, 30)]
    assert next_slot(manila(2026, 11, 23, 9), taken, SLOTS, daily_cap=2) == manila(2026, 11, 24, 12).astimezone(timezone.utc)


def test_works_across_the_utc_date_line():
    # 07:00 UTC is already 15:00 the same day in Manila; a 00:30 Manila slot belongs to the next Manila day
    now = datetime(2026, 11, 23, 16, 30, tzinfo=timezone.utc)  # 00:30 on the 24th in Manila
    slot = next_slot(now, [], ["12:00"])
    assert slot == manila(2026, 11, 24, 12).astimezone(timezone.utc)


def test_no_slots_is_an_error():
    import pytest
    with pytest.raises(ValueError):
        next_slot(datetime.now(timezone.utc), [], [])
