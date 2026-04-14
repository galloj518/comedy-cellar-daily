from __future__ import annotations

import unittest
from datetime import date

from ticketresell.models import DiscoveredPresale, PresaleSignal
from ticketresell.presale_tracker import promote_signals


class PresaleTrackerTests(unittest.TestCase):
    def test_promotes_matching_rumor_to_verified(self) -> None:
        rumor = PresaleSignal(
            id="rumor-1",
            status="rumored",
            artist="Fred again..",
            event_name="Fred again.. Live",
            venue="Brooklyn Mirage",
            borough="Brooklyn",
            event_date="2026-05-22",
            presale_date="2026-04-16",
            presale_label="artist presale",
            source_kind="reddit",
            source_name="reddit thread",
            source_url="https://reddit.com/r/example",
            verified_by_source_name=None,
            verification_url=None,
            verification_confidence="low",
            first_seen_date="2026-04-12",
            last_checked_date="2026-04-12",
            notes="Rumor",
        )
        discovery = DiscoveredPresale(
            source_id="official-1",
            source_name="Official venue page",
            source_type="official venue page",
            artist="Fred again..",
            event_name="Fred again.. Live",
            venue="Brooklyn Mirage",
            borough="Brooklyn",
            event_date="2026-05-22",
            presale_date="2026-04-16",
            presale_label="artist presale",
            source_location="https://example.com",
            face_value=99,
            current_market_price=200,
            venue_capacity=6000,
            artist_popularity=90,
            social_buzz=90,
            scarcity=80,
            listing_velocity=80,
            source_reliability=90,
            market_depth=80,
            notes="Official",
        )

        promoted = promote_signals([rumor], [discovery], as_of=date(2026, 4, 12))

        self.assertEqual(len(promoted), 1)
        self.assertEqual(promoted[0].status, "verified")
        self.assertEqual(promoted[0].source_kind, "reddit")
        self.assertEqual(promoted[0].verified_by_source_name, "Official venue page")
        self.assertEqual(promoted[0].verification_confidence, "high")


if __name__ == "__main__":
    unittest.main()
