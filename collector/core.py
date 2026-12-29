"""Pure event normalisation and location rules for the London Sports Calendar."""
from __future__ import annotations
import hashlib
import math
import re
import unicodedata
from datetime import date, datetime, timedelta
from difflib import SequenceMatcher
from zoneinfo import ZoneInfo

CENTRE_LAT = 51.5074
CENTRE_LON = -0.1278
RADIUS_MILES = 15.0
SPORTS = ("Football", "Rugby Union", "Cricket", "Tennis", "Athletics", "Darts", "Cycling")
LONDON = ZoneInfo("Europe/London")


def distance_miles(lat, lon, lat2=CENTRE_LAT, lon2=CENTRE_LON):
    a, b, c, d = map(math.radians, (float(lat), float(lon), float(lat2), float(lon2)))
    return 3958.7613 * 2 * math.asin(math.sqrt(math.sin((c-a)/2)**2 + math.cos(a)*math.cos(c)*math.sin((d-b)/2)**2))


def tidy(text):
    text = unicodedata.normalize("NFKD", str(text or ""))
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = text.lower().replace("&", "and")
    text = re.sub(r"\ba\.?f\.?c\.?|\bf\.?c\.?", " ", text)
    text = re.sub(r"\b(fc|afc|football club|the)\b", " ", text)
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def venue_index(venues):
    result = {}
    for v in venues:
        for name in v.get("teams", []):
            result[tidy(name)] = v
    return result


def home_venue(name, index):
    key = tidy(name)
    if key in index:
        return index[key]
    return None  # Never infer a venue from a fuzzy team-name match.


def sport_from_text(text, genre=""):
    combined = (str(text or "") + " " + str(genre or "")).lower()
    if "rugby league" in combined:
        return None
    checks = [
        ("Rugby Union", ("rugby union", "rugby", "six nations", "premiership rugby", "saracens", "harlequins")),
        ("Cricket", ("cricket", "t20", "the hundred", "test match", "odi")),
        ("Tennis", ("tennis", "wimbledon", "davis cup", "billie jean king", "atp tour", "wta tour")),
        ("Darts", ("darts", "pdc world", "premier league darts")),
        ("Cycling", ("cycling", "velodrome", "velodrom", "track championships", "tour de france")),
        ("Athletics", ("athletics", "marathon", "diamond league", "track and field", "great north run")),
        ("Football", ("football", "soccer", "fa cup", "premier league", "championship", "league one", "league two", "national league")),
    ]
    for sport, keywords in checks:
        if any(word in combined for word in keywords):
            return sport
    return None


EXCLUDE_TITLE = ("stadium tour", "museum", "hospitality package", "vip package", "parking only", "meet and greet", "training session", "watch party", "fan zone", "exhibition only")


def eligible_title(title):
    t = str(title or "").casefold()
    return bool(t) and not any(term in t for term in EXCLUDE_TITLE)


def build_event(*, sport, title, date_str, venue, source, source_url, start_time=None,
                competition="", status="scheduled", confidence="listed", source_id="", verified_at=None, **other):
    if sport not in SPORTS or not venue or not eligible_title(title):
        return None
    try:
        when = date.fromisoformat(str(date_str)[:10])
        dist = distance_miles(venue["lat"], venue["lon"])
    except (ValueError, KeyError, TypeError):
        return None
    if dist > RADIUS_MILES + 1e-8:
        return None
    if start_time and not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", str(start_time)[:5]):
        start_time = None
    start_time = str(start_time)[:5] if start_time else None
    raw_key = "|".join([source, str(source_id) or title, str(when), str(venue.get("id"))])
    return {
        "id": hashlib.sha1(raw_key.encode()).hexdigest()[:16],
        "sport": sport,
        "title": str(title).strip(),
        "date": when.isoformat(),
        "time": start_time,
        "competition": str(competition or "").strip(),
        "venue_id": venue.get("id", "custom"),
        "venue": venue["name"],
        "lat": float(venue["lat"]), "lon": float(venue["lon"]),
        "distance_miles": round(dist, 1),
        "status": status if status in ("scheduled", "time_tbc", "postponed", "cancelled") else "scheduled",
        "source": source, "source_url": source_url if str(source_url).startswith("https://") else "",
        "confidence": confidence if confidence in ("official", "listed", "provisional") else "listed",
        "verified_at": verified_at,
        "source_id": str(source_id or ""),
    }


def match_signature(title):
    title = re.sub(r"(?i)\b(vs?\.?|versus)\b", " v ", str(title or ""))
    title = re.sub(r"(?i)\b(fc|afc)\b", "", title)
    return tidy(title)


def are_duplicates(a, b):
    if (a["date"], a["sport"], a["venue_id"]) != (b["date"], b["sport"], b["venue_id"]):
        return False
    sa, sb = match_signature(a["title"]), match_signature(b["title"])
    if sa == sb:
        return True
    # Avoid merging distinct tournament sessions or separate matches at one venue.
    if a.get("time") and b.get("time") and a["time"] != b["time"] and a["sport"] != "Football":
        return False
    return SequenceMatcher(None, sa, sb).ratio() > 0.86


def deduplicate(events):
    rank = {"official": 3, "listed": 2, "provisional": 1}
    kept = []
    for e in sorted(events, key=lambda x: (-rank.get(x.get("confidence"), 0), x["date"], x.get("time") or "")):
        hit = next((k for k in kept if are_duplicates(k, e)), None)
        if hit:
            hit.setdefault("also_listed_by", []).append(e["source"])
            # A missing kickoff can be filled from a secondary source.
            if not hit.get("time") and e.get("time"):
                hit["time"] = e["time"]
        else:
            kept.append(e.copy())
    return sorted(kept, key=lambda x: (x["date"], x.get("time") or "99:99", x["sport"], x["title"]))


def window(today=None, days=90):
    start = today or datetime.now(LONDON).date()
    return start, start + timedelta(days=days-1)


def season_for(d):
    start = d.year if d.month >= 7 else d.year - 1
    return f"{start}-{(start+1)%100:02d}"
