# SIDELINE LONDON

A deployable, mobile-friendly London sporting-events calendar. Browse **football (Premier League through National League), rugby union, cricket, tennis, athletics, darts and cycling** over a rolling **90-day** window, with a strict **15-mile straight-line radius from Charing Cross**.

**Status:** Working site and daily pipeline, with curated, documented real events loaded for the initial preview. External APIs must be configured and the source-coverage gaps below addressed before describing this as an exhaustive sports calendar.

## Quick start: open the website locally

1. Unzip the project.
2. Open `site/index.html` in a browser. It includes an embedded snapshot (`site/data/events-bundle.js`) and does not need an HTTP server to display events.
3. Browse dates, filter sports, search, export events, or share a dated link (sharing requires a hosted website).

The included event snapshot was generated on **29 December 2026** and contains manually verified PDC darts, Davis Cup tennis and Six Nations rugby events. It is **not a live fixture feed** until the workflow runs. Displayed data should always be checked against the organiser.

## Deploy at £0 recurring infrastructure cost

### A. Create a GitHub repository

1. Sign in to [GitHub](https://github.com/) and create a **public repository** called `london-sports-calendar`, using the `main` branch.
2. Upload all project files *including* the `.github/workflows/publish.yml` file, preserving folder structure. Using GitHub Desktop or Git is more reliable than uploading one file at a time.
3. In repository **Settings → Pages → Build and deployment**, set **Source** to **GitHub Actions**.
4. Open the **Actions** tab and enable workflows if prompted.
5. Run the **Refresh events and publish website** workflow using **Run workflow**. The same workflow also runs every day at **05:17 UTC**.
6. Find the published address in **Settings → Pages**. It will normally be `https://YOUR-GITHUB-USER.github.io/london-sports-calendar/`.

The code and workflow are complete; the repo creation, deployment permission and any third-party API registration have to be performed in **your own GitHub account**.

### B. Add API keys (recommended)

In **Settings → Secrets and variables → Actions → New repository secret**, add:

| Secret | Where to obtain it | Used for |
|---|---|---|
| `TICKETMASTER_API_KEY` | [Ticketmaster Developer Portal](https://developer.ticketmaster.com/) | Ticketed sporting events within 15 miles |
| `FOOTBALL_DATA_API_KEY` | [Football-data.org](https://www.football-data.org/) | Premier League and Championship fixtures |

Both are optional: the collector skips those feeds gracefully without credentials. API keys are never embedded in the public page. Observe provider licensing, rate limits, caching and retention rules.

### C. Check workflow and coverage

The Actions workflow performs the Python unit tests, calls the available sources, writes `site/data/events.json` and `site/data/events-bundle.js`, commits updated data back to `main` (if GitHub branch rules permit), and deploys the `site/` directory.

Use the **Where the fixtures come from** section on the website to inspect each source's status. It is important to check the event count against official fixture calendars, especially for the National League, cup matches and women's football. GitHub may delay scheduled workflows and may disable schedules in inactive public repos after extended inactivity.

## Sources implemented

| Collector | Credentials | Important limitation |
|---|---|---|
| Ticketmaster Discovery v2 | API key | Only ticketing inventory made available by provider; geography checked again locally |
| Football-data.org v4 | API key | Premier League + Championship only on the free tier |
| [OpenFootball football.json](https://github.com/openfootball/football.json) | No key | Premier League, Championship, League One and League Two; **community data may be stale**; used as *provisional* fixtures |
| TheSportsDB v1 | Free shared key | **English National League**, free season endpoint limited to about 15 records, not full 90-day coverage |
| Official ICS / JSON-LD | No key, per feed | Add pre-approved public feed URLs in `config/feeds.json` |
| Curated official events | No key | `config/manual-events.json`; updates require editorial review |

**Do not claim complete National League coverage.** The freely available source implemented here is only supplementary. For reliable all-round National League and non-league coverage you will need an approved full fixture feed from the league/club or an appropriately licensed data provider. This is a data availability/licensing issue, not a missing webpage feature.

### Configure official feeds

`config/feeds.json` accepts a list of feeds you are authorised to poll. For example:

```json
[
  {
    "name": "Example official rugby calendar",
    "type": "ics",
    "url": "https://example.org/verified-calendar.ics",
    "sport": "Rugby Union",
    "competition": "Professional rugby",
    "venue_id": "the-stoop",
    "enabled": false
  },
  {
    "name": "Example official tennis events",
    "type": "jsonld",
    "url": "https://example.org/official-events",
    "sport": "Tennis",
    "competition": "Professional tennis",
    "venue_id": "queens",
    "enabled": false
  }
]
```

Only enable an example after replacing its URL with a verified, permitted feed. JSON-LD support expects schema.org `Event` records with `startDate`; ICS support handles individual `VEVENT` entries. **Recurring `RRULE` schedules are not expanded**, and ICS local times should be checked against source timezone conventions. For feed configurations that do not meet these requirements, a custom provider or approved manual entries are necessary.

### Add or correct a venue

Edit `config/venues.json` with a stable `id`, actual venue coordinates, `name`, official `url`, and a list of teams whose *normal* home ground is that venue. The fixture collector refuses to guess team-to-ground mappings; this intentionally prevents false location matches. New stadium coordinates and team mappings require verification.

Road events should be added as manually curated events only after confirming that a suitable spectator-accessible location within the radius exists. A route merely passing through the area does not necessarily mean tickets or spectators are permitted.

### Add a manually verified event

Edit `config/manual-events.json`. Example:

```json
{
  "sport": "Tennis",
  "title": "Example tournament — day 1",
  "date": "2027-06-12",
  "time": null,
  "competition": "Example professional tournament",
  "venue_id": "queens",
  "source_url": "https://example.org/official-fixture",
  "verified_at": "2027-05-20"
}
```

`verified_at` is when you actually checked the event; the daily refresh does **not** count as re-verification of curated entries. Use one record per playing day/session. Avoid guesses about event times.

## Run the collector yourself

Python 3.11+ (tested in Python 3.13), **no pip dependencies**:

```bash
python -m unittest discover -s tests -v
python -m collector.collect --offline
# export TICKETMASTER_API_KEY=...
# export FOOTBALL_DATA_API_KEY=...
python -m collector.collect
```

For a static offline snapshot matching the initial archived fixture window:

```bash
python -m collector.collect --offline --date 2026-12-29
```

Collector output is committed to two formats: `events.json` for transparency, and `events-bundle.js` so the site also works by opening `index.html` directly from a downloaded ZIP.

## Design and operational details

- **Geography:** venue Haversine distance from Charing Cross (51.5074, -0.1278) must be ≤15.00 miles. A football fixture must take place at the mapped home ground or have a separately configured venue.
- **Dates and times:** use `Europe/London`, not a fixed UTC offset. A missing start time displays “Time TBC”.
- **Rolling window:** today and the next 89 days inclusive.
- **Deduplication:** same local date, same sport, same venue, and sufficiently similar title. Separate tournament sessions at different times remain distinct.
- **Source priority:** official/curated > ticketing/structured feeds > community fixtures. A collector failure may preserve recently cached records for a short period; stale records are flagged.
- **Multi-day events:** publish one entry per confirmed playing day/session. Do not infer scheduled action on dates not in a verified calendar.
- **Accessibility:** labelled calendar navigation, keyboard focus, screen-reader live updates and no colour-only filters.
- **Privacy:** no analytics, cookies, backend user accounts, server database, ad trackers or behavioural profiling.
- **Export:** calendar .ics download for the current filtered view; times must be confirmed with the organiser.

## Known limitations / release checklist

1. National League Tier 5 is **included in the eligibility rules** but cannot be covered comprehensively using TheSportsDB's limited free endpoint. Obtain a suitable official feed and integrate it before marketing complete coverage.
2. League One, League Two and some Premier League matches from OpenFootball are **provisional**. Their upstream schedules are community-maintained and may not reflect last-minute TV/date changes.
3. Women's football, cups, rugby, cricket, athletics, cycling and tennis are **not guaranteed complete** until approved feeds are added for the relevant teams, venues and organisers. Ticketmaster is not exhaustive.
4. Official data-source permissions must be checked for any additional feeds. **Do not scrape arbitrary sites** or assume public access grants republication rights. In particular, football-data.co.uk limits its public CSV to private/research usage and at most twice-weekly automated retrieval; that source is deliberately *not* part of the daily collector.
5. A major race without a fixed point venue needs route-aware handling and should be manually entered only when its location can be verified.
6. GitHub Pages hosting suitability should be reconsidered if the site becomes commercial, as should third-party data licences.
7. There is no live-score or ticket-purchasing functionality; links direct to source websites.

## Source documentation

- [GitHub Pages deployment](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)
- [Ticketmaster Discovery API](https://developer.ticketmaster.com/products-and-docs/apis/discovery-api/)
- [Football-data.org coverage](https://www.football-data.org/coverage)
- [TheSportsDB free-tier documentation](https://www.thesportsdb.com/docs_api_guide)
- [OpenFootball licence / dataset](https://github.com/openfootball/football.json)

## Project layout

```
site/                Entire deployable static website
collector/           Pure Python data pipeline and provider connectors
config/              Venue registry, official feeds and manually verified events
tests/               Unit tests
.github/workflows/   Automated daily GitHub Pages deployment
```
