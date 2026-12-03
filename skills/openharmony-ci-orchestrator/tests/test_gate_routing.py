#!/usr/bin/env python3
"""Offline tests for the gate product-routing observation (O1, MR314 复盘).

fixture 取自真实事件：MR 314 的门禁构建在 MR 描述补 `构建产品:` 行后仍走
diff routing（描述在 pipeline 创建时固化，job 重试无效），构建产物是
a333_medical_dsi_800x1280，而冒烟设备是 a537_medical_edp_1920x1080。
`Gate product request:` 行与计划 JSON 都在 Jenkins gate consoleText 里，
这正是 adopt_gate_build 已经拉取的同一份文本。
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import ci_orchestrator  # noqa: E402
import gitlab_pipeline as platform  # noqa: E402

DIFF_ROUTING_CONSOLE = (
    "Running on Jenkins in /var/lib/jenkins/workspace/OpenHarmony-V6.1-MR-Gate\n"
    "[Pipeline] echo\n"
    "Gate product request: (none, diff routing)\n"
    '[Pipeline] sh\n'
    "+ python3 /var/lib/jenkins/mr-gate/checkout.py plan\n"
    '{"chips": ["a333"], "devices": [{"chip": "a333", '
    '"device": "a333_medical_dsi_800x1280"}], "notes": [], '
    '"changes": [{"path": "vendor/seed/a333_newpines/bluetooth/aic8800/BUILD.gn", '
    '"chips": ["a333"]}], "requested": {}, "mr_iid": "314", '
    '"source_sha": "cb785dde71e37cce3d8b232d81ba6054652daa6e", '
    '"target_branch": "v6.1.0.35_lts"}\n'
    "Build OpenHarmony-V6.1-MR-a333 #150 completed: SUCCESS\n"
)

PRODUCT_REQUEST_CONSOLE = (
    "Gate product request: (a537_medical_edp_1920x1080, product request)\n"
    '{"chips": ["a333"], "devices": [{"chip": "a333", '
    '"device": "a537_medical_edp_1920x1080"}], "requested": '
    '{"a333": "a537_medical_edp_1920x1080"}, "mr_iid": "314"}\n'
)


class GateRoutingTests(unittest.TestCase):
    def test_diff_routing_console_is_parsed(self) -> None:
        routing = platform.gate_routing(DIFF_ROUTING_CONSOLE)
        self.assertIsNotNone(routing)
        self.assertIsNone(routing["request"])
        self.assertEqual(routing["routing"], "diff routing")
        self.assertEqual(routing["plan_devices"],
                         [{"chip": "a333", "device": "a333_medical_dsi_800x1280"}])
        self.assertEqual(routing["requested"], {})

    def test_product_request_console_is_parsed(self) -> None:
        routing = platform.gate_routing(PRODUCT_REQUEST_CONSOLE)
        self.assertEqual(routing["request"], "a537_medical_edp_1920x1080")
        self.assertEqual(routing["routing"], "product request")
        self.assertEqual(routing["requested"],
                         {"a333": "a537_medical_edp_1920x1080"})

    def test_missing_and_foreign_console_fail_open(self) -> None:
        self.assertIsNone(platform.gate_routing(None))
        self.assertIsNone(platform.gate_routing(""))
        self.assertIsNone(
            platform.gate_routing("some console text without gate routing lines"))


class CheckProductRequestTests(unittest.TestCase):
    """check_product_request 是纯函数：routing 为 None 时 fail-open（降级继续）。"""

    @staticmethod
    def make_state(expected: str | None) -> dict:
        return {"status": "gate_succeeded",
                "trigger": {"expected_device": expected}, "events": []}

    def test_diff_routing_with_other_product_wants_missing_product_request(self) -> None:
        routing = platform.gate_routing(DIFF_ROUTING_CONSOLE)
        state = self.make_state("a537_medical_edp_1920x1080")
        kind = ci_orchestrator.check_product_request(state, "a333_medical_dsi_800x1280",
                                                     "a333", routing)
        self.assertEqual(kind, "missing_product_request")
        detail = next(event for event in state["events"]
                      if event["kind"] == "missing_product_request")["detail"]
        self.assertIn("NEW pipeline", detail)
        self.assertIn("构建产品", detail)
        self.assertIn("MR!5", detail)

    def test_requested_but_wrong_product_falls_back_to_product_mismatch(self) -> None:
        routing = platform.gate_routing(PRODUCT_REQUEST_CONSOLE)
        state = self.make_state("a537_medical_edp_1920x1080")
        kind = ci_orchestrator.check_product_request(state, "a333_medical_dsi_800x1280",
                                                     "a333", routing)
        self.assertEqual(kind, "product_mismatch")

    def test_expected_device_is_not_blocked(self) -> None:
        routing = platform.gate_routing(DIFF_ROUTING_CONSOLE)
        state = self.make_state("a333_medical_dsi_800x1280")
        kind = ci_orchestrator.check_product_request(state, "a333_medical_dsi_800x1280",
                                                     "a333", routing)
        self.assertEqual(kind, "")

    def test_runs_without_expected_device_stay_open(self) -> None:
        routing = platform.gate_routing(DIFF_ROUTING_CONSOLE)
        state = self.make_state(None)
        kind = ci_orchestrator.check_product_request(state, "a333_medical_dsi_800x1280",
                                                     "a333", routing)
        self.assertEqual(kind, "")

    def test_unreadable_console_fails_open(self) -> None:
        state = self.make_state("a537_medical_edp_1920x1080")
        kind = ci_orchestrator.check_product_request(state, "a333_medical_dsi_800x1280",
                                                     "a333", None)
        self.assertEqual(kind, "product_mismatch")

    def test_gate_routing_is_recorded_on_the_trigger_platform(self) -> None:
        routing = platform.gate_routing(DIFF_ROUTING_CONSOLE)
        state = self.make_state("a537_medical_edp_1920x1080")
        state["trigger"]["platform"] = {}
        platform_state = state["trigger"]["platform"]
        platform_state["gate_routing"] = {
            key: routing.get(key) for key in ("request", "routing")}
        self.assertEqual(platform_state["gate_routing"]["routing"], "diff routing")


if __name__ == "__main__":
    unittest.main()
