#!/usr/bin/env python3
"""Build a static 90-day, 15-mile London sports calendar with source-health metadata.

Usage: python -m collector.collect [--offline] [--date YYYY-MM-DD]
No dependency on a database or Node. All keys are server-side environment variables.
"""
from __future__ import annotations
import argparse
import json
import logging
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from .core import LONDON, build_event, deduplicate, window
from .providers import ticketmaster, openfootball, football_data_org, sportsdb_national_league, structured_feeds

ROOT = Path(__file__).resolve().parent.parent
LOGGER = logging.getLogger("calendar")


def read_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def build(offline=False, start_date=None):
    start, end = window(start_date)
    now = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    venues = read_json(ROOT / "config/venues.json", [])
    feeds = read_json(ROOT / "config/feeds.json", [])
    manual = read_json(ROOT / "config/manual-events.json", [])
    previous = read_json(ROOT / "site/data/events.json", {})
    previous_events = previous.get("events", [])
    by_id = {x["id"]: x for x in venues}
    events = []
    status = []

    # Curated entries are intentionally labelled: the daily job does NOT re-verify them.
    for row in manual:
        if not start.isoformat() <= str(row.get("date", "")) <= end.isoformat():
            continue
        venue = by_id.get(row.get("venue_id"))
        event = build_event(
            sport=row.get("sport"), title=row.get("title", ""), date_str=row.get("date"),
            start_time=row.get("time"), venue=venue, competition=row.get("competition", ""),
            source="Curated official listing", source_url=row.get("source_url", ""),
            source_id=row.get("source_id") or row.get("title", ""),
            status=row.get("status", "scheduled"), confidence="official",
            verified_at=row.get("verified_at"),
        )
        if event: events.append(event)
    status.append({"name": "Curated official listings", "state": "ok", "count": len(events),
                   "detail": "Manually verified dates; changes are not automatically checked", "checked_at": now})

    sources = [
        ("Ticketmaster", ticketmaster),
        ("OpenFootball", openfootball),
        ("Football-data.org", football_data_org),
        ("TheSportsDB / National League", sportsdb_national_league),
    ]
    for name, provider in sources:
        if offline:
            found, detail, state = [], "offline build; network collection not attempted", "not_run"
        else:
            try:
                found, detail = provider(venues, start, end)
                state = "not_configured" if detail.startswith("skipped") else ("limited" if detail.startswith("limited") else "ok")
            except Exception as exc:
                found, detail, state = [], f"{type(exc).__name__}: {str(exc)[:160]}", "error"
                LOGGER.warning("Source %s failed: %s", name, detail)
        for item in found:
            item["verified_at"] = now
        events.extend(found)
        if state == "error":
            # Keep a brief last-good cache, never an unlimited record of stale fixtures.
            # Ticketmaster content is not retained beyond one day under this fallback.
            max_age = timedelta(hours=24) if name == "Ticketmaster" else timedelta(days=7)
            retained = 0
            for old in previous_events:
                if old.get("source") != name or not start.isoformat() <= old.get("date", "") <= end.isoformat():
                    continue
                try:
                    seen = datetime.fromisoformat(str(old.get("verified_at")).replace("Z", "+00:00"))
                    if datetime.now(timezone.utc) - seen <= max_age:
                        recovered = dict(old)
                        recovered["stale"] = True
                        events.append(recovered)
                        retained += 1
                except (ValueError, TypeError):
                    pass
            detail += f"; carried forward {retained} recently cached items"
        status.append({"name": name, "state": state, "count": len(found), "detail": detail,
                       "checked_at": now if state not in ("not_run", "not_configured") else None})

    if not offline:
        try:
            feeds_found, feeds_detail = structured_feeds(feeds, venues, start, end)
            for item in feeds_found: item["verified_at"] = now
            events.extend(feeds_found)
            state = "error" if "ERROR" in feeds_detail else ("ok" if feeds else "not_configured")
        except Exception as exc:
            feeds_found, feeds_detail, state = [], str(exc), "error"
    else:
        feeds_found, feeds_detail, state = [], "offline build; feeds not fetched", "not_run"
    status.append({"name": "Official ICS/JSON-LD feeds", "state": state, "count": len(feeds_found),
                   "detail": feeds_detail, "checked_at": now if state != "not_run" else None})
    events = deduplicate(events)
    payload = {
        "generated_at": now,
        "window_start": start.isoformat(),
        "window_end": end.isoformat(),
        "radius_miles": 15,
        "centre": "Charing Cross, London",
        "events": events,
        "sources": status,
        "notice": "Data coverage is incomplete until source integrations are configured and verified. Check the organiser before travelling.",
    }
    outfile = ROOT / "site/data/events.json"
    outfile.parent.mkdir(parents=True, exist_ok=True)
    outfile.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (ROOT / "site/data/events-bundle.js").write_text("window.__SIDELINE_DATA = " + json.dumps(payload, ensure_ascii=False).replace("\u2028", "\\u2028").replace("\u2029", "\\u2029") + ";\n", encoding="utf-8")
    LOGGER.info("Published %d events (%s to %s)", len(events), start, end)
    for st in status: LOGGER.info("%-29s %-14s %3d %s", st["name"], st["state"], st["count"], st["detail"])
    return payload


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true", help="Build from curated records only; no HTTP requests")
    parser.add_argument("--date", help="Override start date, for deterministic local tests and preview builds")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    build(offline=args.offline, start_date=date.fromisoformat(args.date) if args.date else None)


if __name__ == "__main__":
    main()
