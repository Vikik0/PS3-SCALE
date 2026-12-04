#!/usr/bin/env python3
"""Verify that session rebind clears transient ownership but preserves mission progress."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any


FUNCTIONS = (
    "ghc_campaign_event_lock_init",
    "ghc_campaign_event_lock_complete_table_is_valid",
    "ghc_campaign_event_lock_recover_transient_state",
    "ghc_campaign_event_lock_abort_slot",
    "ghc_campaign_event_lock_clear_active",
    "ghc_campaign_event_lock_reset",
    "ghc_campaign_drill_state_init",
    "ghc_campaign_drill_abort_slot",
    "ghc_campaign_invalidate_local_session",
    "ghc_campaign_bind_native_local_pair",
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def extract_function(source: str, name: str) -> str:
    match = re.search(rf"(?m)^\s*{re.escape(name)}\s*\([^)]*\)\s*\{{", source)
    if not match:
        raise ValueError(f"required rebind-persistence GSC function is missing: {name}")
    opening = source.find("{", match.start())
    depth = 0
    for index in range(opening, len(source)):
        if source[index] == "{":
            depth += 1
        elif source[index] == "}":
            depth -= 1
            if depth == 0:
                return source[opening + 1:index]
    raise ValueError(f"rebind-persistence GSC function has an unclosed body: {name}")


def audit_progress_persistence(
    source: str,
    *,
    phase85: dict[str, Any],
    phase135: dict[str, Any],
    source_path: str = "client/ps3/gsc/ghc_campaign_local_session.gsc",
    source_sha256: str | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    errors: list[str] = []
    bodies: dict[str, str] = {}
    for name in FUNCTIONS:
        try:
            bodies[name] = extract_function(source, name)
        except ValueError as exc:
            errors.append(str(exc))

    event_init = bodies.get("ghc_campaign_event_lock_init", "")
    event_abort = bodies.get("ghc_campaign_event_lock_abort_slot", "")
    event_clear = bodies.get("ghc_campaign_event_lock_clear_active", "")
    event_reset = bodies.get("ghc_campaign_event_lock_reset", "")
    drill_init = bodies.get("ghc_campaign_drill_state_init", "")
    drill_abort = bodies.get("ghc_campaign_drill_abort_slot", "")
    invalidate = bodies.get("ghc_campaign_invalidate_local_session", "")
    bind = bodies.get("ghc_campaign_bind_native_local_pair", "")

    event_complete_valid = bodies.get("ghc_campaign_event_lock_complete_table_is_valid", "")
    event_recover = bodies.get("ghc_campaign_event_lock_recover_transient_state", "")
    if "return ghc_campaign_event_lock_state_is_valid();" not in event_init:
        errors.append("event-lock initialization must preserve an already-valid state")
    if "return ghc_campaign_event_lock_recover_transient_state();" not in event_init:
        errors.append("event-lock initialization must recover transient corruption")
    if "ghc_campaign_event_lock_complete_table_is_valid()" not in event_recover:
        errors.append("transient recovery must validate completion history before reinitializing locks")
    if "level.ghc_campaign_event_lock_complete" in event_recover:
        errors.append("transient recovery must never mutate completed mission progress")
    if not _contains_before(
        event_recover,
        "ghc_campaign_event_lock_complete_table_is_valid()",
        "level.ghc_campaign_event_lock_owner = [];",
    ):
        errors.append("transient recovery must validate completion history before clearing owners")
    if "level.ghc_campaign_event_lock_complete[var_0] != 0" not in event_complete_valid or "level.ghc_campaign_event_lock_complete[var_0] != 1" not in event_complete_valid:
        errors.append("completion table must contain exact numeric booleans before recovery")
    if "level.ghc_campaign_event_lock_complete[var_0] = 0" in event_abort or "level.ghc_campaign_event_lock_complete[var_0] = 1" in event_abort:
        errors.append("event abort must clear transient ownership without changing completion state")
    if "ghc_campaign_event_lock_abort_slot( 0 )" not in event_clear or "ghc_campaign_event_lock_abort_slot( 1 )" not in event_clear:
        errors.append("clear-active must abort transient ownership for both player slots")
    if "level.ghc_campaign_event_lock_complete" in event_clear:
        errors.append("clear-active must preserve the mission event completion table")

    if "level.ghc_campaign_event_lock_complete[event_id] = 0" not in event_reset:
        errors.append("explicit event reset must be the path that clears a completed event")
    if not _contains_before(
        event_reset,
        "level.ghc_campaign_event_lock_owner[event_id] != -1",
        "level.ghc_campaign_event_lock_complete[event_id] = 0",
    ):
        errors.append("event reset must refuse while the event still has an owner")
    if "level.ghc_campaign_event_lock_active[0] == event_id" not in event_reset or "level.ghc_campaign_event_lock_active[1] == event_id" not in event_reset:
        errors.append("event reset must refuse while either player slot still owns the event")

    if not _contains_before(drill_init, "return;", "level.ghc_campaign_drill_owner_0 = -1"):
        errors.append("drill-state reinitialization must preserve existing completion state")
    if "level.ghc_campaign_drill_complete_0 =" in drill_abort or "level.ghc_campaign_drill_complete_1 =" in drill_abort:
        errors.append("drill abort must clear active ownership without changing drill completion flags")

    if "ghc_campaign_event_lock_clear_active()" not in invalidate:
        errors.append("session invalidation must clear transient event/resource leases")
    if "ghc_campaign_drill_abort_slot( 0 )" not in invalidate or "ghc_campaign_drill_abort_slot( 1 )" not in invalidate:
        errors.append("session invalidation must abort transient drill state for both player slots")
    if "level.ghc_campaign_event_lock_complete" in invalidate:
        errors.append("session invalidation must not reset mission event completion")
    if "level.ghc_campaign_drill_complete_0 =" in invalidate or "level.ghc_campaign_drill_complete_1 =" in invalidate:
        errors.append("session invalidation must not reset drill completion")
    if not _contains_before(bind, "ghc_campaign_event_lock_init()", "level.ghc_campaign_session_ready = 1"):
        errors.append("native pair rebind must restore the lock API before session readiness")
    if not _contains_before(bind, "ghc_campaign_drill_state_init()", "level.ghc_campaign_session_ready = 1"):
        errors.append("native pair rebind must restore drill state before session readiness")

    if phase85.get("status") != "REUSABLE_CAMPAIGN_EVENT_LOCK_BUILT_AND_PINNED":
        errors.append("Phase 85 event-lock API is not in its expected built-and-pinned state")
    if phase135.get("status") != "NATIVE_PAIR_BINDING_CONTRACT_VALIDATED_NOT_PROVEN":
        errors.append("Phase 135 native pair binding contract is not in its expected state")
    if phase135.get("runtime_boundary", {}).get("native_campaign_player_two_proven") is not False:
        errors.append("Phase 135 must keep native Campaign Player 2 NOT_PROVEN")

    plan = {
        "schema_version": 1,
        "phase": 136,
        "title": "Session rebind transient-state cleanup and mission-progress persistence",
        "status": "REBIND_PROGRESS_PERSISTENCE_VALIDATED_NOT_PROVEN" if not errors else "FAIL",
        "source": {
            "path": source_path,
            "sha256": source_sha256,
            "original_mission_handlers_modified": False,
        },
        "persistence_contract": {
            "event_completion_survives_valid_event_lock_reinit": True,
            "event_abort_clears_owner_and_active_slot_only": True,
            "clear_active_aborts_both_slots_without_resetting_completion": True,
            "explicit_event_reset_is_required_to_clear_completion": True,
            "event_reset_rejects_active_owner_or_slot": True,
            "drill_completion_survives_reinit": True,
            "drill_abort_clears_active_owner_only": True,
            "session_invalidation_clears_transient_event_and_drill_ownership": True,
            "session_invalidation_preserves_event_and_drill_completion": True,
            "rebind_initializes_both_apis_before_ready": True,
        },
        "helper_checks": {
            "event_lock_reinit_preserves_completion": not any("event-lock reinitialization" in error or "transient recovery" in error for error in errors),
            "event_abort_preserves_completion": not any("event abort" in error for error in errors),
            "clear_active_aborts_both_slots_and_preserves_completion": not any("clear-active" in error for error in errors),
            "explicit_reset_is_the_only_completion_clear_path": not any("event reset" in error for error in errors),
            "drill_reinit_and_abort_preserve_completion": not any("drill-state" in error or "drill abort" in error for error in errors),
            "session_invalidation_clears_only_transient_state": not any("session invalidation" in error for error in errors),
            "rebind_initializes_apis_before_ready": not any("native pair rebind" in error for error in errors),
        },
        "runtime_boundary": {
            "physical_ps3_tested": False,
            "native_campaign_player_two_proven": False,
            "player_two": "NOT_PROVEN",
            "shared_interactions_ready": "0/4",
            "mission_handler_patch_authorized": False,
        },
        "limitations": [
            "This phase audits source-level persistence semantics only; it does not prove mission progress persistence in a live Campaign session.",
            "A controller disconnect/reconnect test on physical PS3 is still required.",
            "Original mission handlers remain unchanged and unwired.",
            "Native Campaign Player 2 remains NOT_PROVEN.",
        ],
    }
    validation = {
        "schema_version": 1,
        "phase": 136,
        "title": "Rebind progress persistence validation",
        "status": "PASS_REBIND_PROGRESS_PERSISTENCE_NOT_PROVEN" if not errors else "FAIL",
        "checks": plan["helper_checks"],
        "errors": errors,
    }
    return plan, validation


def _contains_before(body: str, first: str, second: str) -> bool:
    a = body.find(first)
    b = body.find(second)
    return a >= 0 and b >= 0 and a < b


def _reports_dir(root: Path) -> Path:
    lower = Path(root) / "reports"
    upper = Path(root) / "Reports"
    return lower if lower.is_dir() else upper if upper.is_dir() else lower


def _gsc_source_path(root: Path) -> Path:
    candidates = (
        Path(root) / "client" / "ps3" / "gsc" / "ghc_campaign_local_session.gsc",
        Path(root) / "Experimental_GSC_Not_Installed" / "ghc_campaign_local_session.gsc",
    )
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return candidates[0]


def load_inputs(project_root: Path) -> tuple[dict[str, Any], dict[str, Any], str, Path]:
    root = Path(project_root)
    reports = _reports_dir(root)
    source_path = _gsc_source_path(root)
    return (
        json.loads((reports / "PHASE85_EVENT_LOCK_API.json").read_text(encoding="utf-8")),
        json.loads((reports / "PHASE135_NATIVE_PAIR_BINDING_PLAN.json").read_text(encoding="utf-8")),
        source_path.read_text(encoding="utf-8"),
        source_path,
    )


def _write_json(path: Path, data: dict[str, Any], overwrite: bool) -> None:
    path = Path(path).resolve()
    if path.exists() and not overwrite:
        raise FileExistsError(f"output already exists; pass --overwrite to replace it: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def main(argv: list[str] | None = None) -> int:
    default_root = Path(__file__).resolve().parents[1]
    reports = _reports_dir(default_root)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=default_root)
    parser.add_argument("--plan-output", type=Path, default=reports / "PHASE136_REBIND_PROGRESS_PERSISTENCE_PLAN.json")
    parser.add_argument("--validation-output", type=Path, default=reports / "PHASE136_VALIDATION.json")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    try:
        phase85, phase135, source, source_path = load_inputs(args.project_root)
        plan, validation = audit_progress_persistence(
            source,
            phase85=phase85,
            phase135=phase135,
            source_path="client/ps3/gsc/ghc_campaign_local_session.gsc",
            source_sha256=sha256_file(source_path),
        )
        if validation["status"] == "PASS_REBIND_PROGRESS_PERSISTENCE_NOT_PROVEN":
            _write_json(args.plan_output, plan, args.overwrite)
        _write_json(args.validation_output, validation, args.overwrite)
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        print(f"FAIL: {exc}")
        return 2
    print(f"Plan: {plan['status']}")
    print(f"Validation: {validation['status']}")
    print("Mission progress reset: explicit event reset only")
    print("Native Campaign Player 2: NOT_PROVEN")
    for error in validation["errors"]:
        print(f"ERROR: {error}")
    return 0 if validation["status"] == "PASS_REBIND_PROGRESS_PERSISTENCE_NOT_PROVEN" else 1


if __name__ == "__main__":
    raise SystemExit(main())
