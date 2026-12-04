#!/usr/bin/env python3
"""Validate one Ghosts DualShock Input Probe v1 log before advancing to Multiplayer."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
try:
    from .compare_pad_input_probe_logs import parse_log
except ImportError:
    from compare_pad_input_probe_logs import parse_log

PASS_STATUS = "INDEPENDENT_PORT_INPUT_OBSERVED"

def analyze(capture: dict, expected_mode: str) -> dict:
    expected_mode = expected_mode.upper()
    if expected_mode not in ("CAMPAIGN", "MULTIPLAYER"):
        raise ValueError("expected_mode must be CAMPAIGN or MULTIPLAYER")
    if capture.get("mode") != expected_mode:
        status = "INCONCLUSIVE_MODE_LABEL_MISMATCH"
    elif capture.get("capture_complete") is not True:
        status = "INCONCLUSIVE_INCOMPLETE_OR_UNVERIFIED_INPUT_CAPTURE"
    elif capture.get("both_ports_simultaneously_connected") is not True:
        status = "BOTH_PORTS_NOT_SIMULTANEOUSLY_CONNECTED"
    elif not all(capture.get("port_button_activity", {}).get(port) is True for port in ("0", "1")):
        status = "BUTTON_ACTIVITY_MISSING_ON_ONE_OR_BOTH_PORTS"
    elif capture.get("independent_input_observed") is not True:
        status = "INDEPENDENT_INPUT_NOT_PROVEN_SIMULTANEOUSLY"
    else:
        status = PASS_STATUS
    return {
        "status": status,
        "passed": status == PASS_STATUS,
        "expected_mode": expected_mode,
        "observed_mode": capture.get("mode"),
        "mode_source": capture.get("mode_source"),
        "mode_label_is_operator_selected": capture.get("mode_label_is_operator_selected"),
        "probe_version": capture.get("probe_version"),
        "read_only": capture.get("read_only"),
        "finished": capture.get("finished"),
        "capture_complete": capture.get("capture_complete"),
        "sample_count": len(capture.get("samples", {})),
        "simultaneous_samples": capture.get("simultaneous_samples", []),
        "port_button_activity": capture.get("port_button_activity", {"0": False, "1": False}),
        "independent_button_samples": capture.get("independent_button_samples", []),
        "sample_errors": capture.get("sample_errors", []),
        "port_line_errors": capture.get("port_line_errors", []),
        "consistency_errors": capture.get("consistency_errors", []),
        "interpretation_limit": (
            "A PASS proves only that cellPadGetData returned distinct button states for ports 0 and 1 "
            "during simultaneous samples in the operator-selected mode. It does not prove that Ghosts "
            "created a second native Local Client, Campaign player entity, independent command stream, "
            "camera, HUD, or playable co-op. The mode label is not auto-detected."
        ),
    }

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path, help="single DualShock Input Probe v1 log")
    parser.add_argument("--mode", required=True, choices=("CAMPAIGN", "MULTIPLAYER"))
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    if not args.log.is_file():
        parser.error(f"log file not found: {args.log}")
    result = analyze(parse_log(args.log), args.mode)
    rendered = json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    if args.json:
        print(rendered)
    else:
        print(f"STATUS: {result['status']}")
        print(
            f"mode={result['observed_mode']}, samples={result['sample_count']}, "
            f"simultaneous_samples={result['simultaneous_samples']}, "
            f"independent_button_samples={result['independent_button_samples']}"
        )
        print(result["interpretation_limit"])
    return 0 if result["passed"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
