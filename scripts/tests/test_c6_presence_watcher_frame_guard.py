"""UDP :5005 ingest guard — non-finite vitals must not reach the MCP bridge.

`c6-presence-watcher.py` writes the feature JSON that `ruview-sensing-server.py`
serves to the rvagent MCP vitals tools. A CRC-valid `rv_feature_state` frame
can still carry NaN/Inf floats; json.dump emits them as bare NaN/Infinity
tokens, which strict JSON readers (Node's JSON.parse in the MCP client)
reject. This test is fully offline: frames are built in memory, no socket,
no service, no hardware, no x1-370.
"""

import importlib.util
import struct
import unittest
import zlib
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "c6_presence_watcher", SCRIPTS_DIR / "c6-presence-watcher.py"
)
assert _spec is not None and _spec.loader is not None
watcher = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(watcher)


def frame(vitals):
    """Build a 60-byte feature_state packet with a valid CRC.

    `vitals` is the 9-float slice (motion, presence, resp_bpm, resp_conf,
    hb_bpm, hb_conf, anomaly, env_shift, coherence) at wire offsets 16..51.
    """
    fields = [watcher.RV_FEATURE_STATE_MAGIC, 7, 1, 42,
              1_700_000_000_000_000, *vitals, 1, 0, 0]
    buf = bytearray(watcher.PACKET_STRUCT.pack(*fields))
    buf[-4:] = struct.pack("<I", zlib.crc32(bytes(buf[:-4])) & 0xFFFFFFFF)
    return bytes(buf)


GOOD_VITALS = [0.5, 0.9, 14.5, 0.8, 72.0, 0.9, 0.1, 0.0, 0.7]


class C6PresenceWatcherFrameGuardTests(unittest.TestCase):

    def test_non_finite_vitals_are_dropped_at_udp_ingest(self):
        # Control: a finite frame is still accepted with a valid CRC.
        pkt = watcher.parse_packet(frame(GOOD_VITALS))
        self.assertIsNotNone(pkt)
        self.assertTrue(pkt["crc_ok"])
        self.assertEqual(pkt["resp_bpm"], 14.5)

        # A CRC-valid frame with a corrupt vital is not a measurement: it
        # must be rejected at the ingest boundary, not written to the file
        # that feeds the sensing-server / MCP vitals tools.
        for bad in (float("nan"), float("inf"), float("-inf")):
            for slot in (0, 2, 4, 7):  # motion, resp_bpm, hb_bpm, anomaly
                vitals = list(GOOD_VITALS)
                vitals[slot] = bad
                with self.subTest(bad=bad, slot=slot):
                    self.assertIsNone(watcher.parse_packet(frame(vitals)))


if __name__ == "__main__":
    unittest.main()
