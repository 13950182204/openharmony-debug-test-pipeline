#!/usr/bin/env python3
"""One-shot device smoke evidence capture (read-only): no flashing, no app installation, no device settings changes.

For non-XTS loops (e.g. Bluetooth) on a smoke device to obtain verifiable evidence, the output directory can be
referenced directly by pipeline_state's `smokeEvidence`, and evidence.json provides a machine-readable summary:

    evidence.json
      serial / started_at / product (if --product is provided)
      checks.bt      hidumper BluetoothHost status + hilog count windows
      checks.display snapshot screenshot (relative filename)
      errors         list of checks that failed (empty means all succeeded)

Example (BT regression):
    smoke_capture.py --serial 150100424a4e4234520765692807890d \
        --checks bt,display --duration 20 --out ~/.dsh/smoke/<round>
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import phase3_runner as runner

DEFAULT_COUNT_PATTERNS = (
    "GapRecvLeExtendedAdvertisingReportEvent",
    "GapRecvLeAdvertisingReportEvent",
)
FATAL_PATTERN = "HdiInit|SIGTERM|FATAL"
REMOTE_HILOG = "/data/local/tmp/smoke_capture_hilog.txt"
REMOTE_SCREENSHOT = "/data/local/tmp/smoke_capture_screen.jpeg"


class SmokeError(RuntimeError):
    pass


def parse_bt_state(output: str) -> dict[str, str]:
    """hidumper -s BluetoothHost -a '-br' -> {"bt": "enabled", "ble": "enabled"}."""
    states = {}
    for key, field in (("bt", "Bt enable state"), ("ble", "Ble enable state")):
        match = re.search(re.escape(field) + r"\s*:\s*(\S+)", output)
        states[key] = match.group(1) if match else "unknown"
    return states


def capture_hilog_window(serial: str, duration: int, remote: str, local: Path) -> str:
    """Sample a bounded hilog window on the device and pull it back as text."""
    runner.shell(serial, f"timeout {int(duration)} hilog -x > {remote} 2>/dev/null",
                 timeout=int(duration) + 30, check=False)
    runner.shell(serial, f"ls -l {remote}", timeout=30, check=False)
    runner.hdc_file_recv(serial, remote, local, timeout=120)
    runner.shell(serial, f"rm -f {remote}", timeout=30, check=False)
    return local.read_text(encoding="utf-8", errors="replace")


def count_patterns(text: str, patterns: list[str]) -> dict[str, int]:
    return {pattern: len(re.findall(pattern, text, re.MULTILINE)) for pattern in patterns}


def capture_bt(serial: str, duration: int, patterns: list[str], out_dir: Path) -> dict:
    hidump = runner.shell(serial, "hidumper -s BluetoothHost -a '-br'", timeout=60,
                          check=False)
    states = parse_bt_state(hidump)
    hilog = capture_hilog_window(serial, duration, REMOTE_HILOG,
                                 out_dir / "hilog_window.log")
    counters = count_patterns(hilog, list(patterns) + [FATAL_PATTERN])
    return {
        "bt_state": states["bt"],
        "ble_state": states["ble"],
        "hilog_duration_s": duration,
        "counters": counters,
        "fatal_hits": counters.get(FATAL_PATTERN, 0),
        "hilog_file": "hilog_window.log",
    }


def capture_display(serial: str, out_dir: Path) -> dict:
    runner.shell(serial, f"snapshot_display -f {REMOTE_SCREENSHOT}", timeout=60, check=False)
    local = out_dir / "screen.jpeg"
    runner.hdc_file_recv(serial, REMOTE_SCREENSHOT, local, timeout=120)
    runner.shell(serial, f"rm -f {REMOTE_SCREENSHOT}", timeout=30, check=False)
    if not local.is_file():
        raise SmokeError("snapshot_display produced no local screenshot")
    return {"screenshot": local.name, "size": local.stat().st_size}


def collect(serial: str, checks: list[str], duration: int, patterns: list[str],
            out_dir: Path, product: str | None) -> dict:
    evidence: dict = {
        "serial": serial,
        "started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "checks": {},
        "errors": {},
    }
    if product:
        evidence["product"] = product
    if "bt" in checks:
        try:
            evidence["checks"]["bt"] = capture_bt(serial, duration, patterns, out_dir)
        except Exception as error:  # noqa: BLE001 - 单项失败不拖垮其余取证
            evidence["errors"]["bt"] = str(error)[:300]
    if "display" in checks:
        try:
            evidence["checks"]["display"] = capture_display(serial, out_dir)
        except Exception as error:  # noqa: BLE001
            evidence["errors"]["display"] = str(error)[:300]
    return evidence


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Capture read-only device smoke evidence (BT hilog counters + screenshot)")
    parser.add_argument("--serial", required=True, help="hdc target serial")
    parser.add_argument("--checks", default="bt,display",
                        help="comma-separated subset of bt,display")
    parser.add_argument("--duration", type=int, default=20,
                        help="hilog sampling window in seconds (default 20)")
    parser.add_argument("--count", action="append",
                        help="extra hilog regex to count; repeatable (defaults are the BLE "
                             "extended/legacy advertising report tags)")
    parser.add_argument("--product", help="optional gate product label recorded into evidence.json")
    parser.add_argument("--out", required=True, help="evidence output directory")
    args = parser.parse_args(argv)

    checks = [item.strip() for item in args.checks.split(",") if item.strip()]
    unknown = [item for item in checks if item not in ("bt", "display")]
    if unknown:
        print(f"error: unsupported checks: {unknown}", file=sys.stderr)
        return 2
    if args.duration < 1 or args.duration > 300:
        print("error: --duration must be within 1..300 seconds", file=sys.stderr)
        return 2
    patterns = list(dict.fromkeys(list(DEFAULT_COUNT_PATTERNS)
                                  + (args.count or [])))
    out_dir = Path(args.out).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.serial not in runner.listed_targets():
        print(f"error: target is not online in hdc list targets: {args.serial}",
              file=sys.stderr)
        return 2

    evidence = collect(args.serial, checks, args.duration, patterns, out_dir, args.product)
    evidence_path = out_dir / "evidence.json"
    evidence_path.write_text(json.dumps(evidence, ensure_ascii=False, indent=2),
                             encoding="utf-8")
    print(json.dumps({
        "evidence": str(evidence_path),
        "bt_state": evidence.get("checks", {}).get("bt", {}).get("bt_state"),
        "ble_state": evidence.get("checks", {}).get("bt", {}).get("ble_state"),
        "counters": evidence.get("checks", {}).get("bt", {}).get("counters"),
        "screenshot": evidence.get("checks", {}).get("display", {}).get("screenshot"),
        "errors": evidence.get("errors"),
    }, ensure_ascii=False, indent=2))
    return 0 if not evidence["errors"] else 1


if __name__ == "__main__":
    sys.exit(main())
