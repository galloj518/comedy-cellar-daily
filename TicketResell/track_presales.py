from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

from ticketresell.discovery import discover_public_presales, load_sources
from ticketresell.io_utils import write_discoveries_csv, write_merged_events_csv
from ticketresell.presale_tracker import (
    load_rumor_signals,
    promote_signals,
    write_signal_markdown,
    write_signal_report,
)


BASE_DIR = Path(__file__).resolve().parent
DEFAULT_SOURCES = BASE_DIR / "config" / "public_sources.json"
DEFAULT_RUMORS = BASE_DIR / "config" / "rumored_presales.json"
OUTPUT_DIR = BASE_DIR / "outputs"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Track rumored and verified presales.")
    parser.add_argument("--sources", type=Path, default=DEFAULT_SOURCES)
    parser.add_argument("--rumors", type=Path, default=DEFAULT_RUMORS)
    parser.add_argument("--as-of", type=date.fromisoformat, default=date.today())
    return parser


def main() -> int:
    args = build_parser().parse_args()
    sources = load_sources(args.sources)
    rumors = load_rumor_signals(args.rumors)
    discoveries = discover_public_presales(sources, base_dir=BASE_DIR, as_of=args.as_of)
    signals = promote_signals(rumors, discoveries, as_of=args.as_of)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    signal_json = OUTPUT_DIR / "presale_signals.json"
    signal_md = OUTPUT_DIR / "presale_signals.md"
    discovered_csv = OUTPUT_DIR / "discovered_public_presales.csv"
    merged_csv = OUTPUT_DIR / "merged_public_events.csv"

    write_signal_report(signal_json, signals)
    write_signal_markdown(signal_md, signals)
    write_discoveries_csv(discovered_csv, discoveries)
    write_merged_events_csv(merged_csv, discoveries)

    print("Presale tracker")
    print("-" * 88)
    for signal in signals:
        print(
            f"{signal.status.upper():<9} | {signal.artist} | {signal.venue} | "
            f"{signal.presale_label} | {signal.presale_date} | {signal.source_kind}"
        )
    print("-" * 88)
    print(f"Wrote {signal_json}")
    print(f"Wrote {signal_md}")
    print(f"Wrote {discovered_csv}")
    print(f"Wrote {merged_csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
