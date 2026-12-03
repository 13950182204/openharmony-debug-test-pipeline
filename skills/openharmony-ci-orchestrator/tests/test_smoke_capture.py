#!/usr/bin/env python3
"""Offline tests for smoke_capture (read-only device evidence capture, O5)."""

from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "smoke_capture.py"
SPEC = importlib.util.spec_from_file_location("smoke_capture", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)

import phase3_runner as runner  # noqa: E402


class ParseBtStateTests(unittest.TestCase):
    def test_parses_enabled_states(self) -> None:
        output = ("BluetoothHost\n"
                  "Bt enable state: enabled\n"
                  "Ble enable state: enabled\n")
        self.assertEqual(MODULE.parse_bt_state(output),
                         {"bt": "enabled", "ble": "enabled"})

    def test_unknown_fields_do_not_crash(self) -> None:
        self.assertEqual(MODULE.parse_bt_state("garbage"),
                         {"bt": "unknown", "ble": "unknown"})


class CountPatternsTests(unittest.TestCase):
    def test_counts_each_pattern_separately(self) -> None:
        text = "GapRecvLeExtendedAdvertisingReportEvent\n" * 3 \
               + "GapRecvLeAdvertisingReportEvent\n"
        counters = MODULE.count_patterns(text, list(MODULE.DEFAULT_COUNT_PATTERNS))
        self.assertEqual(counters["GapRecvLeExtendedAdvertisingReportEvent"], 3)
        self.assertEqual(counters["GapRecvLeAdvertisingReportEvent"], 1)


class CaptureTests(unittest.TestCase):
    def setUp(self) -> None:
        self.originals = {name: getattr(runner, name)
                          for name in ("shell", "hdc_file_recv", "listed_targets")}

    def tearDown(self) -> None:
        for name, value in self.originals.items():
            setattr(runner, name, value)

    def test_collect_bt_and_display_with_fake_device(self) -> None:
        outputs = iter([
            "Bt enable state: enabled\nBle enable state: enabled",  # hidump
            "",  # hilog timeout wrapper
            "",  # ls -l
            "",  # recv
            "",  # rm
            "",  # snapshot
            "",  # recv
            "",  # rm
        ])
        runner.shell = lambda *a, **k: next(outputs)
        runner.hdc_file_recv = lambda serial, remote, local, timeout=120: (
            Path(local).write_text("GapRecvLeExtendedAdvertisingReportEvent\n"
                                   if "hilog" in str(remote) else "jpeg-bytes",
                                   encoding="utf-8"))
        runner.listed_targets = lambda: {"150100424a4e4234520765692807890d"}

        with tempfile.TemporaryDirectory() as tmp:
            evidence = MODULE.collect("150100424a4e4234520765692807890d",
                                      ["bt", "display"], 5,
                                      list(MODULE.DEFAULT_COUNT_PATTERNS),
                                      Path(tmp), "a537_medical_edp_1920x1080")
            self.assertEqual(evidence["errors"], {})
            self.assertEqual(evidence["checks"]["bt"]["bt_state"], "enabled")
            self.assertEqual(
                evidence["checks"]["bt"]["counters"]["GapRecvLeExtendedAdvertisingReportEvent"],
                1)
            self.assertEqual(evidence["checks"]["bt"]["fatal_hits"], 0)
            self.assertTrue((Path(tmp) / "screen.jpeg").is_file())
            self.assertEqual(evidence["product"], "a537_medical_edp_1920x1080")

    def test_one_failing_check_does_not_sink_the_other(self) -> None:
        runner.listed_targets = lambda: {"150100424a4e4234520765692807890d"}

        def broken_shell(*args, **kwargs):
            raise RuntimeError("hdc died")

        runner.shell = broken_shell
        with tempfile.TemporaryDirectory() as tmp:
            evidence = MODULE.collect("150100424a4e4234520765692807890d",
                                      ["bt", "display"], 5,
                                      list(MODULE.DEFAULT_COUNT_PATTERNS),
                                      Path(tmp), None)
            self.assertIn("bt", evidence["errors"])
            self.assertIn("display", evidence["errors"])


class MainValidationTests(unittest.TestCase):
    def test_rejects_unknown_checks(self) -> None:
        self.assertEqual(MODULE.main(["--serial", "s", "--checks", "wifi",
                                      "--out", "/tmp/sc-out"]), 2)

    def test_rejects_out_of_range_duration(self) -> None:
        self.assertEqual(MODULE.main(["--serial", "s", "--duration", "999",
                                      "--out", "/tmp/sc-out"]), 2)

    def test_rejects_offline_target(self) -> None:
        import phase3_runner as runner_mod
        original = runner_mod.listed_targets
        runner_mod.listed_targets = lambda: set()
        try:
            self.assertEqual(MODULE.main(["--serial", "gone", "--out", "/tmp/sc-out"]), 2)
        finally:
            runner_mod.listed_targets = original


if __name__ == "__main__":
    unittest.main()
