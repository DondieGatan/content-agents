"""The owner's time zone: posting slots like "17:00" are wall-clock times in it, and the dashboard shows dates in it.

Only zones that never change their clocks are listed, so a fixed offset is exact all year and nothing depends on a time zone
database being installed (Windows Python has none by default)."""
from datetime import timedelta, timezone

ZONES = {   # IANA name -> (what the owner sees, minutes ahead of UTC)
    "Asia/Dubai": ("UAE: Dubai, Sharjah, Abu Dhabi (UTC+4)", 240),
    "Asia/Muscat": ("Oman: Muscat (UTC+4)", 240),
    "Asia/Riyadh": ("Saudi Arabia, Kuwait, Qatar, Bahrain (UTC+3)", 180),
    "Asia/Karachi": ("Pakistan: Karachi (UTC+5)", 300),
    "Asia/Kolkata": ("India: Mumbai, Delhi (UTC+5:30)", 330),
    "Asia/Dhaka": ("Bangladesh: Dhaka (UTC+6)", 360),
    "Asia/Bangkok": ("Thailand, Vietnam, Jakarta (UTC+7)", 420),
    "Asia/Manila": ("Philippines: Manila (UTC+8)", 480),
    "Asia/Singapore": ("Singapore, Kuala Lumpur (UTC+8)", 480),
    "Asia/Tokyo": ("Japan, South Korea (UTC+9)", 540),
    "Africa/Nairobi": ("Kenya: Nairobi (UTC+3)", 180),
    "UTC": ("UTC (UTC+0)", 0),
}
DEFAULT = "Asia/Manila"


def check(name: str) -> str:
    if name not in ZONES:
        raise ValueError("Pick one of the listed time zones.")
    return name


def zone(name: str):
    name = name if name in ZONES else DEFAULT
    return timezone(timedelta(minutes=ZONES[name][1]), name)


def short_label(name: str) -> str:
    """'UAE: Dubai, Sharjah, Abu Dhabi (UTC+4)' -> 'UAE'; 'Philippines: Manila (UTC+8)' -> 'Manila'."""
    label = ZONES.get(name, ZONES[DEFAULT])[0]
    head = label.split(":")[0] if ":" in label else label.split(" (")[0]
    return {"Philippines": "Manila", "Oman": "Muscat", "Pakistan": "Karachi", "Bangladesh": "Dhaka", "Kenya": "Nairobi"}.get(head, head)


def listing():
    return [{"name": n, "label": l, "offset": m} for n, (l, m) in ZONES.items()]
