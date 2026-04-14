from __future__ import annotations

import csv
import json
from datetime import date
from pathlib import Path

from ticketresell.models import DiscoveredPresale, EventInput, PortfolioPosition, PresaleSignal, RankedEvent


def load_events(path: Path) -> list[EventInput]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        return [parse_event(row) for row in reader]


def parse_event(row: dict[str, str]) -> EventInput:
    return EventInput(
        artist=row["artist"].strip(),
        event_name=row["event_name"].strip(),
        venue=row["venue"].strip(),
        borough=row["borough"].strip(),
        event_date=date.fromisoformat(row["event_date"]),
        presale_date=date.fromisoformat(row["presale_date"]),
        face_value=float(row["face_value"]),
        current_market_price=float(row["current_market_price"]),
        venue_capacity=int(row["venue_capacity"]),
        artist_popularity=int(row["artist_popularity"]),
        social_buzz=int(row["social_buzz"]),
        scarcity=int(row["scarcity"]),
        listing_velocity=int(row.get("listing_velocity", "50")),
        source_reliability=int(row.get("source_reliability", "60")),
        market_depth=int(row.get("market_depth", "60")),
        source_type=row["source_type"].strip(),
        notes=row["notes"].strip(),
        realized_market_price=parse_optional_float(row.get("realized_market_price", "")),
    )


def parse_optional_float(value: str) -> float | None:
    value = value.strip()
    if not value:
        return None
    return float(value)


