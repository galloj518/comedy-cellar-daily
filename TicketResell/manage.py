from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

from ticketresell.database import init_db
from ticketresell.pipeline import sync_all


BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "outputs"
DB_PATH = BASE_DIR / "data" / "ticketresell.db"
PUBLIC_SOURCES = BASE_DIR / "config" / "public_sources.json"
RUMOR_SIGNALS = BASE_DIR / "config" / "rumored_presales.json"
WEIGHTS = BASE_DIR / "config" / "weights.json"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="TicketResell operator CLI.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_cmd = subparsers.add_parser("init-db", help="Initialize the SQLite database.")
    init_cmd.add_argument("--db", type=Path, default=DB_PATH)

    sync_cmd = subparsers.add_parser("sync", help="Run the full presale + opportunity sync pipeline.")
    sync_cmd.add_argument("--db", type=Path, default=DB_PATH)
    sync_cmd.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    sync_cmd.add_argument("--public-sources", type=Path, default=PUBLIC_SOURCES)
    sync_cmd.add_argument("--rumors", type=Path, default=RUMOR_SIGNALS)
    sync_cmd.add_argument("--weights", type=Path, default=WEIGHTS)
    sync_cmd.add_argument("--as-of", type=date.fromisoformat, default=date.today())
    sync_cmd.add_argument("--bankroll", type=float, default=2500.0)
    sync_cmd.add_argument("--min-conviction", type=int, default=65)
    sync_cmd.add_argument("--max-tickets-per-event", type=int, default=2)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    if args.command == "init-db":
        init_db(args.db)
        print(f"Initialized {args.db}")
        return 0

    if args.command == "sync":
        result = sync_all(
            base_dir=BASE_DIR,
            output_dir=args.output_dir,
            db_path=args.db,
            public_sources_path=args.public_sources,
            rumor_signals_path=args.rumors,
            weights_path=args.weights,
            as_of=args.as_of,
            bankroll=args.bankroll,
            min_conviction=args.min_conviction,
            max_tickets_per_event=args.max_tickets_per_event,
        )
        print(f"Completed sync run {result['run_id']}")
        print(f"Signals: {len(result['signals'])}")
        print(f"Discoveries: {len(result['discoveries'])}")
        print(f"Ranked opportunities: {len(result['ranked'])}")
        print(f"Portfolio positions: {len(result['portfolio'])}")
        for label, path in result["paths"].items():
            print(f"{label}: {path}")
        return 0

    parser.error("Unknown command")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
