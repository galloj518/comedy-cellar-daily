from __future__ import annotations

from ticketresell.models import PortfolioPosition, RankedEvent


def build_portfolio(
    events: list[RankedEvent],
    *,
    bankroll: float,
    max_tickets_per_event: int,
    min_conviction: int,
) -> list[PortfolioPosition]:
    remaining = bankroll
    positions: list[PortfolioPosition] = []

    ranked = sorted(
        [event for event in events if event.conviction_score >= min_conviction],
        key=lambda event: (
            portfolio_priority(event),
            event.expected_profit,
        ),
        reverse=True,
    )

    for event in ranked:
        if remaining < event.face_value:
            continue
        affordable = int(remaining // event.face_value)
        tickets = min(max_tickets_per_event, max(1, suggested_ticket_count(event)), affordable)
        if tickets <= 0:
            continue

        capital = round(tickets * event.face_value, 2)
        revenue = round(tickets * event.expected_revenue_per_ticket, 2)
        profit = round(tickets * event.expected_profit, 2)
        roi = round((profit / capital) * 100, 1) if capital else 0.0
        positions.append(
            PortfolioPosition(
                artist=event.artist,
                venue=event.venue,
                event_date=event.event_date,
                tickets=tickets,
                capital_committed=capital,
                expected_revenue=revenue,
                expected_profit=profit,
                expected_roi_pct=roi,
                conviction_score=event.conviction_score,
                confidence_band=event.confidence_band,
                recommendation=event.recommendation,
            )
        )
        remaining = round(remaining - capital, 2)

    return positions


def suggested_ticket_count(event: RankedEvent) -> int:
    if event.conviction_score >= 78 and event.confidence_score >= 75:
        return 3
    if event.conviction_score >= 68:
        return 2
    return 1


def portfolio_priority(event: RankedEvent) -> float:
    risk_penalty = 12 if event.risk_flags else 0
    return (
        event.conviction_score * 1.2
        + event.confidence_score * 0.7
        + event.expected_margin_pct * 0.35
        - risk_penalty
    )
