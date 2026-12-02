#!/usr/bin/env python3
"""Derive the gate build product (`<cpu>_<variant>`) of a live OpenHarmony DUT.

为什么要这个脚本：门禁构建哪个产品（`DEVICE`）必须与冒烟/回归设备一致，而"这台设备对应
哪个产品"过去只能靠人工看板子。设备事实是可读的（`/proc/device-tree`、`/sys/class/drm`、
`/proc/cmdline`、`/proc/bus/input/devices`），产品候选就是源码树里
`device/board/seed/a333_newpines/bootloader/<cpu>/configs/` 的目录名。

只读：不刷机、不装包、不改设备。输出 JSON，供 MR 纪要的 `构建产品:` 行、phase3 profile 的
`hardware_compatibility` 与 `ci_orchestrator.py observe --expected-device` 使用。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

BOARD_ROOT = Path("device/board/seed/a333_newpines/bootloader")
CONNECTOR = re.compile(r"^card[0-9]+-(?P<iface>DSI|eDP|HDMI-A)-[0-9]+$")
IFACE_KEY = {"DSI": "dsi", "eDP": "edp", "HDMI-A": "hdmi"}


class FactsError(RuntimeError):
    pass


def shell(serial: str, command: str) -> str:
    import phase3_runner as runner

    return runner.shell(serial, command, check=False)


def online_serials() -> set[str]:
    import phase3_runner as runner

    return runner.listed_targets()


def display_connector(serial: str) -> tuple[str, str, list[str]]:
    """Return (connector, status, modes) for the connected display, if any."""
    listing = shell(serial, "ls /sys/class/drm")
    found: list[tuple[str, str, list[str]]] = []
    for name in listing.split():
        if CONNECTOR.fullmatch(name) is None:
            continue
        status = shell(serial, f"cat /sys/class/drm/{name}/status").strip()
        modes = [line.strip() for line in
                 shell(serial, f"cat /sys/class/drm/{name}/modes").splitlines() if line.strip()]
        found.append((name, status, modes))
    for item in found:
        if item[1] == "connected" and item[2]:
            return item
    if not found:
        raise FactsError("No display connector under /sys/class/drm")
    raise FactsError("No connected display with modes: "
                     + ", ".join(f"{name}={status}" for name, status, _ in found))


def panel_identity(serial: str) -> dict[str, str]:
    """DSI panels expose an init sequence; eDP panels expose a compatible string."""
    raw = shell(serial, "od -An -tx1 /proc/device-tree/panel_0@0/panel-init-sequence")
    panel_hex = "".join(raw.split()).lower()
    if re.fullmatch(r"[0-9a-f]+", panel_hex or ""):
        return {"panel_init_hex": panel_hex}
    compatible = shell(serial, "tr -d '\\0' < /proc/device-tree/edp_panel/compatible").strip()
    if compatible:
        return {"panel_compatible": compatible}
    raise FactsError("No panel fingerprint (neither panel_0@0/panel-init-sequence nor "
                     "edp_panel/compatible is readable)")


def variants_for(repo_dir: Path | None, cpu: str) -> list[str]:
    if repo_dir is None:
        return []
    configs = Path(repo_dir) / BOARD_ROOT / cpu / "configs"
    if not configs.is_dir():
        return []
    return sorted(item.name for item in configs.iterdir()
                  if item.is_dir() and item.name != "default")


def select_product(candidates: list[str], resolution: str, connector: str,
                   explicit: str | None) -> str:
    """Pick the single product a device maps to; never guess between two configs."""
    if explicit:
        if candidates and explicit not in candidates:
            raise FactsError(f"--product {explicit!r} is not a config directory of this CPU: "
                             + ", ".join(candidates))
        return explicit
    if len(candidates) == 1:
        return candidates[0]
    raise FactsError(
        f"{len(candidates)} product candidates match {resolution} on {connector}: "
        + (", ".join(candidates) or "(none)")
        + "; pass --repo-dir pointing at the source tree or --product explicitly")


def candidates_for(variants: list[str], resolution: str, connector: str) -> list[str]:
    iface = IFACE_KEY.get(CONNECTOR.fullmatch(connector).group("iface"), "")
    matched = [name for name in variants if resolution in name and iface in name]
    if matched:
        return matched
    return [name for name in variants if resolution in name]


def collect(serial: str, repo_dir: Path | None, explicit: str | None) -> dict:
    if serial not in online_serials():
        raise FactsError(f"Target is not online in hdc list targets: {serial}")
    compatible = shell(serial, "cat /proc/device-tree/compatible | tr '\\0' ' '").strip()
    cpu = next((part.split(",", 1)[1] for part in compatible.split()
                if part.startswith("allwinner,")), "")
    if not cpu or not re.fullmatch(r"[a-z0-9]+", cpu):
        raise FactsError(f"Cannot read the AllWinner CPU from compatible: {compatible!r}")
    soc = shell(serial, "cat /proc/device-tree/model | tr -d '\\0'").strip()
    connector, status, modes = display_connector(serial)
    cmdline = shell(serial, "cat /proc/cmdline")
    dram = re.search(r"(?:^|\s)androidboot\.dramsize=(\d+)(?:\s|$)", cmdline)
    touches = re.findall(r'^N: Name="([^"]+)"', shell(serial, "cat /proc/bus/input/devices"),
                         re.MULTILINE)
    panel = panel_identity(serial)
    variants = variants_for(repo_dir, cpu)
    candidates = candidates_for(variants, modes[0], connector)
    products = [cpu + "_" + name for name in candidates]
    product = select_product(products, modes[0], connector,
                             cpu + "_" + explicit if explicit else None)
    return {
        "serial": serial,
        "compatible": compatible,
        "cpu": cpu,
        "soc": soc,
        "connector": connector,
        "display_status": status,
        "display_modes": modes,
        "touch": touches,
        "dram_mb": dram.group(1) if dram else None,
        "panel": panel,
        "repo_dir": str(repo_dir) if repo_dir else None,
        "candidates": products,
        "product": product,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Derive the gate build product (<cpu>_<variant>) of a live DUT (read only)")
    parser.add_argument("--serial", required=True, help="hdc target serial")
    parser.add_argument("--repo-dir", default=None,
                        help="OpenHarmony source tree holding device/board/seed/a333_newpines")
    parser.add_argument("--product", default=None,
                        help="explicit <cpu>_<variant> when several configs match")
    args = parser.parse_args(argv)
    repo_dir = Path(args.repo_dir).expanduser().resolve() if args.repo_dir else None
    if repo_dir is not None and not repo_dir.is_dir():
        print(f"error: --repo-dir is not a directory: {repo_dir}", file=sys.stderr)
        return 2
    explicit = None
    if args.product:
        if not re.fullmatch(r"[a-z0-9]+_[a-z0-9][a-z0-9_]*", args.product):
            print(f"error: invalid --product: {args.product}", file=sys.stderr)
            return 2
        explicit = args.product.split("_", 1)[1]
    try:
        print(json.dumps(collect(args.serial, repo_dir, explicit), ensure_ascii=False, indent=2))
    except (FactsError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
