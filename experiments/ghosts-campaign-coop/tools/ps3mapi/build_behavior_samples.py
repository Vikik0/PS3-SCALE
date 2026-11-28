#!/usr/bin/env python3
"""Bind measured Campaign user-command/player observations to a read-only DualShock probe log."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tools.compare_pad_input_probe_logs import parse_log
from tools.ps3mapi.validate_campaign_player_pair_capture import validate_capture

EXPECTED_SAMPLE_COUNT = 30
EXPECTED_SAMPLE_PERIOD_MS = 1000
EXPECTED_MODE = "CAMPAIGN"
NEUTRAL_FIELDS = (
    "buttons", "norm_left_x", "norm_left_y", "norm_right_x",
    "norm_right_y", "l2_pressure", "r2_pressure",
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _load_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read JSON file {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"JSON root must be an object: {path}")
    return value


def _require_int(value: Any, name: str, minimum: int, maximum: int) -> int:
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f"{name} must be an integer in [{minimum}, {maximum}]")
    return value


def _validate_probe_log(path: Path) -> dict[str, Any]:
    try:
        probe = parse_log(Path(path))
    except OSError as exc:
        raise ValueError(f"cannot read DualShock input probe log: {exc}") from exc

    required_flags = (
        probe.get("probe_version") == 1,
        probe.get("mode") == EXPECTED_MODE,
        probe.get("read_only") is True,
        probe.get("mode_source") == "manual_mode_file",
        probe.get("mode_label_is_operator_selected") is True,
        probe.get("no_cell_pad_init_end") is True,
        probe.get("no_game_memory_writes") is True,
        probe.get("no_hooks") is True,
        probe.get("finished") is True,
    )
    if not all(required_flags):
        raise ValueError(
            "input probe must be a completed, read-only v1 Campaign log with "
            "operator-selected mode metadata and no game-memory writes/hooks"
        )
    calls = {item.strip() for item in str(probe.get("calls") or "").split(",")}
    if not {"cellPadGetInfo2", "cellPadGetData"}.issubset(calls):
        raise ValueError("input probe log does not declare both expected read-only pad calls")

    samples = probe.get("samples")
    if not isinstance(samples, dict) or sorted(samples) != list(range(EXPECTED_SAMPLE_COUNT)):
        raise ValueError("input probe must contain exactly 30 unique samples numbered 0 through 29")
    for key in (
        "sample_errors", "port_line_errors", "missing_samples", "out_of_range_samples",
        "missing_port_samples", "port_read_errors", "consistency_errors",
    ):
        if probe.get(key):
            raise ValueError(f"input probe log failed integrity checks: {key}")

    for index in range(EXPECTED_SAMPLE_COUNT):
        sample = samples[index]
        if sample.get("result") != "OK":
            raise ValueError(f"input probe sample {index} is not successful")
        if (sample.get("connected_mask", 0) & 0x03) != 0x03:
            raise ValueError(f"both controller ports must be connected in sample {index}")
        if (sample.get("valid_mask", 0) & 0x03) != 0x03:
            raise ValueError(f"both controller ports must have valid reads in sample {index}")
        if (sample.get("frame_connected_mask", 0) & 0x03) != 0x03:
            raise ValueError(f"both controller ports must be valid in the same input frame at sample {index}")
        if set(sample.get("ports", {})) != {"0", "1"}:
            raise ValueError(f"sample {index} must include both port records")
    return probe


def _neutral_port(port_data: dict[str, Any]) -> bool:
    return all(port_data.get(field) == 0 for field in NEUTRAL_FIELDS)


def build_behavior_capture(
    capture_data: dict[str, Any],
    input_log_path: Path,
    measurements_data: dict[str, Any],
    measurements_path: Path | None = None,
    require_camera_hud_runtime: bool = False,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Create validator-ready behavior_samples without inventing runtime values."""
    if not isinstance(capture_data, dict):
        raise ValueError("capture root must be an object")
    if capture_data.get("behavior_samples") not in (None, []):
        raise ValueError("input capture already contains behavior_samples; refusing to overwrite evidence")
    if not isinstance(measurements_data, dict) or measurements_data.get("schema_version") != 1:
        raise ValueError("measurements schema_version must be 1")
    if measurements_data.get("mode") != EXPECTED_MODE:
        raise ValueError("measurements mode must be CAMPAIGN")
    if measurements_data.get("sample_period_ms") != EXPECTED_SAMPLE_PERIOD_MS:
        raise ValueError("sample_period_ms must be 1000 for DualShock Input Probe v1")
    source_description = measurements_data.get("measurement_source")
    if not isinstance(source_description, str) or not source_description.strip() or "REPLACE" in source_description.upper():
        raise ValueError("measurement_source must describe the actual PS3 runtime measurement method")

    structural = validate_capture(capture_data)
    if not structural.get("stable_pair_observation_validated"):
        raise ValueError("base capture does not contain a stable native player pair")
    if not isinstance(capture_data.get("campaign_self_sha256"), str) or len(capture_data["campaign_self_sha256"]) != 64:
        raise ValueError("capture must be bound to the exact Campaign SELF SHA-256 before behavior intake")

    mapping = structural.get("best_pair_mapping")
    if not isinstance(mapping, list) or len(mapping) != 2:
        raise ValueError("base capture does not expose a two-player native mapping")
    entity_by_port = {row["controller_port"]: row["entity_id"] for row in mapping}
    if set(entity_by_port) != {0, 1}:
        raise ValueError("native pair mapping must map controller ports 0 and 1")

    probe_path = Path(input_log_path)
    probe = _validate_probe_log(probe_path)
    probe_hash = sha256_file(probe_path)
    measurement_hash = (
        sha256_file(Path(measurements_path))
        if measurements_path is not None
        else hashlib.sha256(
            json.dumps(measurements_data, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
    )

    measurements = measurements_data.get("measurements")
    if not isinstance(measurements, list) or len(measurements) < 2:
        raise ValueError("measurements must contain at least one isolation record for each controller port")

    seen_samples: set[int] = set()
    tested_ports: set[int] = set()
    behavior_samples = []
    binding_rows = []
    previous_sample = -1

    for index, measurement in enumerate(measurements):
        if not isinstance(measurement, dict):
            raise ValueError(f"measurement {index} must be an object")
        sample_index = _require_int(measurement.get("sample"), f"measurement {index} sample", 0, EXPECTED_SAMPLE_COUNT - 1)
        port = _require_int(measurement.get("controller_port"), f"measurement {index} controller_port", 0, 1)
        if sample_index in seen_samples:
            raise ValueError(f"input probe sample {sample_index} is reused; each measurement needs a unique sample")
        if sample_index <= previous_sample:
            raise ValueError("measurements must be ordered by strictly increasing input probe sample index")
        seen_samples.add(sample_index)
        previous_sample = sample_index

        usercmd_source = measurement.get("usercmd_source")
        if usercmd_source not in ("PS3MAPI", "GSC_PROBE", "OTHER_DOCUMENTED_RUNTIME_CAPTURE"):
            raise ValueError(f"measurement {index} usercmd_source must identify PS3MAPI, GSC_PROBE, or OTHER_DOCUMENTED_RUNTIME_CAPTURE")
        forwardmove = _require_int(measurement.get("input_forwardmove"), f"measurement {index} input_forwardmove", -127, 127)
        rightmove = _require_int(measurement.get("input_rightmove"), f"measurement {index} input_rightmove", -127, 127)
        if forwardmove == 0 and rightmove == 0:
            raise ValueError(f"measurement {index} has no measured user-command movement")

        sample = probe["samples"][sample_index]
        target = sample["ports"][str(port)]
        other_port = 1 - port
        other = sample["ports"][str(other_port)]
        if target["connected"] != 1 or target["read_error"] != 0:
            raise ValueError(f"controller port {port} is not readable at input sample {sample_index}")
        if target["norm_left_x"] == 0 and target["norm_left_y"] == 0:
            raise ValueError(f"controller port {port} has no left-stick movement at input sample {sample_index}")
        if not _neutral_port(other):
            raise ValueError(
                f"controller port {other_port} is not neutral during port {port} isolation sample {sample_index}"
            )

        controlled_id = measurement.get("controlled_entity_id")
        other_id = measurement.get("other_entity_id")
        expected_controlled = entity_by_port[port]
        expected_other = entity_by_port[other_port]
        if controlled_id != expected_controlled:
            raise ValueError(
                f"controller port {port} must control mapped entity {expected_controlled!r}, got {controlled_id!r}"
            )
        if other_id != expected_other:
            raise ValueError(
                f"other_entity_id must be mapped entity {expected_other!r}, got {other_id!r}"
            )
        players = measurement.get("players")
        if not isinstance(players, list) or len(players) != 2:
            raise ValueError(f"measurement {index} players must contain exactly two measured player records")

        timestamp_ms = sample_index * EXPECTED_SAMPLE_PERIOD_MS
        behavior = {
            "timestamp_ms": timestamp_ms,
            "controller_port": port,
            "input_buttons": target["buttons"],
            "input_forwardmove": forwardmove,
            "input_rightmove": rightmove,
            "controlled_entity_id": controlled_id,
            "other_entity_id": other_id,
            "controlled_origin_before": measurement.get("controlled_origin_before"),
            "controlled_origin_after": measurement.get("controlled_origin_after"),
            "other_origin_before": measurement.get("other_origin_before"),
            "other_origin_after": measurement.get("other_origin_after"),
            "players": players,
            "source_probe_sample": sample_index,
            "source_probe_mode": EXPECTED_MODE,
            "source_probe_version": 1,
            "source_probe_sha256": probe_hash,
            "usercmd_source": usercmd_source,
        }
        behavior_samples.append(behavior)
        tested_ports.add(port)
        binding_rows.append({
            "sample": sample_index,
            "timestamp_ms": timestamp_ms,
            "controller_port": port,
            "input_buttons": target["buttons"],
            "left_stick": [target["norm_left_x"], target["norm_left_y"]],
            "other_controller_neutral": True,
            "usercmd_source": usercmd_source,
        })

    if tested_ports != {0, 1}:
        raise ValueError("measurements must include isolated movement samples for both controller ports 0 and 1")

    result_capture = json.loads(json.dumps(capture_data))
    result_capture["behavior_samples"] = behavior_samples
    result_capture["behavior_input_binding"] = {
        "status": "PASS_INPUT_PROBE_CORRELATION",
        "probe_version": 1,
        "mode": EXPECTED_MODE,
        "sample_period_ms": EXPECTED_SAMPLE_PERIOD_MS,
        "input_probe_sample_count": EXPECTED_SAMPLE_COUNT,
        "input_probe_sha256": probe_hash,
        "measurements_sha256": measurement_hash,
        "measurement_source": source_description,
        "sample_bindings": binding_rows,
        "evidence_authenticity": "NOT_AUTHENTICATED_BY_THIS_TOOL",
        "timestamp_basis": "relative sample index multiplied by the probe's 1000 ms interval; not wall-clock time",
    }

    validation = validate_capture(result_capture)
    if not validation.get("independent_controller_behavior_validated"):
        reasons = validation.get("behavioral_evidence_validation", {}).get("errors", [])
        raise ValueError("behavioral controller validation failed: " + json.dumps(reasons, ensure_ascii=False))
    if not validation.get("camera_hud_ownership_and_viewports_validated"):
        reasons = validation.get("behavioral_evidence_validation", {}).get("errors", [])
        raise ValueError("camera/HUD/viewport validation failed: " + json.dumps(reasons, ensure_ascii=False))
    if require_camera_hud_runtime and not validation.get("camera_hud_runtime_behavior_validated"):
        details = validation.get("camera_hud_runtime_behavior_validation", {})
        raise ValueError("Phase 124 camera/HUD runtime validation failed: " + json.dumps(details, ensure_ascii=False))
    if validation.get("native_campaign_player_two_proven") is not False:
        raise ValueError("safety invariant failed: native Campaign Player 2 must remain NOT_PROVEN")

    summary = {
        "status": validation["behavioral_evidence_validation"]["status"],
        "input_probe_sha256": probe_hash,
        "measurements_sha256": measurement_hash,
        "sample_indices": [row["sample"] for row in binding_rows],
        "controller_ports_tested": validation["behavioral_evidence_validation"]["controller_ports_tested"],
        "camera_hud_ports_tested": validation["behavioral_evidence_validation"]["camera_hud_ports_tested"],
        "camera_hud_runtime_behavior_validated": validation["camera_hud_runtime_behavior_validated"],
        "independent_camera_motion_validated": validation["independent_camera_motion_validated"],
        "independent_hud_prompt_behavior_validated": validation["independent_hud_prompt_behavior_validated"],
        "evidence_authenticity": "NOT_AUTHENTICATED_BY_THIS_TOOL",
        "native_campaign_player_two_proven": False,
        "player_two_evidence_status": validation["player_two_evidence_status"],
    }
    return result_capture, summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", type=Path, required=True, help="stable native Campaign player-pair capture JSON")
    parser.add_argument("--input-log", type=Path, required=True, help="completed Campaign DualShock Input Probe v1 log")
    parser.add_argument("--measurements", type=Path, required=True, help="measured user-command/player observation JSON")
    parser.add_argument("--output", type=Path, required=True, help="new output capture path; source files are never overwritten")
    parser.add_argument("--require-camera-hud-runtime", action="store_true", help="also require Phase 124 camera-motion and HUD-prompt isolation measurements")
    args = parser.parse_args(argv)

    try:
        capture = _load_json(args.capture)
        measurements = _load_json(args.measurements)
        output = args.output.resolve()
        inputs = {args.capture.resolve(), args.input_log.resolve(), args.measurements.resolve()}
        if output in inputs:
            raise ValueError("output path must be different from all input paths")
        enriched, summary = build_behavior_capture(
            capture, args.input_log, measurements, args.measurements,
            require_camera_hud_runtime=args.require_camera_hud_runtime,
        )
        output.parent.mkdir(parents=True, exist_ok=True)
        temporary = output.with_name(output.name + ".tmp")
        temporary.write_text(json.dumps(enriched, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(temporary, output)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1

    print("PASS: behavior samples correlated to read-only Campaign input probe")
    print(json.dumps({"output": str(output), **summary}, ensure_ascii=False, indent=2))
    print("LIMIT: Player 2 remains NOT_PROVEN; input and measurement sources are not authenticated by this tool.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
