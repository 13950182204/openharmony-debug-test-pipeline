#!/usr/bin/env python3
"""Offline tests for the package-device consistency gate (O4, MR314 复盘).

fixture 取自真实 #151 归档清单：a333 芯片作业出的 OTA 文件名带 a333 前缀（脏数据），
整包名才是正确的 a537——一致性校验必须对全部归档名取并集，任一命中即通过。
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import phase3_runner  # noqa: E402

ARTIFACTS_151 = [
    "gate-devices.txt",
    "gate-plan.json",
    "openharmony_V6.1/out/OpenHarmony_0.0.0_a537_medical_edp_1920x1080_20261203.img",
    "openharmony_V6.1/out/ota/OpenHarmony_a333_medical_edp_1920x1080_FULL_OTA_2026_12_03.img",
    "openharmony_V6.1/out/ota/update.zip",
    "openharmony_V6.1/out/ota/updater_full.zip",
]


class PackageDeviceTokensTests(unittest.TestCase):
    def test_tokens_cover_both_chip_prefixes_and_strip_dates(self) -> None:
        tokens = phase3_runner.package_device_tokens(ARTIFACTS_151)
        self.assertIn("a537_medical_edp_1920x1080", tokens)
        self.assertIn("a333_medical_edp_1920x1080", tokens)
        self.assertNotIn("a537_medical_edp_1920x1080_20261203", tokens)

    def test_plain_zips_yield_no_tokens(self) -> None:
        self.assertEqual(
            phase3_runner.package_device_tokens(["openharmony_V6.1/out/ota/update.zip"]),
            set())


class VerifyPackageDeviceTests(unittest.TestCase):
    def test_expected_present_in_any_archived_name_passes(self) -> None:
        phase3_runner.verify_package_device(
            ARTIFACTS_151, "a537_medical_edp_1920x1080")  # 不抛

    def test_mismatch_refuses_the_download(self) -> None:
        with self.assertRaisesRegex(phase3_runner.Phase3Error, "product_mismatch"):
            phase3_runner.verify_package_device(
                ARTIFACTS_151, "a537_moorgen_dsi_1920x720")

    def test_names_without_device_tokens_fail_open(self) -> None:
        phase3_runner.verify_package_device(
            ["openharmony_V6.1/out/ota/update.zip"], "a537_medical_edp_1920x1080")

    def test_empty_expected_disables_the_gate(self) -> None:
        phase3_runner.verify_package_device(ARTIFACTS_151, None)


if __name__ == "__main__":
    unittest.main()
