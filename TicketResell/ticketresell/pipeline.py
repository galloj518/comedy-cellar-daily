from __future__ import annotations

from dataclasses import asdict
from datetime import date
from pathlib import Path

from ticketresell.dashboard import write_html_dashboard
from ticketresell.database import init_db, store_opportunity_run, upsert_presale_signals
from ticketresell.discovery import discover_public_presales, load_sources
from ticketresell.io_utils import (
    load_events,
    write_discoveries_csv,
    write_email_digest,
    write_json_report,
    write_markdown_report,
    write_merged_events_csv,
    write_telegram_report,
)
from ticketresell.portfolio import build_portfolio
from ticketresell.presale_tracker import (
    load_rumor_signals,
    promote_signals,
    write_signal_markdown,
    write_signal_report,
)
from ticketresell.scoring import load_weights, rank_events


def sync_all(
    *,
    base_dir: Path,
    output_dir: Path,
    db_path: Path,
    public_sources_path: Path,
    rumor_signals_path: Path,
    weights_path: Path | None,
    as_of: date,
    bankroll: float,
    min_conviction: int,
    max_tickets_per_event: int,
) -> dict:
    init_db(db_path)

    discoveries = discover_public_presales(
        load_sources(public_sources_path),
        base_dir=base_dir,
        as_of=as_of,
    )
    rumors = load_rumor_signals(rumor_signals_path)
    signals = promote_signals(rumors, discoveries, as_of=as_of)
    upsert_presale_signals(db_path, signals)

    output_dir.mkdir(parents=True, exist_ok=True)
    discovered_csv = output_dir / "discovered_public_presales.csv"
    merged_csv = output_dir / "merged_public_events.csv"
    signal_json = output_dir / "presale_signals.json"
    signal_md = output_dir / "presale_signals.md"
    rankings_json = output_dir / "latest_rankings.json"
    rankings_md = output_dir / "latest_watchlist.md"
    rankings_telegram = output_dir / "latest_telegram.txt"
    email_digest = output_dir / "latest_email_digest.txt"
    dashboard_path = output_dir / "dashboard.html"

    write_discoveries_csv(discovered_csv, discoveries)
    write_merged_events_csv(merged_csv, discoveries)
    write_signal_report(signal_json, signals)
    write_signal_markdown(signal_md, signals)

    events = load_events(merged_csv)
    weights = load_weights(weights_path if weights_path and weights_path.exists() else None)
    ranked = [event for event in rank_events(events, as_of=as_of, weights=weights) if event.conviction_score >= min_conviction]
    portfolio = build_portfolio(
        ranked,
        bankroll=bankroll,
        max_tickets_per_event=max_tickets_per_event,
        min_conviction=max(min_conviction, 65),
    )

    write_json_report(rankings_json, ranked)
    write_markdown_report(rankings_md, ranked)
    write_telegram_report(rankings_telegram, ranked)
    write_email_digest(email_digest, signals=signals, events=ranked, portfolio=portfolio, generated_on=as_of)
    write_html_dashboard(dashboard_path, events=ranked, portfolio=portfolio, bankroll=bankroll)

    run_id = store_opportunity_run(
        db_path,
        source_input=str(merged_csv),
        metadata={
            "as_of": as_of.isoformat(),
            "bankroll": bankroll,
            "min_conviction": min_conviction,
            "max_tickets_per_event": max_tickets_per_event,
            "signal_count": len(signals),
            "discovery_count": len(discoveries),
        },
        events=ranked,
        portfolio=portfolio,
    )

    return {
        "run_id": run_id,
        "signals": signals,
        "discoveries": discoveries,
        "ranked": ranked,
        "portfolio": portfolio,
        "paths": {
            "discovered_csv": discovered_csv,
            "merged_csv": merged_csv,
            "signal_json": signal_json,
            "signal_md": signal_md,
            "rankings_json": rankings_json,
            "rankings_md": rankings_md,
            "rankings_telegram": rankings_telegram,
            "email_digest": email_digest,
            "dashboard": dashboard_path,
            "db": db_path,
        },
    }
