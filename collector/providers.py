"""Public/free-tier collectors. All network calls happen in GitHub Actions, not browsers."""
from __future__ import annotations
import html
import json
import os
import re
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

try:
    from .core import LONDON, build_event, home_venue, season_for, sport_from_text, venue_index
except ImportError:
    from core import LONDON, build_event, home_venue, season_for, sport_from_text, venue_index

AGENT = 'LondonSportsCalendar/1.0 (+https://github.com/; personal event discovery)'


def fetch_text(url, headers=None, timeout=20):
    req = Request(url, headers={"User-Agent": AGENT, "Accept": "application/json, text/calendar, text/html", **(headers or {})})
    with urlopen(req, timeout=timeout) as resp:
        return resp.read(5_000_000).decode("utf-8-sig", errors="replace")


def fetch_json(url, headers=None):
    return json.loads(fetch_text(url, headers))


def ticketmaster(venues, start, end):
    key = os.getenv("TICKETMASTER_API_KEY", "").strip()
    if not key:
        return [], "skipped (TICKETMASTER_API_KEY not configured)"
    out = []
    # Centre geohash u10hb (London) + explicit local Haversine filtering downstream.
    # latlong remains supported in Discovery v2 at time of authoring but is deprecated.
    params = {
        "apikey": key, "latlong": "51.5074,-0.1278", "radius": 15, "unit": "miles",
        "countryCode": "GB", "segmentId": "KZFzniwnSyZfZ7v7nE", "size": 200,
        "sort": "date,asc", "startDateTime": start.isoformat()+"T00:00:00Z",
        "endDateTime": (end+timedelta(days=1)).isoformat()+"T00:00:00Z",
    }
    for page in range(5):
        params["page"] = page
        payload = fetch_json("https://app.ticketmaster.com/discovery/v2/events.json?" + urlencode(params))
        items = payload.get("_embedded", {}).get("events", [])
        for item in items:
            try:
                v = item["_embedded"]["venues"][0]
                vlat, vlon = float(v["location"]["latitude"]), float(v["location"]["longitude"])
                listed = next((known for known in venues if known["name"].casefold() == v.get("name", "").casefold()), None)
                loc = listed or {"id": "tm-"+str(v.get("id", "unknown")), "name": v["name"], "lat": vlat, "lon": vlon}
                classification = item.get("classifications", [{}])[0]
                genre = " ".join([classification.get("segment", {}).get("name", ""), classification.get("genre", {}).get("name", ""), classification.get("subGenre", {}).get("name", "")])
                sport = sport_from_text(item.get("name"), genre)
                if not sport:
                    continue
                info = item["dates"]["start"]
                t = info.get("localTime") or None
                status = "time_tbc" if info.get("timeTBA") or not t else "scheduled"
                if item.get("dates", {}).get("status", {}).get("code") == "cancelled":
                    status = "cancelled"
                ev = build_event(sport=sport, title=item["name"], date_str=info["localDate"], venue=loc,
                                 start_time=t, competition=genre.strip(), status=status, source="Ticketmaster",
                                 source_url=item.get("url", ""), source_id=item.get("id", ""), confidence="listed")
                if ev: out.append(ev)
            except (KeyError, TypeError, ValueError, IndexError):
                continue
        if not items or page + 1 >= payload.get("page", {}).get("totalPages", 1):
            break
    return out, f"ok ({len(out)} qualifying events)"


