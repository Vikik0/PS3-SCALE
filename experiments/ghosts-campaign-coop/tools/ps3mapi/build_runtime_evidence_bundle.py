#!/usr/bin/env python3
"""Build a session-bound, hash-indexed evidence bundle for Ghosts TU 1.16 captures.

This tool validates file identity and cross-artifact consistency. It does not
authenticate the operator, detect the selected game mode, or prove native Player 2.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tools.compare_pad_probe_logs import compare as compare_pad_logs
from tools.compare_pad_probe_logs import parse_log as parse_pad_log
from tools.compare_pad_input_probe_logs import compare as compare_input_logs
from tools.compare_pad_input_probe_logs import parse_log as parse_input_log
from tools.ps3mapi.validate_campaign_player_pair_capture import validate_capture
from tools.ps3mapi.verify_capture_metadata import (
    parse_metadata,
    sha256_file,
    verify_capture_metadata,
)

EXPECTED_SELF_NAMES = {
    "campaign": "default.self",
    "multiplayer": "default_mp.self",
}


def _require_file(path: Path, label: str) -> Path:
    path = Path(path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"{label} was not found: {path}")
    return path


def _require_directory(path: Path, label: str) -> Path:
    path = Path(path).resolve()
    if not path.is_dir():
        raise FileNotFoundError(f"{label} directory was not found: {path}")
    return path


def _session_id(metadata: dict[str, str], label: str) -> str:
    value = metadata.get("capture_session_id", "").strip().lower()
    if not value:
        raise ValueError(
            f"{label} metadata is missing capture_session_id; use one UUID v4 for both modes"
        )
    try:
        parsed = uuid.UUID(value)
    except (ValueError, AttributeError) as exc:
        raise ValueError(f"{label} capture_session_id must be a canonical UUID v4") from exc
    if parsed.version != 4 or str(parsed) != value:
        raise ValueError(f"{label} capture_session_id must be a canonical UUID v4")
    return value


def _capture_time(metadata: dict[str, str], label: str) -> datetime:
    try:
        return datetime.strptime(metadata["capture_date_local"], "%Y-%m-%d %H:%M:%S")
    except (KeyError, ValueError) as exc:
        raise ValueError(f"{label} capture_date_local must use YYYY-MM-DD HH:MM:SS") from exc


def _validate_pad_log(path: Path, expected_mode: str, label: str) -> dict[str, Any]:
    data = parse_pad_log(path)
    if data.get("mode") != expected_mode:
        raise ValueError(f"{label} Pad Probe log must be labelled {expected_mode}")
    if data.get("read_only") is not True:
        raise ValueError(f"{label} Pad Probe log must declare READ_ONLY=1")
    if data.get("mode_source") != "manual_mode_file":
        raise ValueError(f"{label} Pad Probe log must declare manual_mode_file mode source")
    if data.get("mode_label_is_operator_selected") is not True:
        raise ValueError(f"{label} Pad Probe mode label must be explicitly operator-selected")
    if data.get("capture_complete") is not True:
        raise ValueError(f"{label} Pad Probe log is incomplete or has integrity errors")
    return data


def _validate_input_log(path: Path, expected_mode: str, label: str) -> dict[str, Any]:
    data = parse_input_log(path)
    required = (
        data.get("probe_version") == 1,
        data.get("mode") == expected_mode,
        data.get("read_only") is True,
        data.get("mode_source") == "manual_mode_file",
        data.get("mode_label_is_operator_selected") is True,
        data.get("no_cell_pad_init_end") is True,
        data.get("no_game_memory_writes") is True,
        data.get("no_hooks") is True,
        data.get("finished") is True,
        data.get("capture_complete") is True,
    )
    if not all(required):
        raise ValueError(
            f"{label} DualShock Input Probe log must be a complete, read-only v1 "
            f"{expected_mode} capture with operator-selected mode metadata"
        )
    return data


def _artifact(path: Path, kind: str) -> dict[str, Any]:
    return {
        "kind": kind,
        "filename": path.name,
        "size_bytes": path.stat().st_size,
        "sha256": sha256_file(path),
    }


def build_runtime_evidence_bundle(
    *,
    campaign_self: Path,
    campaign_dumps: Path,
    multiplayer_self: Path,
    multiplayer_dumps: Path,
    campaign_metadata: Path,
    multiplayer_metadata: Path,
    campaign_pad_log: Path,
    multiplayer_pad_log: Path,
    campaign_input_log: Path,
    multiplayer_input_log: Path,
    output: Path,
    campaign_player_capture: Path | None = None,
    max_session_gap_minutes: int = 1440,
    overwrite: bool = False,
) -> dict[str, Any]:
    """Validate and index one Campaign/Multiplayer capture session."""
    if type(max_session_gap_minutes) is not int or max_session_gap_minutes < 1:
        raise ValueError("max_session_gap_minutes must be a positive integer")

    campaign_self = _require_file(campaign_self, "Campaign default.self")
    multiplayer_self = _require_file(multiplayer_self, "Multiplayer default_mp.self")
    campaign_dumps = _require_directory(campaign_dumps, "Campaign dump")
    multiplayer_dumps = _require_directory(multiplayer_dumps, "Multiplayer dump")
    campaign_metadata = _require_file(campaign_metadata, "Campaign capture metadata")
    multiplayer_metadata = _require_file(multiplayer_metadata, "Multiplayer capture metadata")
    campaign_pad_log = _require_file(campaign_pad_log, "Campaign Pad Probe log")
    multiplayer_pad_log = _require_file(multiplayer_pad_log, "Multiplayer Pad Probe log")
    campaign_input_log = _require_file(campaign_input_log, "Campaign DualShock Input Probe log")
    multiplayer_input_log = _require_file(multiplayer_input_log, "Multiplayer DualShock Input Probe log")
    output = Path(output).resolve()

    if campaign_self == multiplayer_self:
        raise ValueError("Campaign and Multiplayer SELF inputs must be different files")
    if campaign_dumps == multiplayer_dumps:
        raise ValueError("Campaign and Multiplayer dump directories must be different")
    if campaign_self.name.casefold() != EXPECTED_SELF_NAMES["campaign"]:
        raise ValueError("Campaign SELF filename must be default.self")
    if multiplayer_self.name.casefold() != EXPECTED_SELF_NAMES["multiplayer"]:
        raise ValueError("Multiplayer SELF filename must be default_mp.self")

    metadata_values = {
        "campaign": parse_metadata(campaign_metadata),
        "multiplayer": parse_metadata(multiplayer_metadata),
    }
    campaign_session = _session_id(metadata_values["campaign"], "Campaign")
    multiplayer_session = _session_id(metadata_values["multiplayer"], "Multiplayer")
    if campaign_session != multiplayer_session:
        raise ValueError("Campaign and Multiplayer capture_session_id values do not match")

    campaign_time = _capture_time(metadata_values["campaign"], "Campaign")
    multiplayer_time = _capture_time(metadata_values["multiplayer"], "Multiplayer")
    time_delta_seconds = abs((campaign_time - multiplayer_time).total_seconds())
    allowed_seconds = max_session_gap_minutes * 60
    if time_delta_seconds > allowed_seconds:
        raise ValueError(
            "Campaign and Multiplayer captures exceed the allowed session time window "
            f"({time_delta_seconds / 60:.1f} > {max_session_gap_minutes} minutes)"
        )

    campaign_meta_result = verify_capture_metadata(
        campaign_metadata,
        "campaign",
        campaign_dumps,
        pad_log=campaign_pad_log,
        pad_input_log=campaign_input_log,
    )
    multiplayer_meta_result = verify_capture_metadata(
        multiplayer_metadata,
        "multiplayer",
        multiplayer_dumps,
        pad_log=multiplayer_pad_log,
        pad_input_log=multiplayer_input_log,
    )

    campaign_pad = _validate_pad_log(campaign_pad_log, "CAMPAIGN", "Campaign")
    multiplayer_pad = _validate_pad_log(multiplayer_pad_log, "MULTIPLAYER", "Multiplayer")
    campaign_input = _validate_input_log(campaign_input_log, "CAMPAIGN", "Campaign")
    multiplayer_input = _validate_input_log(multiplayer_input_log, "MULTIPLAYER", "Multiplayer")

    pad_comparison = compare_pad_logs(campaign_pad, multiplayer_pad)
    input_comparison = compare_input_logs(campaign_input, multiplayer_input)

    artifact_paths: list[tuple[Path, str]] = [
        (campaign_self, "campaign_default_self"),
        (multiplayer_self, "multiplayer_default_mp_self"),
        (campaign_metadata, "campaign_capture_metadata"),
        (multiplayer_metadata, "multiplayer_capture_metadata"),
        (campaign_pad_log, "campaign_pad_probe_log"),
        (multiplayer_pad_log, "multiplayer_pad_probe_log"),
        (campaign_input_log, "campaign_dualshock_input_probe_log"),
        (multiplayer_input_log, "multiplayer_dualshock_input_probe_log"),
    ]
    for label, dump_dir, names in (
        ("campaign", campaign_dumps, ("GHOSTS_TU116_CAMPAIGN_SEG0.bin", "GHOSTS_TU116_CAMPAIGN_SEG1.bin")),
        ("multiplayer", multiplayer_dumps, ("GHOSTS_TU116_MULTIPLAYER_SEG0.bin", "GHOSTS_TU116_MULTIPLAYER_SEG1.bin")),
    ):
        for index, name in enumerate(names):
            artifact_paths.append((_require_file(dump_dir / name, f"{label} dump SEG{index}"), f"{label}_dump_segment_{index}"))

    player_capture_result: dict[str, Any] = {
        "status": "NOT_PROVIDED",
        "stable_pair_observation_validated": False,
        "independent_controller_behavior_validated": False,
        "camera_hud_runtime_behavior_validated": False,
        "native_campaign_player_two_proven": False,
        "evidence_authenticity": "NOT_AUTHENTICATED_BY_THIS_TOOL",
    }
    if campaign_player_capture is not None:
        campaign_player_capture = _require_file(campaign_player_capture, "Campaign native player-pair capture")
        try:
            capture_data = json.loads(campaign_player_capture.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(f"Campaign player-pair capture is not valid JSON: {exc}") from exc
        if not isinstance(capture_data, dict):
            raise ValueError("Campaign player-pair capture root must be a JSON object")
        if capture_data.get("capture_session_id") != campaign_session:
            raise ValueError("Campaign player-pair capture_session_id does not match the capture bundle")
        expected_self_hash = sha256_file(campaign_self)
        if capture_data.get("campaign_self_sha256", "").lower() != expected_self_hash:
            raise ValueError("Campaign player-pair capture is not bound to the supplied Campaign SELF SHA-256")
        player_validation = validate_capture(capture_data)
        if not player_validation.get("stable_pair_observation_validated"):
            raise ValueError("Campaign player-pair capture does not pass structural validation")
        player_capture_result = {
            "status": player_validation["status"],
            "capture_id": player_validation["capture_id"],
            "capture_sha256": sha256_file(campaign_player_capture),
            "stable_pair_observation_validated": player_validation["stable_pair_observation_validated"],
            "independent_controller_behavior_validated": player_validation["independent_controller_behavior_validated"],
            "camera_hud_runtime_behavior_validated": player_validation["camera_hud_runtime_behavior_validated"],
            "independent_camera_motion_validated": player_validation["independent_camera_motion_validated"],
            "independent_hud_prompt_behavior_validated": player_validation["independent_hud_prompt_behavior_validated"],
            "player_two_evidence_status": player_validation["player_two_evidence_status"],
            "evidence_authenticity": player_validation["evidence_authenticity"],
            "native_campaign_player_two_proven": False,
        }
        artifact_paths.append((campaign_player_capture, "campaign_player_pair_capture"))

    resolved_inputs = {path.resolve() for path, _ in artifact_paths}
    if output in resolved_inputs:
        raise ValueError("output path must be different from every input artifact")
    if output.exists() and not overwrite:
        raise FileExistsError(f"output already exists; pass --overwrite to replace it: {output}")

    artifacts = [_artifact(path, kind) for path, kind in artifact_paths]
    report = {
        "schema_version": 1,
        "phase": 128,
        "title": "Cross-mode runtime evidence bundle and session binding",
        "status": "PASS_SESSION_BUNDLE_INTEGRITY",
        "bundle_id": campaign_session,
        "target": {
            "title_id": "BLUS31270",
            "title_update": "01.16",
            "campaign_self": campaign_self.name,
            "multiplayer_self": multiplayer_self.name,
        },
        "session": {
            "capture_session_id": campaign_session,
            "campaign_capture_date_local": metadata_values["campaign"]["capture_date_local"],
            "multiplayer_capture_date_local": metadata_values["multiplayer"]["capture_date_local"],
            "absolute_capture_time_delta_minutes": round(time_delta_seconds / 60, 2),
            "max_allowed_time_delta_minutes": max_session_gap_minutes,
            "session_id_source": "operator_supplied_metadata",
            "session_id_authenticated": False,
        },
        "metadata_validation": {
            "campaign": campaign_meta_result,
            "multiplayer": multiplayer_meta_result,
            "both_profiles_match": True,
            "both_modes_match_their_metadata": True,
        },
        "pad_probe_comparison": {
            "status": pad_comparison["status"],
            "capture_complete_in_both_modes": pad_comparison["capture_complete_in_both_modes"],
            "capture_provenance_valid_in_both_modes": pad_comparison["capture_provenance_valid_in_both_modes"],
            "campaign_both_ports_simultaneously_seen": campaign_pad["both_controllers_simultaneously_seen"],
            "multiplayer_both_ports_simultaneously_seen": multiplayer_pad["both_controllers_simultaneously_seen"],
        },
        "input_probe_comparison": {
            "status": input_comparison["status"],
            "capture_complete_in_both_modes": input_comparison["capture_complete_in_both_modes"],
            "campaign_independent_input_observed": campaign_input["independent_input_observed"],
            "multiplayer_independent_input_observed": multiplayer_input["independent_input_observed"],
        },
        "campaign_player_pair_capture": player_capture_result,
        "runtime_gate": {
            "native_campaign_player_two_proven": False,
            "player_two": "NOT_PROVEN",
            "shared_interactions_ready": "0/4",
            "reason": "A hash-indexed bundle and operator-supplied observations do not authenticate a native Campaign Local Client.",
        },
        "evidence_authenticity": "NOT_AUTHENTICATED_BY_THIS_TOOL",
        "artifacts": artifacts,
        "limitations": [
            "The session UUID and selected game modes are operator-supplied and are not cryptographically authenticated.",
            "SHA-256 values identify the exact files included in this bundle; they do not prove who created the files or where the capture occurred.",
            "Pad Probe and DualShock Input Probe results concern controller-port visibility and input reads only.",
            "A structurally valid player-pair capture remains unauthenticated and cannot promote native Campaign Player 2 to proven.",
            "No retail EBOOT, SELF, FastFile, or original mission handler is modified by this tool.",
        ],
    }

    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_name(output.name + ".tmp")
    temporary.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(temporary, output)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign-self", type=Path, required=True)
    parser.add_argument("--campaign-dumps", type=Path, required=True)
    parser.add_argument("--multiplayer-self", type=Path, required=True)
    parser.add_argument("--multiplayer-dumps", type=Path, required=True)
    parser.add_argument("--campaign-metadata", type=Path, required=True)
    parser.add_argument("--multiplayer-metadata", type=Path, required=True)
    parser.add_argument("--campaign-pad-log", type=Path, required=True)
    parser.add_argument("--multiplayer-pad-log", type=Path, required=True)
    parser.add_argument("--campaign-input-log", type=Path, required=True)
    parser.add_argument("--multiplayer-input-log", type=Path, required=True)
    parser.add_argument("--campaign-player-capture", type=Path)
    parser.add_argument("--max-session-gap-minutes", type=int, default=1440)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)

    try:
        result = build_runtime_evidence_bundle(
            campaign_self=args.campaign_self,
            campaign_dumps=args.campaign_dumps,
            multiplayer_self=args.multiplayer_self,
            multiplayer_dumps=args.multiplayer_dumps,
            campaign_metadata=args.campaign_metadata,
            multiplayer_metadata=args.multiplayer_metadata,
            campaign_pad_log=args.campaign_pad_log,
            multiplayer_pad_log=args.multiplayer_pad_log,
            campaign_input_log=args.campaign_input_log,
            multiplayer_input_log=args.multiplayer_input_log,
            campaign_player_capture=args.campaign_player_capture,
            max_session_gap_minutes=args.max_session_gap_minutes,
            output=args.output,
            overwrite=args.overwrite,
        )
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 2

    print(f"STATUS: {result['status']}")
    print(f"Bundle ID: {result['bundle_id']}")
    print(f"Pad Probe: {result['pad_probe_comparison']['status']}")
    print(f"Input Probe: {result['input_probe_comparison']['status']}")
    print("Player 2: NOT_PROVEN")
    print(f"Report: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
