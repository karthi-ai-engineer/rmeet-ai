"""
Microsoft Graph times -> Python times.

  zone("Pacific Standard Time")        a time zone from a Windows or IANA name (None if unknown)
  graph_time({"dateTime": ..., "timeZone": ...})   an aware UTC time

Graph answers in UTC unless asked otherwise, but calendars and working hours may carry Windows zone names
("Tokyo Standard Time"). Only the common ones are mapped; an unknown name gives None and the caller falls back.
"""

from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

WINDOWS_ZONES = {
    "UTC": "UTC", "Coordinated Universal Time": "UTC", "tzone://Microsoft/Utc": "UTC",
    "Tokyo Standard Time": "Asia/Tokyo", "Korea Standard Time": "Asia/Seoul",
    "China Standard Time": "Asia/Shanghai", "Taipei Standard Time": "Asia/Taipei",
    "Singapore Standard Time": "Asia/Singapore", "SE Asia Standard Time": "Asia/Bangkok",
    "India Standard Time": "Asia/Kolkata", "Sri Lanka Standard Time": "Asia/Colombo",
    "Bangladesh Standard Time": "Asia/Dhaka", "Pakistan Standard Time": "Asia/Karachi",
    "Arabian Standard Time": "Asia/Dubai", "Israel Standard Time": "Asia/Jerusalem",
    "Turkey Standard Time": "Europe/Istanbul", "Russian Standard Time": "Europe/Moscow",
    "GMT Standard Time": "Europe/London", "Greenwich Standard Time": "Atlantic/Reykjavik",
    "W. Europe Standard Time": "Europe/Berlin", "Romance Standard Time": "Europe/Paris",
    "Central Europe Standard Time": "Europe/Budapest", "Central European Standard Time": "Europe/Warsaw",
    "E. Europe Standard Time": "Europe/Chisinau", "FLE Standard Time": "Europe/Kyiv",
    "GTB Standard Time": "Europe/Bucharest", "South Africa Standard Time": "Africa/Johannesburg",
    "Eastern Standard Time": "America/New_York", "Central Standard Time": "America/Chicago",
    "Mountain Standard Time": "America/Denver", "US Mountain Standard Time": "America/Phoenix",
    "Pacific Standard Time": "America/Los_Angeles", "Alaskan Standard Time": "America/Anchorage",
    "Hawaiian Standard Time": "Pacific/Honolulu", "Atlantic Standard Time": "America/Halifax",
    "E. South America Standard Time": "America/Sao_Paulo",
    "AUS Eastern Standard Time": "Australia/Sydney", "E. Australia Standard Time": "Australia/Brisbane",
    "Cen. Australia Standard Time": "Australia/Adelaide", "W. Australia Standard Time": "Australia/Perth",
    "New Zealand Standard Time": "Pacific/Auckland",
}


def zone(name: str | None):
    """A ZoneInfo for a Windows or IANA zone name; None when it can't be read."""
    if not name or not isinstance(name, str):
        return None
    name = name.strip()
    try:
        return ZoneInfo(WINDOWS_ZONES.get(name, name))
    except (ValueError, KeyError, OSError):
        return None


def graph_time(d: dict, default_zone=timezone.utc) -> datetime:
    """A Graph dateTimeTimeZone ({"dateTime": "2026-12-03T01:00:00.0000000", "timeZone": "UTC"}) as aware UTC.
    A missing or unknown zone means `default_zone` (Graph's own default is UTC)."""
    local = datetime.fromisoformat(d["dateTime"].replace("Z", "+00:00"))
    if local.tzinfo is None:
        local = local.replace(tzinfo=zone(d.get("timeZone")) or default_zone)
    return local.astimezone(timezone.utc)
