#!/usr/bin/env python3
"""Validate one Ghosts Pad Probe v4 log before advancing to the next capture step."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

try:
    from .compare_pad_probe_logs import _provenance_valid, parse_log
except ImportError:  # Direct execution from the packaged Tools directory.
    from compare_pad_probe_logs import _provenance_valid, parse_log

PASS_STATUS = "BOTH_CONTROLLERS_SIMULTANEOUSLY_VISIBLE"


def analyze(capture: dict, expected_mode: str) -> dict:
    expected_mode = expected_mode.upper()
    if expected_mode not in ("CAMPAIGN", "MULTIPLAYER"):
        raise ValueError("expected_mode must be CAMPAIGN or MULTIPLAYER")

    if capture.get("mode") != expected_mode:
        status = "INCONCLUSIVE_MODE_LABEL_MISMATCH"
    elif capture.get("capture_complete") is not True:
        status = "INCONCLUSIVE_INCOMPLETE_CAPTURE"
    elif not _provenance_valid(capture, expected_mode):
        status = "INCONCLUSIVE_UNVERIFIED_CAPTURE_METADATA"
    elif capture.get("both_controllers_simultaneously_seen") is not True:
        status = "SECOND_CONTROLLER_NOT_VISIBLE_SIMULTANEOUSLY"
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
        "sample_count": len(capture.get("samples", [])),
        "error_count": len(capture.get("errors", [])),
        "missing_valid_checkpoints": capture.get("missing_valid_checkpoints", []),
        "duplicate_sample_indices": capture.get("duplicate_sample_indices", []),
        "out_of_range_sample_indices": capture.get("out_of_range_sample_indices", []),
        "port0_seen": capture.get("port0_seen", False),
        "port1_seen": capture.get("port1_seen", False),
        "both_controllers_simultaneously_seen": capture.get(
            "both_controllers_simultaneously_seen", False
        ),
        "simultaneous_samples": capture.get("simultaneous_samples", []),
        "interpretation_limit": (
            "A PASS proves only that the PS3 pad subsystem reported ports 0 and 1 connected "
            "in the same successful sample for the operator-selected mode. It does not prove "
            "a second native Local Client, Campaign player entity, independent input command, "
            "camera, HUD, or playable co-op. The mode label is not auto-detected."
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path, help="single Pad Probe v4 log")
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
            f"errors={result['error_count']}, simultaneous_samples={result['simultaneous_samples']}"
        )
        print(result["interpretation_limit"])
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
