"""Hermetic contract test: ADR-063 sensor fusion -> Neo4j sensing MCP sink.

The mmWave + WiFi-CSI fusion bridge (``scripts/mmwave_fusion_bridge.py``) emits
fused vitals (heart rate, breathing rate, presence).  The room-scoped Neo4j
sensing MCP server (``v2/crates/wifi-densepose-sensing-server/src/bin/sensing-mcp.rs``)
reads those exact fields back out of ``SensingEvent``/``HAS_VITALS`` nodes via
its ``latest_event`` tool.  This is the hand-off between the two components;
until now nothing pinned it.

This test keeps the hand-off verified WITHOUT a Neo4j instance, a serial port,
a network socket, or even pyserial installed: ``serial`` is stubbed in
``sys.modules`` while the bridge is loaded from source, and the sink's Cypher
projection is read as plain text.  Drift on either side (a renamed sensor
field, or a dropped Cypher alias) fails here.
"""

from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
BRIDGE_PATH = REPO_ROOT / "scripts" / "mmwave_fusion_bridge.py"
SINK_PATH = (
    REPO_ROOT
    / "v2"
    / "crates"
    / "wifi-densepose-sensing-server"
    / "src"
    / "bin"
    / "sensing-mcp.rs"
)

# Fused snapshot key -> the alias the sensing MCP sink projects in
# ``latest_event``.  This mapping IS the contract under test.
FUSION_TO_SINK = {
    "hr": "v.heart_rate AS heart_rate",
    "br": "v.breathing_rate AS breathing_rate",
    "presence": "e.presence AS presence",
}


@pytest.fixture(scope="module")
def sink_source() -> str:
    assert SINK_PATH.is_file(), f"missing sensing MCP sink: {SINK_PATH}"
    return SINK_PATH.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def bridge():
    """Load the fusion bridge without importing/needing real pyserial."""
    spec = importlib.util.spec_from_file_location("mmwave_fusion_bridge", BRIDGE_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    had_serial = "serial" in sys.modules
    saved_serial = sys.modules.get("serial")
    sys.modules["serial"] = types.ModuleType("serial")  # serial.Serial unused at import
    try:
        spec.loader.exec_module(module)
    finally:
        if had_serial:
            sys.modules["serial"] = saved_serial
        else:
            sys.modules.pop("serial", None)
    return module


def test_fusion_state_emits_the_vitals_fields_the_sink_reads(bridge):
    state = bridge.SensorState()
    state.update(heart_rate=72.0, breathing_rate=16.0, presence=True)

    snapshot = state.snapshot()
    for fused_key in FUSION_TO_SINK:
        assert fused_key in snapshot, f"fusion bridge no longer emits {fused_key!r}"
    assert snapshot["hr"] == pytest.approx(72.0)
    assert snapshot["br"] == pytest.approx(16.0)
    assert snapshot["presence"] is True


def test_sensing_mcp_sink_projects_the_fused_fields(sink_source: str):
    for fused_key, cypher_alias in FUSION_TO_SINK.items():
        assert cypher_alias in sink_source, (
            f"sensing MCP sink no longer projects fused field {fused_key!r} "
            f"(expected {cypher_alias!r} in latest_event)"
        )


def test_mmwave_parsers_feed_the_fused_vitals_fields(bridge):
    """The mmWave ESPHome log parsers still populate the fields sent to the sink."""
    hr = bridge.RE_HR.search("[mmwave] 'Real-time heart rate': 73.5 bpm")
    br = bridge.RE_BR.search("[mmwave] 'Real-time respiratory rate': 17.0")
    presence = bridge.RE_PRESENCE.search("[mmwave] 'Person Information': state ON")
    assert hr and float(hr.group(1)) == pytest.approx(73.5)
    assert br and float(br.group(1)) == pytest.approx(17.0)
    assert presence and presence.group(1).upper() == "ON"