def openfootball(venues, start, end):
    lookup = venue_index(venues)
    seasons = sorted({season_for(start), season_for(end)})
    out = []
    calls = 0
    failures = []
    for season in seasons:
        for division, name in [(1, "Premier League"), (2, "Championship"), (3, "League One"), (4, "League Two")]:
            url = f"https://raw.githubusercontent.com/openfootball/football.json/master/{season}/en.{division}.json"
            try:
                data = fetch_json(url)
                calls += 1
            except Exception as ex:
                failures.append(f"{season} {name}: {str(ex)[:80]}")
                continue
            for row in data.get("matches", []):
                date_str = row.get("date", "")
                if not start.isoformat() <= date_str <= end.isoformat():
                    continue
                if row.get("score") or row.get("score1") is not None:
                    continue
                home = row.get("team1", "")
                away = row.get("team2", "")
                venue = home_venue(home, lookup)
                if not venue:
                    continue
                ev = build_event(sport="Football", title=f"{home} v {away}", date_str=date_str,
                                 start_time=row.get("time"), venue=venue, competition=name,
                                 status="scheduled" if row.get("time") else "time_tbc",
                                 source="OpenFootball", source_url=venue.get("url", url),
                                 confidence="provisional", source_id=f"{division}-{home}-{away}")
                if ev: out.append(ev)
    if calls == 0:
        raise RuntimeError("All OpenFootball source files were unavailable")
    detail = f"ok ({len(out)} events from {calls} files)"
    if failures:
        detail += f"; {len(failures)} files unavailable (verify source coverage)"
    return out, detail


def football_data_org(venues, start, end):
    key = os.getenv("FOOTBALL_DATA_API_KEY", "").strip()
    if not key:
        return [], "skipped (FOOTBALL_DATA_API_KEY not configured)"
    lookup = venue_index(venues)
    out = []
    for league, name in (("PL", "Premier League"), ("ELC", "Championship")):
        url = f"https://api.football-data.org/v4/competitions/{league}/matches?" + urlencode({"dateFrom": start.isoformat(), "dateTo": end.isoformat()})
        data = fetch_json(url, {"X-Auth-Token": key})
        for row in data.get("matches", []):
            venue = home_venue(row.get("homeTeam", {}).get("name", ""), lookup)
            if not venue:
                continue
            when = row.get("utcDate")
            if not when:
                continue
            local = datetime.fromisoformat(when.replace("Z", "+00:00")).astimezone(LONDON)
            status = "postponed" if row.get("status") in ("POSTPONED", "SUSPENDED") else "scheduled"
            ev = build_event(sport="Football", title=f"{row['homeTeam']['name']} v {row['awayTeam']['name']}",
                             date_str=local.date().isoformat(), start_time=local.strftime("%H:%M"), venue=venue,
                             competition=name, status=status, source="Football-data.org",
                             source_url=venue.get("url", "https://www.football-data.org/"),
                             confidence="listed", source_id=row.get("id", ""))
            if ev: out.append(ev)
    return out, f"ok ({len(out)} qualifying events)"


def sportsdb_national_league(venues, start, end):
    """Supplement only. Free v1 schedule endpoint exposes at most 15 season events."""
    lookup = venue_index(venues)
    out = []
    for season in sorted({season_for(start), season_for(end)}):
        url = "https://www.thesportsdb.com/api/v1/json/123/eventsseason.php?" + urlencode({"id": "4590", "s": season})
        data = fetch_json(url)
        for row in (data.get("events") or []):
            dt = row.get("dateEvent", "")
            if not start.isoformat() <= dt <= end.isoformat(): continue
            venue = home_venue(row.get("strHomeTeam", ""), lookup)
            if not venue: continue
            # 'strTime' is UTC in the upstream schema, though some records have no time.
            raw_time = row.get("strTime", "")
            local_time = None
            if raw_time and re.match(r"^\d\d:\d\d", raw_time):
                try:
                    local = datetime.fromisoformat(dt + "T" + raw_time[:8]).replace(tzinfo=timezone.utc).astimezone(LONDON)
                    dt, local_time = local.date().isoformat(), local.strftime("%H:%M")
                except ValueError:
                    pass
            ev = build_event(sport="Football", title=f"{row.get('strHomeTeam')} v {row.get('strAwayTeam')}",
                             date_str=dt, start_time=local_time, venue=venue, competition="National League",
                             source="TheSportsDB", source_url=venue.get("url", "https://www.thenationalleague.org.uk/"),
                             confidence="provisional", source_id=row.get("idEvent", ""))
            if ev: out.append(ev)
    return out, f"limited free-tier sample ({len(out)} events; NOT complete National League coverage)"


class JsonLdParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.capturing = False
        self.buff = ""
        self.scripts = []
    def handle_starttag(self, tag, attrs):
        if tag == "script" and dict(attrs).get("type", "").lower() == "application/ld+json":
            self.capturing = True
            self.buff = ""
    def handle_data(self, data):
        if self.capturing: self.buff += data
    def handle_endtag(self, tag):
        if tag == "script" and self.capturing:
            self.scripts.append(self.buff)
            self.capturing = False


def _event_nodes(obj):
    if isinstance(obj, list):
        for v in obj: yield from _event_nodes(v)
    elif isinstance(obj, dict):
        typ = obj.get("@type", "")
        if typ == "Event" or (isinstance(typ, list) and "Event" in typ):
            yield obj
        for nested in (obj.get("@graph"), obj.get("itemListElement")):
            if nested: yield from _event_nodes(nested)


def structured_feeds(feed_specs, venues, start, end):
    out = []
    details = []
    by_id = {v["id"]: v for v in venues}
    for spec in feed_specs:
        if not spec.get("enabled", True): continue
        url = spec.get("url", "")
        if not url.startswith("https://"):
            details.append("invalid feed URL")
            continue
        try:
            raw = fetch_text(url)
            events = []
            if spec.get("type") == "jsonld":
                parser = JsonLdParser()
                parser.feed(raw)
                for block in parser.scripts:
                    try: events.extend(_event_nodes(json.loads(block)))
                    except ValueError: pass
                for item in events:
                    title = item.get("name", "")
                    sport = spec.get("sport") or sport_from_text(title, item.get("description", ""))
                    venue = by_id.get(spec.get("venue_id"))
                    if not venue: continue
                    when = str(item.get("startDate", ""))
                    if not when or not start.isoformat() <= when[:10] <= end.isoformat(): continue
                    tm = when[11:16] if re.match(r"^\d{4}-\d\d-\d\dT\d\d:\d\d", when) else None
                    ev = build_event(sport=sport, title=title, date_str=when[:10], venue=venue, start_time=tm,
                                     competition=spec.get("competition", ""), source=spec.get("name", "Official feed"),
                                     source_url=item.get("url") or url, confidence="official", source_id=item.get("@id", ""))
                    if ev: out.append(ev)
            elif spec.get("type") == "ics":
                # Simple one-off VEVENT support. Recurring RRULE-based entries need a dedicated expansion library.
                unfolded = re.sub(r"\r?\n[ \t]", "", raw)
                for block in unfolded.split("BEGIN:VEVENT")[1:]:
                    block = block.split("END:VEVENT", 1)[0]
                    fields = {}
                    for line in block.splitlines():
                        if ":" in line:
                            k,v = line.split(":",1)
                            fields[k.split(";")[0].upper()] = v.strip()
                    if "RRULE" in fields: continue
                    raw_dt = fields.get("DTSTART", "")
                    match = re.match(r"^(\d{4})(\d{2})(\d{2})(?:T(\d{2})(\d{2}))?", raw_dt)
                    if not match: continue
                    yyyy,mm,dd,hh,minute = match.groups()
                    day = f"{yyyy}-{mm}-{dd}"
                    if not start.isoformat() <= day <= end.isoformat(): continue
                    venue = by_id.get(spec.get("venue_id"))
                    if not venue: continue
                    title = fields.get("SUMMARY", "").replace("\\,", ",").replace("\\n", " ")
                    ev = build_event(sport=spec.get("sport") or sport_from_text(title), title=title, date_str=day,
                                     start_time=f"{hh}:{minute}" if hh else None, venue=venue,
                                     competition=spec.get("competition", ""), source=spec.get("name", "Official calendar"),
                                     source_url=fields.get("URL") or url, source_id=fields.get("UID", ""), confidence="official")
                    if ev: out.append(ev)
            else:
                raise ValueError("Feed type must be jsonld or ics")
            details.append(f"{spec.get('name', url)}: ok")
        except Exception as ex:
            details.append(f"{spec.get('name', url)}: ERROR {str(ex)[:100]}")
    return out, "; ".join(details) or "no additional official feeds configured"
