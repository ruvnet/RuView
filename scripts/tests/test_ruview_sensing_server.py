"""Telemetry validation tests for scripts/ruview-sensing-server.py.

The server is the committed ESP32 feature-file bridge consumed by the
ruview-mcp tools. A malformed watcher snapshot must degrade to a 503 (the
existing "watcher running?" hint), never raise out of a request handler or
silently coerce a wrong value into an EdgeVitalsMessage/BfldScanResponse.
"""

import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "ruview-sensing-server.py"
spec = importlib.util.spec_from_file_location("ruview_sensing_server", SCRIPT)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

NOW = 1_800_000_000.0
NODE = "ruview-sensing-server-1"


def snapshot(**overrides):
    """Shape written by scripts/c6-presence-watcher.py:write_feature()."""
    feature = {
        "node_id": NODE,
        "timestamp_ms": int(NOW * 1000),
        "presence": True,
        "motion": 0.42,
        "presence_score": 0.61,
        "n_persons": 1,
        "confidence": 0.85,
        "breathing_rate_bpm": 14.0,
        "heartrate_bpm": None,
        "anomaly_score": 0.12,
        "privacy_class": 2,
        "ts": NOW,
    }
    feature.update(overrides)
    return feature


class FeatureValidation(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.feature_file = os.path.join(self.tmp.name, "feature.json")
        self.file_patch = patch.object(m, "FEATURE_FILE", self.feature_file)
        self.clock_patch = patch.object(m.time, "time", return_value=NOW)
        self.file_patch.start()
        self.clock_patch.start()
        self.addCleanup(self.clock_patch.stop)
        self.addCleanup(self.file_patch.stop)
        self.addCleanup(self.tmp.cleanup)

    def write(self, feature):
        with open(self.feature_file, "w") as fh:
            json.dump(feature, fh)

    def test_valid_snapshot_is_served_with_typed_fields(self):
        self.write(snapshot())
        self.assertIsNotNone(m._load_feature())
        vitals = m.vitals_for(NODE)
        self.assertEqual(vitals["node_id"], NODE)
        self.assertEqual(vitals["n_persons"], 1)
        self.assertIs(vitals["presence"], True)
        self.assertEqual(vitals["confidence"], 0.85)
        scan = m.bfld_scan_for(NODE)
        self.assertEqual(scan["person_count"], 1)
        self.assertIsNone(scan["identity_risk_score"])  # ADR-125 §2.1.d
        self.assertEqual(scan["timestamp_ns"], int(NOW * 1_000_000_000))

    def test_stale_snapshot_is_rejected(self):
        self.write(snapshot(ts=NOW - m.STALENESS_S - 1))
        self.assertIsNone(m._load_feature())
        self.assertIsNone(m.vitals_for(NODE))
        self.assertIsNone(m.bfld_scan_for(NODE))
        self.assertIsNone(m.semantic_events_for(NODE))

    def test_malformed_ts_rejects_without_raising(self):
        self.write(snapshot(ts="not-a-number"))
        self.assertIsNone(m._load_feature())
        self.assertIsNone(m.vitals_for(NODE))
        self.assertIsNone(m.bfld_scan_for(NODE))
        self.assertIsNone(m.semantic_events_for(NODE))

    def test_non_finite_ts_never_looks_fresh(self):
        # json.load accepts NaN/Infinity, so JSONDecodeError cannot save us.
        self.write(snapshot(ts=float("nan")))
        self.assertIsNone(m._load_feature())
        self.write(snapshot(ts=float("inf")))
        self.assertIsNone(m._load_feature())
        # A huge integer also overflows float conversion in isfinite().
        self.write(snapshot(ts=10**400))
        self.assertIsNone(m._load_feature())

    def test_wrong_typed_presence_is_rejected(self):
        # bool("false") is True — never let a string reach the wire.
        self.write(snapshot(presence="false"))
        self.assertIsNone(m._load_feature())
        self.assertIsNone(m.vitals_for(NODE))

    def test_missing_or_wrong_typed_required_fields_are_rejected(self):
        for bad in (
            {k: v for k, v in snapshot().items() if k != "node_id"},
            snapshot(n_persons="2"),
            snapshot(confidence=None),
            snapshot(motion=True),
            snapshot(privacy_class="2"),
        ):
            with self.subTest(bad=bad):
                self.write(bad)
                self.assertIsNone(m._load_feature())

    def test_unreadable_or_truncated_file_is_rejected(self):
        with open(self.feature_file, "w") as fh:
            fh.write('{"node_id": "ruview')
        self.assertIsNone(m._load_feature())
        os.remove(self.feature_file)
        self.assertIsNone(m._load_feature())


if __name__ == "__main__":
    unittest.main()
