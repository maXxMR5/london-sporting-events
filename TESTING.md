# QA record — 29 December 2026

The implementation was checked using a headless Chromium session with the HTML, CSS and JavaScript loaded from the final project. These operations completed successfully:

- Initial calendar for 29 December 2026 rendered two independently verified PDC darts sessions.
- Calendar navigation moved to February 2027; clicking 14 February displayed England v France.
- Event text search correctly reduced the displayed count to zero for a non-existent query.
- Seven-day view changed the displayed date range.
- Export created an `.ics` calendar file for the selected event.
- Source disclosure expanded to show six source-health entries.
- Desktop and 390px mobile screenshots rendered without JavaScript errors.
- Mobile rendering had no horizontal overflow (document width = viewport width = 390px).
- Python `unittest` suite passed ten pure-function and filtering tests.

## External-data testing limitation

The build environment blocked external HTTP requests, and no user-owned API keys were available. Consequently, **a production live-refresh run against Ticketmaster, Football-data.org, OpenFootball and TheSportsDB was not verified end to end**. The collectors have source-specific exception handling and publish health notices; validate each source on the first GitHub Actions deployment before relying on complete coverage.

## Manual content sources used for the initial snapshot

- Professional Darts Corporation 2026/27 World Championship schedule: https://ideo.pdc.tv/wcfaq
- Lawn Tennis Association Davis Cup 2027 GB v Peru: https://www.lta.org.uk/fan-zone/gb-teams/davis-cup/visitor-information/
- Six Nations England v France 2027: https://www.sixnationsrugby.com/en/m6n/fixtures/2027/england-v-france/292028
- London Borough of Richmond Twickenham timetable: https://www.richmond.gov.uk/twickenham_events
- Six Nations England 2027 fixtures: https://www.sixnationsrugby.com/en/news/1270391/england-guinness-six-nations-2027-fixtures-dates-kick-off-times-and-venues

Dates and kick-off times could change after this QA record. The app links back to organiser or authority sources, and does not claim to reverify manually curated entries automatically.
