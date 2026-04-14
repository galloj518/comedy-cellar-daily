# TicketResell

TicketResell is a lightweight event research and alerting MVP for spotting high-demand ticket opportunities.

It is intentionally scoped to lawful, manual workflows:

- track events and public/manual presale sources
- score likely appreciation opportunities
- generate a daily watchlist and alert copy
- avoid scraping private inboxes, harvesting restricted codes, or automating checkout

Accuracy note:

- Real artist/venue examples should only be used when verified from current public sources.
- Unverified examples in local fixtures or sample rows should be clearly marked as illustrative.

## What this MVP does

- loads events from CSV
- estimates demand and resale upside with a transparent scoring model
- ranks opportunities by conviction and confidence
- writes Markdown, JSON, and Telegram-style text outputs
- supports custom model weights and filtered CLI runs
- includes a small evaluation script for historical calibration
- generates bankroll-aware portfolio suggestions
- generates an HTML dashboard with scenario pricing and score breakdowns
- discovers public presale dates from configured public pages and writes merged event rows
- tracks rumored vs verified presales with source provenance
- persists sync runs, signals, opportunities, and portfolio snapshots in SQLite
- estimates buy thresholds, listing prices, sell-through probability, and expected revenue per ticket
- generates an email-style daily intelligence digest with explicit action items

## Quick start

```powershell
cd C:\Users\gallo\NewYork\TicketResell
python manage.py init-db
python manage.py sync
python app_server.py
python send_email_digest.py
python main.py
python discover_public_presales.py
python track_presales.py
python evaluate.py
```

## Files

- [main.py](C:\Users\gallo\NewYork\TicketResell\main.py): CLI entrypoint
- [data/sample_events.csv](C:\Users\gallo\NewYork\TicketResell\data\sample_events.csv): sample input data
- [ticketresell/scoring.py](C:\Users\gallo\NewYork\TicketResell\ticketresell\scoring.py): scoring logic
- [outputs/latest_watchlist.md](C:\Users\gallo\NewYork\TicketResell\outputs\latest_watchlist.md): generated alert-style report
- [outputs/latest_rankings.json](C:\Users\gallo\NewYork\TicketResell\outputs\latest_rankings.json): generated machine-readable output
- [outputs/latest_telegram.txt](C:\Users\gallo\NewYork\TicketResell\outputs\latest_telegram.txt): compact alert text
- [outputs/dashboard.html](C:\Users\gallo\NewYork\TicketResell\outputs\dashboard.html): static operator dashboard
- [config/weights.json](C:\Users\gallo\NewYork\TicketResell\config\weights.json): tunable model weights
- [evaluate.py](C:\Users\gallo\NewYork\TicketResell\evaluate.py): historical evaluation script
- [discover_public_presales.py](C:\Users\gallo\NewYork\TicketResell\discover_public_presales.py): public presale discovery pipeline
- [track_presales.py](C:\Users\gallo\NewYork\TicketResell\track_presales.py): rumored vs verified presale tracker
- [manage.py](C:\Users\gallo\NewYork\TicketResell\manage.py): unified operator CLI
- [app_server.py](C:\Users\gallo\NewYork\TicketResell\app_server.py): local web app over the SQLite store
- [send_email_digest.py](C:\Users\gallo\NewYork\TicketResell\send_email_digest.py): sends the generated digest over SMTP
- [config/public_sources.json](C:\Users\gallo\NewYork\TicketResell\config\public_sources.json): configured public discovery sources
- [config/rumored_presales.json](C:\Users\gallo\NewYork\TicketResell\config\rumored_presales.json): rumor/manual signal input
- [data/ticketresell.db](C:\Users\gallo\NewYork\TicketResell\data\ticketresell.db): SQLite persistence after initialization

## CSV schema

Required columns:

- `artist`
- `event_name`
- `venue`
- `borough`
- `event_date`
- `presale_date`
- `face_value`
- `current_market_price`
- `venue_capacity`
- `artist_popularity`
- `social_buzz`
- `scarcity`
- `listing_velocity`
- `source_reliability`
- `market_depth`
- `source_type`
- `notes`

Optional column:

- `realized_market_price`

Score inputs are simple 0-100 style fields so you can tune them quickly without rebuilding the app.

## Useful commands

```powershell
python manage.py sync
python app_server.py
python send_email_digest.py
python main.py --min-conviction 70
python main.py --borough Brooklyn --source-type "public venue page"
python main.py --bankroll 2500 --max-tickets-per-event 2
python main.py --as-of 2026-04-14 --weights config\weights.json
python discover_public_presales.py
python track_presales.py
python main.py --input outputs\merged_public_events.csv --min-conviction 65
python evaluate.py
```

## Next upgrades

1. Add CSV upload or Google Sheets import.
2. Add public event page scraping for venue calendars at larger scale.
3. Add Telegram bot delivery.
4. Add real historical backtests from your allowed data sources.
5. Replace the heuristic model with trained price appreciation estimates.

## Production gaps

This is now a strong operator-grade prototype, but not yet a fully hosted $50K production system.

It would still need:

- authenticated multi-user access
- hosted web app instead of file-based dashboard exports
- background jobs and retry logic for discovery
- stronger source validation and provenance rules
- more historical data for calibration
- monitoring, logging, and deployment setup
- legal/compliance review for target markets and data sources

## GitHub Actions schedule

The repository now includes [ticketresell-daily.yml](C:\Users\gallo\NewYork\.github\workflows\ticketresell-daily.yml), which runs twice daily at:

- `13:35 UTC`
- `00:00 UTC`

That is:

- `9:35 AM` and `8:00 PM` during Eastern Daylight Time
- `8:35 AM` and `7:00 PM` during Eastern Standard Time

Required GitHub repository secrets:

- `SMTP_HOST`
- `SMTP_PORT`
- `SMTP_USERNAME`
- `SMTP_PASSWORD`
- `EMAIL_TO`
- `EMAIL_FROM`
