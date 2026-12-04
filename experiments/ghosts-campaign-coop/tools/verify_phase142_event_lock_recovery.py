#!/usr/bin/env python3
"""Audit Campaign event-lock recovery while preserving completed mission events."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
from typing import Any

from tools.verify_phase136_rebind_progress_persistence import extract_function

FUNCTIONS = (
    "ghc_campaign_event_lock_complete_table_is_valid",
    "ghc_campaign_event_lock_recover_transient_state",
    "ghc_campaign_event_lock_init",
    "ghc_campaign_event_lock_clear_active",
)

def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def audit_event_lock_recovery(source: str, *, source_path: str = "client/ps3/gsc/ghc_campaign_local_session.gsc", source_sha256: str | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
    errors: list[str] = []
    bodies: dict[str, str] = {}
    for name in FUNCTIONS:
        try:
            bodies[name] = extract_function(source, name)
        except ValueError as exc:
            errors.append(str(exc))
    complete = bodies.get("ghc_campaign_event_lock_complete_table_is_valid", "")
    recover = bodies.get("ghc_campaign_event_lock_recover_transient_state", "")
    init = bodies.get("ghc_campaign_event_lock_init", "")
    clear = bodies.get("ghc_campaign_event_lock_clear_active", "")
    if "level.ghc_campaign_event_lock_complete.size != 16" not in complete:
        errors.append("completion-table validator must require exactly 16 entries")
    if "level.ghc_campaign_event_lock_complete[var_0] != 0" not in complete or "level.ghc_campaign_event_lock_complete[var_0] != 1" not in complete:
        errors.append("completion-table validator must accept only exact numeric booleans")
    if "ghc_campaign_event_lock_complete_table_is_valid()" not in recover:
        errors.append("transient recovery must validate the durable completion table before mutation")
    if "level.ghc_campaign_event_lock_complete" in recover:
        errors.append("transient recovery must never replace or mutate completed mission progress")
    for token in ("level.ghc_campaign_event_lock_owner = [];","level.ghc_campaign_event_lock_active = [];","level.ghc_campaign_event_lock_resource_owner = [];","level.ghc_campaign_event_lock_resource_event = [];","return ghc_campaign_event_lock_state_is_valid();"):
        if token not in recover:
            errors.append(f"transient recovery is missing required initialization: {token}")
    if not (recover.find("ghc_campaign_event_lock_complete_table_is_valid()") < recover.find("level.ghc_campaign_event_lock_owner = [];")):
        errors.append("recovery must validate completion history before resetting transient arrays")
    if "return ghc_campaign_event_lock_recover_transient_state();" not in init:
        errors.append("event-lock init must recover invalid transient state without resetting progress")
    if not (init.find("if ( !isdefined( level.ghc_campaign_event_lock_complete ) )") < init.find("level.ghc_campaign_event_lock_complete = [];")):
        errors.append("event-lock init may create a completion table only when none exists")
    if "return ghc_campaign_event_lock_recover_transient_state();" not in clear:
        errors.append("clear-active must recover corrupt transient state while preserving completion")
    if "ghc_campaign_event_lock_complete_table_is_valid()" not in clear:
        errors.append("clear-active must refuse recovery if durable completion data is corrupt")
    if "ghc_campaign_event_lock_abort_slot( 0 )" not in clear or "ghc_campaign_event_lock_abort_slot( 1 )" not in clear:
        errors.append("clear-active must still abort both player slots after a valid-state check")
    if "level.ghc_campaign_event_lock_complete" in clear:
        errors.append("clear-active must never clear completed mission progress")
    plan = {
        "schema_version": 1, "phase": 142, "title": "Campaign event-lock transient-state recovery",
        "status": "TRANSIENT_EVENT_LOCK_RECOVERY_VALIDATED_NOT_PROVEN" if not errors else "FAIL",
        "source": {"path": source_path, "sha256": source_sha256, "original_mission_handlers_modified": False},
        "recovery_contract": {
            "completion_table_requires_exactly_16_boolean_entries": True,
            "transient_owner_active_and_resource_arrays_rebuilt": True,
            "completed_event_flags_never_mutated_by_recovery": True,
            "corrupt_completion_table_fails_closed": True,
            "valid_initialized_state_is_preserved": True,
            "clear_active_recovers_transient_corruption": True,
            "fresh_initialization_creates_completion_table_only_if_absent": True
        },
        "helper_checks": {
            "completion_table_validated": not any("completion-table validator" in e for e in errors),
            "recovery_validates_before_mutation": not any("before mutation" in e or "before resetting" in e for e in errors),
            "recovery_never_mutates_completion": not any("never replace" in e for e in errors),
            "init_recovers_transient_state": not any("event-lock init" in e for e in errors),
            "clear_active_recovers_transient_state": not any("clear-active must recover" in e for e in errors),
            "clear_active_aborts_both_slots": not any("abort both" in e for e in errors)
        },
        "runtime_boundary": {
            "physical_ps3_tested": False, "native_campaign_player_two_proven": False,
            "player_two": "NOT_PROVEN", "shared_interactions_ready": "0/4",
            "mission_handler_patch_authorized": False
        },
        "limitations": [
            "This is a source-level GSC state-recovery audit; it does not prove live Campaign persistence on PS3.",
            "The recovery path preserves completion flags only when the existing completion table is structurally valid.",
            "Original mission handlers remain unchanged and unwired.",
            "Native Campaign Player 2 remains NOT_PROVEN."
        ]
    }
    validation = {
        "schema_version": 1, "phase": 142,
        "title": "Campaign event-lock transient-state recovery validation",
        "status": "PASS_TRANSIENT_EVENT_LOCK_RECOVERY_NOT_PROVEN" if not errors else "FAIL",
        "checks": plan["helper_checks"], "errors": errors
    }
    return plan, validation

def main(argv: list[str] | None = None) -> int:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=root)
    parser.add_argument("--plan-output", type=Path, default=root / "reports" / "PHASE142_EVENT_LOCK_RECOVERY_PLAN.json")
    parser.add_argument("--validation-output", type=Path, default=root / "reports" / "PHASE142_VALIDATION.json")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    source_path = args.project_root / "client" / "ps3" / "gsc" / "ghc_campaign_local_session.gsc"
    try:
        source = source_path.read_text(encoding="utf-8")
        plan, validation = audit_event_lock_recovery(source, source_sha256=sha256_file(source_path))
        for path, data in ((args.plan_output, plan), (args.validation_output, validation)):
            path = path.resolve()
            if path.exists() and not args.overwrite:
                raise FileExistsError(f"output already exists; pass --overwrite: {path}")
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_name(path.name + ".tmp")
            temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            os.replace(temporary, path)
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        print(f"FAIL: {exc}")
        return 2
    print(f"Plan: {plan['status']}")
    print(f"Validation: {validation['status']}")
    for error in validation["errors"]:
        print(f"ERROR: {error}")
    return 0 if validation["status"] == "PASS_TRANSIENT_EVENT_LOCK_RECOVERY_NOT_PROVEN" else 1

if __name__ == "__main__":
    raise SystemExit(main())
