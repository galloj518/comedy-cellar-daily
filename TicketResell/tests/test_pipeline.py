from __future__ import annotations

import shutil
import unittest
from datetime import date
from pathlib import Path

from ticketresell.pipeline import sync_all


class PipelineTests(unittest.TestCase):
    def test_sync_all_produces_ranked_events_and_db(self) -> None:
        base_dir = Path(__file__).resolve().parents[1]
        tmp = base_dir / "tests" / "_tmp_pipeline"
        if tmp.exists():
            shutil.rmtree(tmp)
        tmp.mkdir(parents=True, exist_ok=True)
        result = sync_all(
            base_dir=base_dir,
            output_dir=tmp / "outputs",
            db_path=tmp / "data" / "ticketresell.db",
            public_sources_path=base_dir / "config" / "public_sources.json",
            rumor_signals_path=base_dir / "config" / "rumored_presales.json",
            weights_path=base_dir / "config" / "weights.json",
            as_of=date(2026, 4, 12),
            bankroll=2000.0,
            min_conviction=65,
            max_tickets_per_event=2,
        )

        self.assertGreaterEqual(len(result["signals"]), 3)
        self.assertGreaterEqual(len(result["ranked"]), 1)
        self.assertTrue((tmp / "data" / "ticketresell.db").exists())
        self.assertTrue((tmp / "outputs" / "dashboard.html").exists())


if __name__ == "__main__":
    unittest.main()
