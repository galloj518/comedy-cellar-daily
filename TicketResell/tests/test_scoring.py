from __future__ import annotations

import unittest
from datetime import date

from ticketresell.models import EventInput
from ticketresell.scoring import score_event


class ScoringTests(unittest.TestCase):
    def test_pricing_outputs_are_ordered(self) -> None:
        event = EventInput(
            artist="Test Artist",
            event_name="Test Event",
            venue="Test Venue",
            borough="Brooklyn",
            event_date=date(2026, 6, 1),
            presale_date=date(2026, 4, 20),
            face_value=100.0,
            current_market_price=180.0,
            venue_capacity=5000,
            artist_popularity=88,
            social_buzz=90,
            scarcity=82,
            listing_velocity=79,
            source_reliability=85,
            market_depth=77,
            source_type="official venue page",
            notes="Test note",
        )

        ranked = score_event(event, as_of=date(2026, 4, 12))

        self.assertGreaterEqual(ranked.max_buy_price, ranked.target_buy_price)
        self.assertGreater(ranked.recommended_listing_price, ranked.face_value)
        self.assertGreater(ranked.aggressive_listing_price, ranked.recommended_listing_price)
        self.assertGreaterEqual(ranked.sale_probability, 0)
        self.assertLessEqual(ranked.sale_probability, 1)
        self.assertGreater(ranked.expected_revenue_per_ticket, ranked.face_value)


if __name__ == "__main__":
    unittest.main()