def write_json_report(path: Path, events: list[RankedEvent]) -> None:
    payload = {
        "generated_at": date.today().isoformat(),
        "event_count": len(events),
        "events": [event.to_dict() for event in events],
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def write_markdown_report(path: Path, events: list[RankedEvent]) -> None:
    lines = [
        "# TicketResell Watchlist",
        "",
        f"Generated on {date.today().isoformat()}",
        "",
        "## Top Opportunities",
        "",
    ]

    for index, event in enumerate(events[:10], start=1):
        lines.extend(
            [
                f"### {index}. {event.artist} at {event.venue}",
                f"- Event: {event.event_name}",
                f"- Date: {event.event_date}",
                f"- Face value: ${event.face_value:.0f}",
                f"- Current market: ${event.current_market_price:.0f}",
                f"- Max buy / target buy: ${event.max_buy_price:.0f} / ${event.target_buy_price:.0f}",
                f"- Sale probability: {event.sale_probability:.0%} ({event.sell_through_band})",
                f"- Quick / recommended / aggressive list: ${event.quick_sale_listing_price:.0f} / ${event.recommended_listing_price:.0f} / ${event.aggressive_listing_price:.0f}",
                f"- Expected revenue per ticket: ${event.expected_revenue_per_ticket:.0f}",
                f"- Bear / base / bull: ${event.bear_market_price:.0f} / ${event.base_market_price:.0f} / ${event.bull_market_price:.0f}",
                f"- Predicted market: ${event.predicted_market_price:.0f}",
                f"- Expected margin: {event.expected_margin_pct:.0f}%",
                f"- Downside risk: {event.downside_risk_pct:.0f}%",
                f"- Conviction: {event.conviction_score}/100",
                f"- Confidence: {event.confidence_band} ({event.confidence_score}/100)",
                f"- Liquidity: {event.liquidity_score}/100",
                f"- Risks: {', '.join(event.risk_flags) if event.risk_flags else 'None flagged'}",
                f"- Recommendation: {event.recommendation}",
                f"- Source type: {event.source_type}",
                f"- Notes: {event.notes}",
                "",
            ]
        )

    path.write_text("\n".join(lines), encoding="utf-8")


def write_telegram_report(path: Path, events: list[RankedEvent]) -> None:
    lines = ["TicketResell Daily Watchlist", ""]
    for event in events[:5]:
        lines.append(
            f"{event.artist} | {event.venue} | buy <= ${event.max_buy_price:.0f} | "
            f"list ${event.recommended_listing_price:.0f} | sale prob {event.sale_probability:.0%} | "
            f"conviction {event.conviction_score}"
        )
    path.write_text("\n".join(lines), encoding="utf-8")


def write_email_digest(
    path: Path,
    *,
    signals: list[PresaleSignal],
    events: list[RankedEvent],
    portfolio: list[PortfolioPosition],
    generated_on: date,
) -> None:
    verified = [signal for signal in signals if signal.status == "verified"]
    rumored = [signal for signal in signals if signal.status == "rumored"]
    lines = [
        f"TicketResell Daily Intelligence | {generated_on.isoformat()}",
        "",
        "What to do today",
        "",
    ]

    if verified:
        for signal in verified[:5]:
            checklist = prioritize_actions(signal.action_items, fallback="Check the official page and confirm your purchase flow.")
            lines.extend(
                [
                    f"- VERIFIED: {signal.artist} at {signal.venue} | {signal.presale_label} on {signal.presale_date}",
                    f"  Verified by: {signal.verified_by_source_name or signal.source_name}",
                ]
            )
            for action in checklist:
                lines.append(f"  [ ] {action}")
    else:
        lines.append("- No verified presales yet.")

    lines.extend(["", "Rumors to monitor", ""])
    if rumored:
        for signal in rumored[:5]:
            checklist = prioritize_actions(signal.action_items, fallback="Look for an official venue or artist confirmation.")
            lines.extend(
                [
                    f"- RUMORED: {signal.artist} at {signal.venue} | target {signal.presale_date}",
                    f"  Source: {signal.source_kind} / {signal.source_name}",
                ]
            )
            for action in checklist:
                lines.append(f"  [ ] {action}")
    else:
        lines.append("- No open rumors right now.")

    lines.extend(["", "Top buy candidates", ""])
    if events:
        for event in events[:5]:
            lines.extend(
                [
                    f"- {event.artist} at {event.venue}",
                    f"  Buy under: ${event.max_buy_price:.0f} | List near: ${event.recommended_listing_price:.0f} | Sale probability: {event.sale_probability:.0%}",
                    f"  Notes: {event.recommendation}",
                ]
            )
    else:
        lines.append("- No qualified opportunities from the latest run.")

    lines.extend(["", "Suggested portfolio", ""])
    if portfolio:
        for position in portfolio[:5]:
            lines.extend(
                [
                    f"- {position.artist}: {position.tickets} ticket(s)",
                    f"  Capital: ${position.capital_committed:.0f} | Expected revenue: ${position.expected_revenue:.0f} | Expected profit: ${position.expected_profit:.0f}",
                ]
            )
    else:
        lines.append("- No suggested positions.")

    path.write_text("\n".join(lines), encoding="utf-8")


def prioritize_actions(action_items: list[str], *, fallback: str) -> list[str]:
    unique = dedupe_preserving_order(action_items) if action_items else [fallback]
    ranked = sorted(unique, key=action_priority)
    return ranked[:3]


def dedupe_preserving_order(items: list[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for item in items:
        normalized = item.strip().lower()
        if not normalized or normalized in seen:
            continue
        seen.add(normalized)
        ordered.append(item.strip())
    return ordered


def action_priority(text: str) -> tuple[int, str]:
    lowered = text.lower()
    if "enroll" in lowered or "join" in lowered or "sign up" in lowered:
        return (0, lowered)
    if "confirm" in lowered or "verify" in lowered:
        return (1, lowered)
    if "bookmark" in lowered or "save" in lowered:
        return (2, lowered)
    if "monitor" in lowered or "check" in lowered or "watch" in lowered:
        return (3, lowered)
    return (4, lowered)


def write_discoveries_csv(path: Path, discoveries: list[DiscoveredPresale]) -> None:
    fieldnames = [
        "source_id",
        "source_name",
        "source_type",
        "artist",
        "event_name",
        "venue",
        "borough",
        "event_date",
        "presale_date",
        "presale_label",
        "source_location",
        "face_value",
        "current_market_price",
        "venue_capacity",
        "artist_popularity",
        "social_buzz",
        "scarcity",
        "listing_velocity",
        "source_reliability",
        "market_depth",
        "action_items",
        "notes",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for discovery in discoveries:
            writer.writerow(discovery.to_dict())


def write_merged_events_csv(path: Path, discoveries: list[DiscoveredPresale]) -> None:
    fieldnames = [
        "artist",
        "event_name",
        "venue",
        "borough",
        "event_date",
        "presale_date",
        "face_value",
        "current_market_price",
        "venue_capacity",
        "artist_popularity",
        "social_buzz",
        "scarcity",
        "listing_velocity",
        "source_reliability",
        "market_depth",
        "source_type",
        "action_items",
        "notes",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for discovery in discoveries:
            row = discovery.to_dict()
            writer.writerow({key: row[key] for key in fieldnames})
