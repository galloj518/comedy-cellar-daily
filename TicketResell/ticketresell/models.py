from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date


@dataclass(frozen=True)
class EventInput:
    artist: str
    event_name: str
    venue: str
    borough: str
    event_date: date
    presale_date: date
    face_value: float
    current_market_price: float
    venue_capacity: int
    artist_popularity: int
    social_buzz: int
    scarcity: int
    listing_velocity: int
    source_reliability: int
    market_depth: int
    source_type: str
    notes: str
    realized_market_price: float | None = None


@dataclass(frozen=True)
class RankedEvent:
    artist: str
    event_name: str
    venue: str
    borough: str
    event_date: str
    presale_date: str
    face_value: float
    current_market_price: float
    predicted_market_price: float
    expected_profit: float
    expected_margin_pct: float
    max_buy_price: float
    target_buy_price: float
    sale_probability: float
    sell_through_band: str
    recommended_listing_price: float
    aggressive_listing_price: float
    quick_sale_listing_price: float
    expected_revenue_per_ticket: float
    bear_market_price: float
    base_market_price: float
    bull_market_price: float
    downside_risk_pct: float
    conviction_score: int
    confidence_score: int
    momentum_score: int
    scarcity_score: int
    liquidity_score: int
    timing_score: int
    market_heat_score: int
    source_type: str
    confidence_band: str
    risk_flags: list[str]
    score_breakdown: dict[str, float]
    recommendation: str
    notes: str

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class PortfolioPosition:
    artist: str
    venue: str
    event_date: str
    tickets: int
    capital_committed: float
    expected_revenue: float
    expected_profit: float
    expected_roi_pct: float
    conviction_score: int
    confidence_band: str
    recommendation: str

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class DiscoverySource:
    id: str
    name: str
    location: str
    source_type: str
    borough: str
    venue: str
    defaults: dict

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class DiscoveredPresale:
    source_id: str
    source_name: str
    source_type: str
    artist: str
    event_name: str
    venue: str
    borough: str
    event_date: str
    presale_date: str
    presale_label: str
    source_location: str
    face_value: float
    current_market_price: float
    venue_capacity: int
    artist_popularity: int
    social_buzz: int
    scarcity: int
    listing_velocity: int
    source_reliability: int
    market_depth: int
    action_items: list[str]
    notes: str

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class PresaleSignal:
    id: str
    status: str
    artist: str
    event_name: str
    venue: str
    borough: str
    event_date: str
    presale_date: str
    presale_label: str
    source_kind: str
    source_name: str
    source_url: str
    verified_by_source_name: str | None
    verification_url: str | None
    verification_confidence: str
    first_seen_date: str
    last_checked_date: str
    action_items: list[str]
    notes: str

    def to_dict(self) -> dict:
        return asdict(self)
