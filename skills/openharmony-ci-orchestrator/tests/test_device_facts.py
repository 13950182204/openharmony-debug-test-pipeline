#!/usr/bin/env python3
"""Offline tests for device_facts (live DUT -> gate build product)."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import device_facts  # noqa: E402


class SelectProductTests(unittest.TestCase):
    def test_single_candidate_is_returned(self) -> None:
        self.assertEqual(
            device_facts.select_product(["a537_medical_edp_1920x1080"], "1920x1080",
                                        "card0-eDP-1", None),
            "a537_medical_edp_1920x1080")

    def test_ambiguous_candidates_need_an_explicit_product(self) -> None:
        candidates = ["a537_medical_edp_1920x1080", "a537_edp_1920x1080"]
        with self.assertRaises(device_facts.FactsError):
            device_facts.select_product(candidates, "1920x1080", "card0-eDP-1", None)
        self.assertEqual(
            device_facts.select_product(candidates, "1920x1080", "card0-eDP-1",
                                        "a537_edp_1920x1080"),
            "a537_edp_1920x1080")

    def test_explicit_product_must_exist_in_the_tree(self) -> None:
        with self.assertRaises(device_facts.FactsError):
            device_facts.select_product(["a537_medical_edp_1920x1080"], "1920x1080",
                                        "card0-eDP-1", "a537_edp_1920x1080")

    def test_no_candidate_fails_closed(self) -> None:
        with self.assertRaises(device_facts.FactsError):
            device_facts.select_product([], "1920x1080", "card0-eDP-1", None)


class CandidateTests(unittest.TestCase):
    def test_interface_match_wins(self) -> None:
        names = ["medical_dsi_800x1280", "medical_edp_1920x1080", "moorgen_dsi_1920x720"]
        self.assertEqual(device_facts.candidates_for(names, "1920x1080", "card0-eDP-1"),
                         ["medical_edp_1920x1080"])
        self.assertEqual(device_facts.candidates_for(names, "800x1280", "card0-DSI-1"),
                         ["medical_dsi_800x1280"])

    def test_resolution_only_fallback(self) -> None:
        self.assertEqual(
            device_facts.candidates_for(["x_1920x1080"], "1920x1080", "card0-HDMI-A-1"),
            ["x_1920x1080"])

    def test_variants_come_from_the_repo_tree(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / device_facts.BOARD_ROOT / "a537" / "configs"
            for name in ("default", "medical_edp_1920x1080"):
                (base / name).mkdir(parents=True)
            self.assertEqual(device_facts.variants_for(Path(tmp), "a537"),
                             ["medical_edp_1920x1080"])
            self.assertEqual(device_facts.variants_for(Path(tmp), "a333"), [])
            self.assertEqual(device_facts.variants_for(None, "a537"), [])


if __name__ == "__main__":
    unittest.main()
