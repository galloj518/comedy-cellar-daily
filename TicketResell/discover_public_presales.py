from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

from ticketresell.discovery import discover_public_presales, load_sources
from ticketresell.io_utils import write_discoveries_csv, write_merged_events_csv


BASE_DIR = Path(__file__).resolve().parent
DEFAULT_SOURCES = BASE_DIR / "config" / "public_sources.json"
OUTPUT_DIR = BASE_DIR / "outputs"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Discover public presale data and merge it into event CSV rows.")
    parser.add_argument(
        "--sources",
        type=Path,
        default=DEFAULT_SOURCES,
        help="JSON config of public discovery sources.",
    )
    parser.add_argument(
        "--as-of",
        type=date.fromisoformat,
        default=date.today(),
        help="As-of date in YYYY-MM-DD format.",
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()
    sources = load_sources(args.sources)
    discoveries = discover_public_presales(sources, base_dir=BASE_DIR, as_of=args.as_of)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    discovered_path = OUTPUT_DIR / "discovered_public_presales.csv"
    merged_path = OUTPUT_DIR / "merged_public_events.csv"

    write_discoveries_csv(discovered_path, discoveries)
    write_merged_events_csv(merged_path, discoveries)

    print("Discovered public presales")
    print("-" * 88)
    for item in discoveries:
        print(
            f"{item.artist} | {item.venue} | {item.presale_label} | "
            f"{item.presale_date} | {item.source_type}"
        )
    print("-" * 88)
    print(f"Wrote {discovered_path}")
    print(f"Wrote {merged_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
