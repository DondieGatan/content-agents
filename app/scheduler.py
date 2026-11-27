"""Clock: the scheduling agent. A pure function that picks the next free posting slot, so it is easy to test.
Slots are wall-clock times in the owner's time zone (app/timezones.py; Manila unless they chose another), at most `daily_cap`
posts per day."""
from datetime import datetime, timedelta, timezone

MANILA = timezone(timedelta(hours=8))
MIN_LEAD = timedelta(minutes=10)


def next_slot(now: datetime, taken, slots, daily_cap: int = 3, min_lead: timedelta = MIN_LEAD, horizon_days: int = 60, tz=MANILA):
    """The earliest slot that is at least `min_lead` after `now`, not already taken, on a day under the cap. Returns UTC."""
    taken_utc = {t.astimezone(timezone.utc) for t in taken}
    per_day = {}
    for t in taken_utc:
        key = t.astimezone(tz).date()
        per_day[key] = per_day.get(key, 0) + 1

    parsed = sorted({tuple(int(x) for x in s.split(":")) for s in slots})
    if not parsed:
        raise ValueError("no posting slots configured")
    earliest = now.astimezone(timezone.utc) + min_lead
    day0 = now.astimezone(tz).date()
    for offset in range(horizon_days + 1):
        day = day0 + timedelta(days=offset)
        if per_day.get(day, 0) >= daily_cap:
            continue
        for hour, minute in parsed:
            slot = datetime(day.year, day.month, day.day, hour, minute, tzinfo=tz).astimezone(timezone.utc)
            if slot >= earliest and slot not in taken_utc:
                return slot
    raise RuntimeError("no free posting slot in the next %d days" % horizon_days)
