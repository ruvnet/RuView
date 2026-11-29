#!/usr/bin/env python3
"""Hermetic CLI-argument tests for the ADR-063 mmWave + CSI fusion bridge.

Covers scripts/mmwave_fusion_bridge.py argument parsing/validation end to end
without serial hardware, threads or a live terminal display: serial.Serial,
threading.Thread/Event and time.sleep are stubbed so only argparse behavior and
the values handed to the two reader threads are exercised.

Run:  python -m pytest scripts/tests/test_mmwave_fusion_bridge.py -q
"""

from __future__ import annotations

import importlib.util
import sys
import threading as _threading
import time as _time
import types
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
BRIDGE_PATH = SCRIPTS_DIR / "mmwave_fusion_bridge.py"


@pytest.fixture(scope="module")
def bridge():
    spec = importlib.util.spec_from_file_location("mmwave_fusion_bridge", BRIDGE_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class _StopLoop(Exception):
    """Sentinel raised by the stubbed sleep to unwind main() after argument parsing."""


class _FakeThread:
    """Records the reader-thread arguments; start() never touches hardware."""

    created: list[_FakeThread] = []

    def __init__(self, target, args=(), kwargs=None, daemon=None):
        self.target = target
        self.args = args
        self.kwargs = kwargs or {}
        self.daemon = daemon
        self.__class__.created.append(self)

    def start(self):
        pass


@pytest.fixture
def cli(bridge, monkeypatch):
    """Run bridge.main() with argv; return (mmwave_args, csi_args) reader args."""

    def _run(argv):
        _FakeThread.created.clear()
        monkeypatch.setattr(sys, "argv", ["mmwave_fusion_bridge.py", *argv])

        def _no_serial(*args, **kwargs):
            pytest.fail("hermetic test must not open a serial port")

        monkeypatch.setattr(
            bridge, "serial", types.SimpleNamespace(Serial=_no_serial)
        )
        monkeypatch.setattr(
            bridge,
            "threading",
            types.SimpleNamespace(Thread=_FakeThread, Event=_threading.Event),
        )

        def _stop(_seconds):
            raise _StopLoop

        monkeypatch.setattr(
            bridge, "time", types.SimpleNamespace(sleep=_stop, time=_time.time)
        )

        try:
            bridge.main()
        except _StopLoop:
            pass

        assert len(_FakeThread.created) == 2, "expected mmWave + CSI reader threads"
        return tuple(t.args for t in _FakeThread.created)

    return _run


def test_default_ports_and_bauds(cli):
    mw_args, csi_args = cli([])
    # Reader signature: (port, baud, state, stop)
    assert (mw_args[0], mw_args[1]) == ("COM4", 115200)
    assert (csi_args[0], csi_args[1]) == ("COM7", 115200)
    assert mw_args[2] is not csi_args[2], "each reader gets its own state"
    assert mw_args[3] is csi_args[3], "both readers share one stop event"


def test_custom_ports_and_bauds(cli):
    mw_args, csi_args = cli(
        [
            "--csi-port",
            "/dev/ttyUSB0",
            "--mmwave-port",
            "COM3",
            "--csi-baud",
            "921600",
            "--mmwave-baud",
            "256000",
        ]
    )
    assert (csi_args[0], csi_args[1]) == ("/dev/ttyUSB0", 921600)
    assert (mw_args[0], mw_args[1]) == ("COM3", 256000)


@pytest.mark.parametrize(
    "argv",
    [
        ["--csi-baud", "fast"],
        ["--mmwave-baud", "115200.0"],
        ["--unknown-flag"],
    ],
)
def test_invalid_arguments_rejected(cli, argv):
    with pytest.raises(SystemExit) as excinfo:
        cli(argv)
    assert excinfo.value.code == 2, "argparse must reject invalid values with usage exit"


def test_help_documents_all_arguments(bridge, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["mmwave_fusion_bridge.py", "--help"])
    with pytest.raises(SystemExit) as excinfo:
        bridge.main()
    assert excinfo.value.code == 0
    help_text = capsys.readouterr().out
    for flag in ("--csi-port", "--mmwave-port", "--csi-baud", "--mmwave-baud"):
        assert flag in help_text
