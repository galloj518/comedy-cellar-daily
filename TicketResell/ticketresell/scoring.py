from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from ticketresell.models import EventInput, RankedEvent


DEFAULT_WEIGHTS = {
    "momentum": 0.23,
    "scarcity": 0.20,
    "venue": 0.08,
    "timing": 0.11,
    "market_heat": 0.12,
    "liquidity": 0.12,
    "source_reliability": 0.14,
    "prediction_scale": 0.58,
}


def rank_events(
    events: list[EventInput],
    *,
    as_of: date | None = None,
    weights: dict[str, float] | None = None,
) -> list[RankedEvent]:
    ranked = [score_event(event, as_of=as_of, weights=weights) for event in events]
    return sorted(
        ranked,
        key=lambda event: (
            event.conviction_score,
            event.confidence_score,
            event.expected_margin_pct,
            event.predicted_market_price,
        ),
        reverse=True,
    )


def load_weights(path: Path | None) -> dict[str, float]:
    if path is None:
        return DEFAULT_WEIGHTS.copy()
    payload = json.loads(path.read_text(encoding="utf-8"))
    merged = DEFAULT_WEIGHTS.copy()
    for key, value in payload.items():
        if key in merged:
            merged[key] = float(value)
    return merged


def score_event(
    event: EventInput,
    *,
    as_of: date | None = None,
    weights: dict[str, float] | None = None,
) -> RankedEvent:
    today = as_of or date.today()
    active_weights = weights or DEFAULT_WEIGHTS

    days_until_event = max((event.event_date - today).days, 1)
    days_until_presale = max((event.presale_date - today).days, 0)

    momentum_score = clamp(round(event.artist_popularity * 0.6 + event.social_buzz * 0.4))
    scarcity_score = clamp(round(event.scarcity * 0.7 + capacity_score(event.venue_capacity) * 0.3))
    venue_score = borough_score(event.borough)
    timing_score = clamp(100 - days_until_event * 2 + days_until_presale)
    market_heat = clamp(round((event.current_market_price / max(event.face_value, 1)) * 35))
    liquidity_score = clamp(round(event.market_depth * 0.45 + event.listing_velocity * 0.55))
    confidence_score = clamp(
        round(event.source_reliability * 0.5 + liquidity_score * 0.2 + market_heat * 0.15 + momentum_score * 0.15)
    )

    conviction_score = clamp(
        round(
            momentum_score * active_weights["momentum"]
            + scarcity_score * active_weights["scarcity"]
            + venue_score * active_weights["venue"]
            + timing_score * active_weights["timing"]
            + market_heat * active_weights["market_heat"]
            + liquidity_score * active_weights["liquidity"]
            + event.source_reliability * active_weights["source_reliability"]
        )
    )

    predicted_multiplier = 1 + (
        (
            momentum_score * 0.006
            + scarcity_score * 0.005
            + venue_score * 0.0015
            + market_heat * 0.003
            + liquidity_score * 0.002
            + event.source_reliability * 0.0015
        )
        * active_weights["prediction_scale"]
    )
    predicted_market_price = round(event.face_value * predicted_multiplier, 2)
    sale_probability = round(
        clamp(
            round(
                liquidity_score * 0.35
                + confidence_score * 0.25
                + market_heat * 0.20
                + timing_score * 0.10
                + momentum_score * 0.10
            )
        ) / 100,
        2,
    )
    recommended_listing_price = round(predicted_market_price * (1.03 if confidence_score >= 75 else 1.0), 2)
    aggressive_listing_price = round(min(bullish_anchor(predicted_market_price, event.current_market_price), bull_cap(predicted_market_price)), 2)
    quick_sale_listing_price = round(max(event.face_value, predicted_market_price * 0.92), 2)
    expected_revenue_per_ticket = round(
        recommended_listing_price * sale_probability + quick_sale_listing_price * (1 - sale_probability),
        2,
    )
    max_buy_price = round(expected_revenue_per_ticket * 0.78, 2)
    target_buy_price = round(min(max_buy_price, event.face_value * 1.02), 2)
    expected_profit = round(predicted_market_price - event.face_value, 2)
    expected_margin_pct = round((expected_profit / max(event.face_value, 1)) * 100, 1)
    bear_market_price = round(event.face_value + (predicted_market_price - event.face_value) * 0.45, 2)
    base_market_price = predicted_market_price
    bull_market_price = round(event.face_value + (predicted_market_price - event.face_value) * 1.28, 2)
    downside_risk_pct = round(((base_market_price - bear_market_price) / max(base_market_price, 1)) * 100, 1)
    confidence_band = band_for_confidence(confidence_score)
    risk_flags = build_risk_flags(
        days_until_event=days_until_event,
        confidence_score=confidence_score,
        liquidity_score=liquidity_score,
        current_market_price=event.current_market_price,
        face_value=event.face_value,
    )

    recommendation = describe_recommendation(
        conviction_score=conviction_score,
        expected_margin_pct=expected_margin_pct,
        days_until_event=days_until_event,
        confidence_score=confidence_score,
        risk_flags=risk_flags,
    )

    return RankedEvent(
        artist=event.artist,
        event_name=event.event_name,
        venue=event.venue,
        borough=event.borough,
        event_date=event.event_date.isoformat(),
        presale_date=event.presale_date.isoformat(),
        face_value=event.face_value,
        current_market_price=event.current_market_price,
        predicted_market_price=predicted_market_price,
        expected_profit=expected_profit,
        expected_margin_pct=expected_margin_pct,
        max_buy_price=max_buy_price,
        target_buy_price=target_buy_price,
        sale_probability=sale_probability,
        sell_through_band=sell_through_band(sale_probability),
        recommended_listing_price=recommended_listing_price,
        aggressive_listing_price=aggressive_listing_price,
        quick_sale_listing_price=quick_sale_listing_price,
        expected_revenue_per_ticket=expected_revenue_per_ticket,
        bear_market_price=bear_market_price,
        base_market_price=base_market_price,
        bull_market_price=bull_market_price,
        downside_risk_pct=downside_risk_pct,
        conviction_score=conviction_score,
        confidence_score=confidence_score,
        momentum_score=momentum_score,
        scarcity_score=scarcity_score,
        liquidity_score=liquidity_score,
        timing_score=timing_score,
        market_heat_score=market_heat,
        source_type=event.source_type,
        confidence_band=confidence_band,
        risk_flags=risk_flags,
        score_breakdown={
            "momentum": round(momentum_score * active_weights["momentum"], 2),
            "scarcity": round(scarcity_score * active_weights["scarcity"], 2),
            "venue": round(venue_score * active_weights["venue"], 2),
            "timing": round(timing_score * active_weights["timing"], 2),
            "market_heat": round(market_heat * active_weights["market_heat"], 2),
            "liquidity": round(liquidity_score * active_weights["liquidity"], 2),
            "source_reliability": round(event.source_reliability * active_weights["source_reliability"], 2),
            "sale_probability": round(sale_probability * 25, 2),
        },
        recommendation=recommendation,
        notes=event.notes,
    )


