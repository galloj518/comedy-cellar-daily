from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from ticketresell.models import PortfolioPosition, PresaleSignal, RankedEvent


SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_type TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS presale_signals (
    id TEXT PRIMARY KEY,
    status TEXT NOT NULL,
    artist TEXT NOT NULL,
    event_name TEXT NOT NULL,
    venue TEXT NOT NULL,
    borough TEXT NOT NULL,
    event_date TEXT NOT NULL,
    presale_date TEXT NOT NULL,
    presale_label TEXT NOT NULL,
    source_kind TEXT NOT NULL,
    source_name TEXT NOT NULL,
    source_url TEXT NOT NULL,
    verified_by_source_name TEXT,
    verification_url TEXT,
    verification_confidence TEXT NOT NULL,
    first_seen_date TEXT NOT NULL,
    last_checked_date TEXT NOT NULL,
    notes TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS opportunity_runs (
    run_id INTEGER PRIMARY KEY,
    source_input TEXT NOT NULL,
    generated_at TEXT NOT NULL,
    metadata_json TEXT NOT NULL,
    FOREIGN KEY(run_id) REFERENCES runs(id)
);

CREATE TABLE IF NOT EXISTS opportunities (
    run_id INTEGER NOT NULL,
    artist TEXT NOT NULL,
    event_name TEXT NOT NULL,
    venue TEXT NOT NULL,
    borough TEXT NOT NULL,
    event_date TEXT NOT NULL,
    presale_date TEXT NOT NULL,
    face_value REAL NOT NULL,
    current_market_price REAL NOT NULL,
    predicted_market_price REAL NOT NULL,
    expected_profit REAL NOT NULL,
    expected_margin_pct REAL NOT NULL,
    max_buy_price REAL NOT NULL,
    target_buy_price REAL NOT NULL,
    sale_probability REAL NOT NULL,
    sell_through_band TEXT NOT NULL,
    recommended_listing_price REAL NOT NULL,
    aggressive_listing_price REAL NOT NULL,
    quick_sale_listing_price REAL NOT NULL,
    expected_revenue_per_ticket REAL NOT NULL,
    bear_market_price REAL NOT NULL,
    base_market_price REAL NOT NULL,
    bull_market_price REAL NOT NULL,
    downside_risk_pct REAL NOT NULL,
    conviction_score INTEGER NOT NULL,
    confidence_score INTEGER NOT NULL,
    confidence_band TEXT NOT NULL,
    liquidity_score INTEGER NOT NULL,
    source_type TEXT NOT NULL,
    risk_flags_json TEXT NOT NULL,
    score_breakdown_json TEXT NOT NULL,
    recommendation TEXT NOT NULL,
    notes TEXT NOT NULL,
    FOREIGN KEY(run_id) REFERENCES opportunity_runs(run_id)
);

CREATE TABLE IF NOT EXISTS portfolio_positions (
    run_id INTEGER NOT NULL,
    artist TEXT NOT NULL,
    venue TEXT NOT NULL,
    event_date TEXT NOT NULL,
    tickets INTEGER NOT NULL,
    capital_committed REAL NOT NULL,
    expected_revenue REAL NOT NULL,
    expected_profit REAL NOT NULL,
    expected_roi_pct REAL NOT NULL,
    conviction_score INTEGER NOT NULL,
    confidence_band TEXT NOT NULL,
    recommendation TEXT NOT NULL,
    FOREIGN KEY(run_id) REFERENCES opportunity_runs(run_id)
);
"""


def init_db(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as connection:
        connection.executescript(SCHEMA)
        connection.commit()


@contextmanager
def connect_db(path: Path):
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    try:
        yield connection
        connection.commit()
    finally:
        connection.close()


def upsert_presale_signals(path: Path, signals: list[PresaleSignal]) -> None:
    init_db(path)
    with connect_db(path) as connection:
        connection.executemany(
            """
            INSERT INTO presale_signals (
                id, status, artist, event_name, venue, borough, event_date, presale_date, presale_label,
                source_kind, source_name, source_url, verified_by_source_name, verification_url,
                verification_confidence, first_seen_date, last_checked_date, notes
            ) VALUES (
                :id, :status, :artist, :event_name, :venue, :borough, :event_date, :presale_date, :presale_label,
                :source_kind, :source_name, :source_url, :verified_by_source_name, :verification_url,
                :verification_confidence, :first_seen_date, :last_checked_date, :notes
            )
            ON CONFLICT(id) DO UPDATE SET
                status=excluded.status,
                presale_date=excluded.presale_date,
                presale_label=excluded.presale_label,
                verified_by_source_name=excluded.verified_by_source_name,
                verification_url=excluded.verification_url,
                verification_confidence=excluded.verification_confidence,
                last_checked_date=excluded.last_checked_date,
                notes=excluded.notes
            """,
            [signal.to_dict() for signal in signals],
        )


def store_opportunity_run(
    path: Path,
    *,
    source_input: str,
    metadata: dict,
    events: list[RankedEvent],
    portfolio: list[PortfolioPosition],
) -> int:
    init_db(path)
    now = utc_now()
    with connect_db(path) as connection:
        cursor = connection.execute(
            "INSERT INTO runs (run_type, created_at) VALUES (?, ?)",
            ("opportunity_sync", now),
        )
        run_id = cursor.lastrowid
        connection.execute(
            "INSERT INTO opportunity_runs (run_id, source_input, generated_at, metadata_json) VALUES (?, ?, ?, ?)",
            (run_id, source_input, now, json.dumps(metadata)),
        )
        connection.executemany(
            """
            INSERT INTO opportunities (
                run_id, artist, event_name, venue, borough, event_date, presale_date, face_value,
                current_market_price, predicted_market_price, expected_profit, expected_margin_pct,
                max_buy_price, target_buy_price, sale_probability, sell_through_band,
                recommended_listing_price, aggressive_listing_price, quick_sale_listing_price,
                expected_revenue_per_ticket, bear_market_price, base_market_price, bull_market_price,
                downside_risk_pct, conviction_score, confidence_score, confidence_band, liquidity_score,
                source_type, risk_flags_json, score_breakdown_json, recommendation, notes
            ) VALUES (
                ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
            )
            """,
            [
                (
                    run_id,
                    event.artist,
                    event.event_name,
                    event.venue,
                    event.borough,
                    event.event_date,
                    event.presale_date,
                    event.face_value,
                    event.current_market_price,
                    event.predicted_market_price,
                    event.expected_profit,
                    event.expected_margin_pct,
                    event.max_buy_price,
                    event.target_buy_price,
                    event.sale_probability,
                    event.sell_through_band,
                    event.recommended_listing_price,
                    event.aggressive_listing_price,
                    event.quick_sale_listing_price,
                    event.expected_revenue_per_ticket,
                    event.bear_market_price,
                    event.base_market_price,
                    event.bull_market_price,
                    event.downside_risk_pct,
                    event.conviction_score,
                    event.confidence_score,
                    event.confidence_band,
                    event.liquidity_score,
                    event.source_type,
                    json.dumps(event.risk_flags),
                    json.dumps(event.score_breakdown),
                    event.recommendation,
                    event.notes,
                )
                for event in events
            ],
        )
        connection.executemany(
            """
            INSERT INTO portfolio_positions (
                run_id, artist, venue, event_date, tickets, capital_committed, expected_revenue,
                expected_profit, expected_roi_pct, conviction_score, confidence_band, recommendation
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    run_id,
                    position.artist,
                    position.venue,
                    position.event_date,
                    position.tickets,
                    position.capital_committed,
                    position.expected_revenue,
                    position.expected_profit,
                    position.expected_roi_pct,
                    position.conviction_score,
                    position.confidence_band,
                    position.recommendation,
                )
                for position in portfolio
            ],
        )
    return int(run_id)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def fetch_presale_signals(path: Path) -> list[dict]:
    init_db(path)
    with connect_db(path) as connection:
        rows = connection.execute(
            """
            SELECT *
            FROM presale_signals
            ORDER BY
                CASE status
                    WHEN 'verified' THEN 0
                    WHEN 'rumored' THEN 1
                    ELSE 2
                END,
                presale_date,
                artist
            """
        ).fetchall()
    return [dict(row) for row in rows]


