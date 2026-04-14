from __future__ import annotations

import json
from dataclasses import replace
from datetime import date
from pathlib import Path

from ticketresell.models import DiscoveredPresale, PresaleSignal


def load_rumor_signals(path: Path) -> list[PresaleSignal]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return [PresaleSignal(**item) for item in payload["signals"]]


def promote_signals(
    rumors: list[PresaleSignal],
    discoveries: list[DiscoveredPresale],
    *,
    as_of: date,
) -> list[PresaleSignal]:
    promoted: list[PresaleSignal] = []
    used_discoveries: set[str] = set()

    for rumor in rumors:
        match = find_match(rumor, discoveries)
        if match:
            used_discoveries.add(match.source_id)
            promoted.append(
                replace(
                    rumor,
                    status="verified",
                    presale_date=match.presale_date,
                    presale_label=match.presale_label,
                    verified_by_source_name=match.source_name,
                    verification_url=match.source_location,
                    verification_confidence="high",
                    last_checked_date=as_of.isoformat(),
                    action_items=merge_action_items(rumor.action_items, match.action_items),
                    notes=f"{rumor.notes} Verified from official/public source on {as_of.isoformat()}.".strip(),
                )
            )
        else:
            promoted.append(
                replace(
                    rumor,
                    status=rumor.status if rumor.status in {"rumored", "verified", "expired"} else "rumored",
                    last_checked_date=as_of.isoformat(),
                )
            )

    for discovery in discoveries:
        if discovery.source_id in used_discoveries:
            continue
        promoted.append(
            PresaleSignal(
                id=f"verified-{discovery.source_id}",
                status="verified",
                artist=discovery.artist,
                event_name=discovery.event_name,
                venue=discovery.venue,
                borough=discovery.borough,
                event_date=discovery.event_date,
                presale_date=discovery.presale_date,
                presale_label=discovery.presale_label,
                source_kind="official",
                source_name=discovery.source_name,
                source_url=discovery.source_location,
                verified_by_source_name=discovery.source_name,
                verification_url=discovery.source_location,
                verification_confidence="high",
                first_seen_date=as_of.isoformat(),
                last_checked_date=as_of.isoformat(),
                action_items=discovery.action_items,
                notes=discovery.notes,
            )
        )

    return sorted(promoted, key=lambda item: (status_rank(item.status), item.presale_date, item.artist))


def find_match(rumor: PresaleSignal, discoveries: list[DiscoveredPresale]) -> DiscoveredPresale | None:
    for discovery in discoveries:
        if (
            normalize(rumor.artist) == normalize(discovery.artist)
            and normalize(rumor.venue) == normalize(discovery.venue)
            and rumor.event_date == discovery.event_date
        ):
            return discovery
    return None


def normalize(value: str) -> str:
    return "".join(ch.lower() for ch in value if ch.isalnum())


def status_rank(status: str) -> int:
    order = {"verified": 0, "rumored": 1, "expired": 2}
    return order.get(status, 3)


def write_signal_report(path: Path, signals: list[PresaleSignal]) -> None:
    payload = {
        "generated_at": date.today().isoformat(),
        "signal_count": len(signals),
        "signals": [signal.to_dict() for signal in signals],
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def write_signal_markdown(path: Path, signals: list[PresaleSignal]) -> None:
    lines = [
        "# Presale Tracker",
        "",
        "## Signals",
        "",
    ]
    for signal in signals:
        lines.extend(
            [
                f"### {signal.artist} at {signal.venue}",
                f"- Status: {signal.status}",
                f"- Presale: {signal.presale_label} on {signal.presale_date}",
                f"- Source kind: {signal.source_kind}",
                f"- Source: {signal.source_name}",
                f"- First seen: {signal.first_seen_date}",
                f"- Last checked: {signal.last_checked_date}",
                f"- Verified by: {signal.verified_by_source_name or 'Not yet verified'}",
                f"- Verification confidence: {signal.verification_confidence}",
                f"- Verification URL: {signal.verification_url or 'Not yet verified'}",
                f"- Action items: {'; '.join(signal.action_items) if signal.action_items else 'None recorded'}",
                f"- Notes: {signal.notes}",
                "",
            ]
        )
    path.write_text("\n".join(lines), encoding="utf-8")


def merge_action_items(existing: list[str], incoming: list[str]) -> list[str]:
    ordered: list[str] = []
    for item in existing + incoming:
        if item not in ordered:
            ordered.append(item)
    return ordered