def describe_recommendation(
    *,
    conviction_score: int,
    expected_margin_pct: float,
    days_until_event: int,
    confidence_score: int,
    risk_flags: list[str],
) -> str:
    if conviction_score >= 78 and expected_margin_pct >= 45 and confidence_score >= 72:
        return "High-conviction watch. Worth lining up manual presale monitoring."
    if conviction_score >= 65 and expected_margin_pct >= 25 and "Thin liquidity" not in risk_flags:
        return "Promising candidate. Good for waitlist and alerting."
    if days_until_event < 10 and expected_margin_pct < 20:
        return "Late-cycle trade. Watch liquidity carefully."
    if confidence_score < 55:
        return "Signal is interesting, but the evidence quality is weak."
    return "Low priority. Keep on the radar but do not force it."


def capacity_score(venue_capacity: int) -> int:
    if venue_capacity <= 2500:
        return 92
    if venue_capacity <= 6000:
        return 78
    if venue_capacity <= 12000:
        return 61
    return 42


def borough_score(borough: str) -> int:
    lookup = {
        "Manhattan": 88,
        "Brooklyn": 84,
        "Queens": 72,
        "Bronx": 65,
        "Staten Island": 58,
        "Nassau": 60,
        "New Jersey": 62,
    }
    return lookup.get(borough, 60)


def band_for_confidence(confidence_score: int) -> str:
    if confidence_score >= 75:
        return "High"
    if confidence_score >= 60:
        return "Medium"
    return "Low"


def build_risk_flags(
    *,
    days_until_event: int,
    confidence_score: int,
    liquidity_score: int,
    current_market_price: float,
    face_value: float,
) -> list[str]:
    flags: list[str] = []
    if days_until_event <= 7:
        flags.append("Short runway")
    if confidence_score < 55:
        flags.append("Weak signal quality")
    if liquidity_score < 50:
        flags.append("Thin liquidity")
    if current_market_price < face_value * 1.1:
        flags.append("Weak current premium")
    return flags


def sell_through_band(probability: float) -> str:
    if probability >= 0.78:
        return "High"
    if probability >= 0.62:
        return "Medium"
    return "Low"


def bullish_anchor(predicted_market_price: float, current_market_price: float) -> float:
    return max(predicted_market_price * 1.08, current_market_price * 1.02)


def bull_cap(predicted_market_price: float) -> float:
    return predicted_market_price * 1.18


def clamp(value: int) -> int:
    return max(0, min(100, value))