def fetch_run_history(path: Path, *, limit: int = 10) -> list[dict]:
    init_db(path)
    with connect_db(path) as connection:
        rows = connection.execute(
            """
            SELECT r.id, r.run_type, r.created_at, o.generated_at, o.source_input, o.metadata_json
            FROM runs r
            LEFT JOIN opportunity_runs o ON o.run_id = r.id
            ORDER BY r.id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    history: list[dict] = []
    for row in rows:
        item = dict(row)
        item["metadata"] = json.loads(item.pop("metadata_json") or "{}")
        history.append(item)
    return history


def fetch_latest_run_bundle(path: Path) -> dict | None:
    history = fetch_run_history(path, limit=1)
    if not history:
        return None
    latest = history[0]
    run_id = latest["id"]
    return {
        "run": latest,
        "opportunities": fetch_opportunities_for_run(path, run_id=run_id),
        "portfolio": fetch_portfolio_for_run(path, run_id=run_id),
    }


def fetch_opportunities_for_run(path: Path, *, run_id: int) -> list[dict]:
    init_db(path)
    with connect_db(path) as connection:
        rows = connection.execute(
            """
            SELECT *
            FROM opportunities
            WHERE run_id = ?
            ORDER BY conviction_score DESC, sale_probability DESC, expected_margin_pct DESC
            """,
            (run_id,),
        ).fetchall()
    opportunities: list[dict] = []
    for row in rows:
        item = dict(row)
        item["risk_flags"] = json.loads(item.pop("risk_flags_json"))
        item["score_breakdown"] = json.loads(item.pop("score_breakdown_json"))
        opportunities.append(item)
    return opportunities


def fetch_portfolio_for_run(path: Path, *, run_id: int) -> list[dict]:
    init_db(path)
    with connect_db(path) as connection:
        rows = connection.execute(
            """
            SELECT *
            FROM portfolio_positions
            WHERE run_id = ?
            ORDER BY expected_profit DESC, capital_committed DESC
            """,
            (run_id,),
        ).fetchall()
    return [dict(row) for row in rows]
