from __future__ import annotations

import argparse
from pathlib import Path

from ticketresell.io_utils import load_events
from ticketresell.scoring import load_weights, score_event


BASE_DIR = Path(__file__).resolve().parent
DEFAULT_INPUT = BASE_DIR / "data" / "historical_events.csv"
DEFAULT_WEIGHTS = BASE_DIR / "config" / "weights.json"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Evaluate TicketResell predictions against realized prices.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT, help="Historical CSV with realized prices.")
    parser.add_argument("--weights", type=Path, default=DEFAULT_WEIGHTS, help="JSON file of model weights.")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    events = [event for event in load_events(args.input) if event.realized_market_price is not None]
    weights = load_weights(args.weights if args.weights.exists() else None)
    ranked = [score_event(event, as_of=event.presale_date, weights=weights) for event in events]

    if not ranked:
        print("No historical events with realized_market_price found.")
        return 0

    abs_errors = []
    signed_errors = []
    hit_rate = 0
    for event, prediction in zip(events, ranked):
        error = prediction.predicted_market_price - event.realized_market_price
        abs_errors.append(abs(error))
        signed_errors.append(error)
        if prediction.expected_margin_pct > 25 and event.realized_market_price > event.face_value * 1.25:
            hit_rate += 1

    mae = sum(abs_errors) / len(abs_errors)
    bias = sum(signed_errors) / len(signed_errors)
    hit_pct = round(hit_rate / len(ranked) * 100)

    print(f"Evaluated {len(ranked)} events")
    print(f"Mean absolute error: ${mae:.2f}")
    print(f"Average bias: ${bias:.2f}")
    print(f'Hit rate on 25%+ picks: {hit_pct}%')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
