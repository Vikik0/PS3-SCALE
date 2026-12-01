#!/usr/bin/env python3
"""Re-verify a Phase 128 evidence bundle against the exact supplied source files."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tools.ps3mapi.build_runtime_evidence_bundle import build_runtime_evidence_bundle

COMPARE_FIELDS = (
    "schema_version",
    "phase",
    "bundle_id",
    "target",
    "session",
    "pad_probe_comparison",
    "input_probe_comparison",
    "campaign_player_pair_capture",
    "runtime_gate",
    "evidence_authenticity",
    "artifacts",
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_runtime_evidence_bundle(
    bundle_path: Path,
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
    campaign_player_capture: Path | None = None,
    max_session_gap_minutes: int = 1440,
) -> dict[str, Any]:
    """Rebuild the live evidence index in a temporary directory and compare it."""
    bundle_path = Path(bundle_path).resolve()
    if not bundle_path.is_file():
        raise FileNotFoundError(f"evidence bundle manifest was not found: {bundle_path}")
    try:
        stored = json.loads(bundle_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"evidence bundle manifest is not valid JSON: {exc}") from exc
    if not isinstance(stored, dict):
        raise ValueError("evidence bundle manifest root must be a JSON object")

    errors: list[str] = []
    if stored.get("status") != "PASS_SESSION_BUNDLE_INTEGRITY":
        errors.append("stored manifest is not marked PASS_SESSION_BUNDLE_INTEGRITY")
    if stored.get("evidence_authenticity") != "NOT_AUTHENTICATED_BY_THIS_TOOL":
        errors.append("stored manifest has an invalid evidence-authenticity boundary")
    stored_gate = stored.get("runtime_gate")
    if not isinstance(stored_gate, dict):
        errors.append("stored manifest runtime_gate must be a JSON object")
    elif (
        stored_gate.get("native_campaign_player_two_proven") is not False
        or stored_gate.get("player_two") != "NOT_PROVEN"
        or stored_gate.get("shared_interactions_ready") != "0/4"
    ):
        errors.append("stored manifest attempts to promote an unproven runtime gate")
    stored_artifacts = stored.get("artifacts")
    if not isinstance(stored_artifacts, list):
        errors.append("stored manifest artifacts must be a JSON array")

    with tempfile.TemporaryDirectory(prefix="ghosts-evidence-reverify-") as temp:
        current_path = Path(temp) / "reverified-bundle.json"
        try:
            current = build_runtime_evidence_bundle(
                campaign_self=campaign_self,
                campaign_dumps=campaign_dumps,
                multiplayer_self=multiplayer_self,
                multiplayer_dumps=multiplayer_dumps,
                campaign_metadata=campaign_metadata,
                multiplayer_metadata=multiplayer_metadata,
                campaign_pad_log=campaign_pad_log,
                multiplayer_pad_log=multiplayer_pad_log,
                campaign_input_log=campaign_input_log,
                multiplayer_input_log=multiplayer_input_log,
                campaign_player_capture=campaign_player_capture,
                max_session_gap_minutes=max_session_gap_minutes,
                output=current_path,
            )
        except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
            errors.append(f"current source files failed Phase 128 validation: {exc}")
            current = None

    mismatches: list[str] = []
    if current is not None:
        for field in COMPARE_FIELDS:
            if stored.get(field) != current.get(field):
                mismatches.append(field)
        if mismatches:
            errors.append("stored manifest differs from current source files in: " + ", ".join(mismatches))

    return {
        "schema_version": 1,
        "phase": 129,
        "title": "Runtime evidence bundle re-verification",
        "status": "PASS_BUNDLE_REVERIFICATION" if not errors else "FAIL_BUNDLE_REVERIFICATION",
        "bundle_id": stored.get("bundle_id"),
        "manifest_filename": bundle_path.name,
        "manifest_sha256": sha256_file(bundle_path),
        "current_source_validation_passed": current is not None,
        "artifact_index_matches": current is not None and stored.get("artifacts") == current.get("artifacts"),
        "session_and_diagnostics_match": current is not None and not mismatches,
        "mismatched_fields": mismatches,
        "artifact_count": len(stored_artifacts) if isinstance(stored_artifacts, list) else 0,
        "native_campaign_player_two_proven": False,
        "player_two": "NOT_PROVEN",
        "shared_interactions_ready": "0/4",
        "evidence_authenticity": "NOT_AUTHENTICATED_BY_THIS_TOOL",
        "errors": errors,
        "limitations": [
            "Re-verification confirms that the supplied files still match the stored hash index and Phase 128 checks.",
            "A manifest and SHA-256 hashes do not authenticate the operator, console, selected game mode, or capture source.",
            "A successful bundle re-verification does not prove native Campaign Player 2 or playable split-screen co-op.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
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
    parser.add_argument("--report", type=Path)
    args = parser.parse_args(argv)

    try:
        report = verify_runtime_evidence_bundle(
            args.bundle,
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
        )
        if args.report:
            report_path = args.report.resolve()
            protected = {Path(args.bundle).resolve()}
            protected.update(Path(value).resolve() for value in (
                args.campaign_self, args.multiplayer_self,
                args.campaign_metadata, args.multiplayer_metadata,
                args.campaign_pad_log, args.multiplayer_pad_log,
                args.campaign_input_log, args.multiplayer_input_log,
            ))
            protected.update(Path(value).resolve() for value in (
                args.campaign_dumps / "GHOSTS_TU116_CAMPAIGN_SEG0.bin",
                args.campaign_dumps / "GHOSTS_TU116_CAMPAIGN_SEG1.bin",
                args.multiplayer_dumps / "GHOSTS_TU116_MULTIPLAYER_SEG0.bin",
                args.multiplayer_dumps / "GHOSTS_TU116_MULTIPLAYER_SEG1.bin",
            ))
            if args.campaign_player_capture:
                protected.add(Path(args.campaign_player_capture).resolve())
            if report_path in protected:
                raise ValueError("verification report path must not overwrite the bundle or any source artifact")
            if report_path.exists():
                raise FileExistsError(f"verification report already exists: {report_path}")
            report_path.parent.mkdir(parents=True, exist_ok=True)
            temporary = report_path.with_name(report_path.name + ".tmp")
            temporary.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            os.replace(temporary, report_path)
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 2

    print(f"STATUS: {report['status']}")
    print(f"Bundle ID: {report['bundle_id']}")
    print(f"Artifacts rechecked: {report['artifact_count']}")
    print(f"Player 2: {report['player_two']}")
    if report["errors"]:
        for error in report["errors"]:
            print(f"ERROR: {error}")
    if args.report:
        print(f"Report: {args.report}")
    return 0 if report["status"] == "PASS_BUNDLE_REVERIFICATION" else 1


if __name__ == "__main__":
    raise SystemExit(main())
