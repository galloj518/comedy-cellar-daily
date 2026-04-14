from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

from ticketresell.dashboard import write_html_dashboard
from ticketresell.io_utils import (
    load_events,
    write_json_report,
    write_markdown_report,
    write_telegram_report,
)
from ticketresell.portfolio import build_portfolio
from ticketresell.scoring import load_weights, rank_events


BASE_DIR = Path(__file__).resolve().parent
DEFAULT_INPUT = BASE_DIR / "data" / "sample_events.csv"
OUTPUT_DIR = BASE_DIR / "outputs"
DEFAULT_WEIGHTS = BASE_DIR / "config" / "weights.json"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Rank ticket resale opportunities from manual or public-source event data."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_INPUT,
        help="CSV file containing event data.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=10,
        help="Maximum number of events to display in the console report.",
    )
    parser.add_argument(
        "--min-conviction",
        type=int,
        default=0,
        help="Only include events at or above this conviction score.",
    )
    parser.add_argument(
        "--borough",
        type=str,
        default="",
        help="Optional borough filter.",
    )
    parser.add_argument(
        "--source-type",
        type=str,
        default="",
        help="Optional source type filter.",
    )
    parser.add_argument(
        "--as-of",
        type=date.fromisoformat,
        default=date.today(),
        help="As-of date in YYYY-MM-DD format.",
    )
    parser.add_argument(
        "--weights",
        type=Path,
        default=DEFAULT_WEIGHTS,
        help="JSON file of model weights.",
    )
    parser.add_argument(
        "--bankroll",
        type=float,
        default=1500.0,
        help="Bankroll used for suggested portfolio construction.",
    )
    parser.add_argument(
        "--max-tickets-per-event",
        type=int,
        default=3,
        help="Maximum suggested ticket count per event in the portfolio planner.",
    )
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    events = load_events(args.input)
    weights = load_weights(args.weights if args.weights.exists() else None)
    ranked = rank_events(events, as_of=args.as_of, weights=weights)
    ranked = [
        event for event in ranked
        if event.conviction_score >= args.min_conviction
        and (not args.borough or event.borough.lower() == args.borough.lower())
        and (not args.source_type or event.source_type.lower() == args.source_type.lower())
    ]

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    json_path = OUTPUT_DIR / "latest_rankings.json"
    md_path = OUTPUT_DIR / "latest_watchlist.md"
    telegram_path = OUTPUT_DIR / "latest_telegram.txt"
    dashboard_path = OUTPUT_DIR / "dashboard.html"

    portfolio = build_portfolio(
        ranked,
        bankroll=args.bankroll,
        max_tickets_per_event=args.max_tickets_per_event,
        min_conviction=max(args.min_conviction, 65),
    )

    write_json_report(json_path, ranked)
    write_markdown_report(md_path, ranked)
    write_telegram_report(telegram_path, ranked)
    write_html_dashboard(dashboard_path, events=ranked, portfolio=portfolio, bankroll=args.bankroll)

    print("Top opportunities")
    print("-" * 88)
    for index, event in enumerate(ranked[: args.limit], start=1):
        print(
            f"{index:>2}. {event.artist} | {event.venue} | "
            f"buy <= {event.max_buy_price:.0f} | list {event.recommended_listing_price:.0f} | "
            f"sale prob {event.sale_probability:.0%} | conviction {event.conviction_score} | "
            f"confidence {event.confidence_band}"
        )
    print("-" * 88)
    print(
        f"{len(ranked)} events | "
        f"avg conviction {average_score(ranked, 'conviction_score')} | "
        f"avg margin {average_score(ranked, 'expected_margin_pct')}%"
    )
    print(
        f"portfolio {len(portfolio)} positions | "
        f"capital {portfolio_total(portfolio, 'capital_committed'):.0f} | "
        f"revenue {portfolio_total(portfolio, 'expected_revenue'):.0f} | "
        f"expected profit {portfolio_total(portfolio, 'expected_profit'):.0f}"
    )
    print(f"Wrote {json_path}")
    print(f"Wrote {md_path}")
    print(f"Wrote {telegram_path}")
    print(f"Wrote {dashboard_path}")
    return 0


def average_score(events: list, field_name: str) -> int:
    if not events:
        return 0
    return round(sum(getattr(event, field_name) for event in events) / len(events))


def portfolio_total(positions: list, field_name: str) -> float:
    if not positions:
        return 0.0
    return round(sum(getattr(position, field_name) for position in positions), 2)


if __name__ == "__main__":
    raise SystemExit(main())
