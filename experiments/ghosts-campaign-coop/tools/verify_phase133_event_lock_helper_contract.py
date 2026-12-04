#!/usr/bin/env python3
"""Audit the GSC event-lock helper implementation without wiring mission handlers."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any


FUNCTION_NAMES = (
    "ghc_campaign_event_lock_resource_set_acquire",
    "ghc_campaign_event_lock_resource_set_release",
    "ghc_campaign_event_lock_release",
    "ghc_campaign_event_lock_abort_slot",
    "ghc_campaign_wait_for_owned_trigger",
    "ghc_campaign_wait_for_owned_player_command",
    "ghc_campaign_release_owned_trigger",
    "ghc_campaign_abort_owned_trigger",
)
MISSION_HANDLER_NAMES = (
    "event_player_turns_key",
    "cut_the_rope",
    "gun_down_trigger_internal",
    "upload_virus_enter",
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def extract_function(source: str, name: str) -> str:
    match = re.search(
        rf"(?m)^\s*{re.escape(name)}\s*\([^)]*\)\s*\{{",
        source,
    )
    if not match:
        raise ValueError(f"required GSC helper function is missing: {name}")
    opening = source.find("{", match.start())
    depth = 0
    for index in range(opening, len(source)):
        if source[index] == "{":
            depth += 1
        elif source[index] == "}":
            depth -= 1
            if depth == 0:
                return source[opening + 1:index]
    raise ValueError(f"GSC helper function has an unclosed body: {name}")


def _ordered(body: str, first: str, second: str) -> bool:
    a = body.find(first)
    b = body.find(second)
    return a >= 0 and b >= 0 and a < b


def audit_helper_contract(
    source: str,
    *,
    phase85: dict[str, Any],
    phase88: dict[str, Any],
    phase132: dict[str, Any],
    source_path: str = "client/ps3/gsc/ghc_campaign_local_session.gsc",
    source_sha256: str | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    errors: list[str] = []
    bodies: dict[str, str] = {}
    for name in FUNCTION_NAMES:
        try:
            bodies[name] = extract_function(source, name)
        except ValueError as exc:
            errors.append(str(exc))

    acquire_set = bodies.get("ghc_campaign_event_lock_resource_set_acquire", "")
    release_set = bodies.get("ghc_campaign_event_lock_resource_set_release", "")
    release_event = bodies.get("ghc_campaign_event_lock_release", "")
    abort_slot = bodies.get("ghc_campaign_event_lock_abort_slot", "")
    wait_trigger = bodies.get("ghc_campaign_wait_for_owned_trigger", "")
    wait_command = bodies.get("ghc_campaign_wait_for_owned_player_command", "")
    release_wrapper = bodies.get("ghc_campaign_release_owned_trigger", "")
    abort_wrapper = bodies.get("ghc_campaign_abort_owned_trigger", "")

    if not re.search(r"var_2\s*<=\s*var_3", acquire_set):
        errors.append("resource-set acquire must reject duplicate or descending resource IDs")
    if not _ordered(acquire_set, "/* All checks passed", "level.ghc_campaign_event_lock_resource_owner[var_2] = var_0"):
        errors.append("resource-set acquire must validate the complete set before committing ownership")
    if re.search(r"\b(wait|waittill|thread)\b", acquire_set):
        errors.append("resource-set acquire critical section must not wait, yield or start a thread")

    if not re.search(r"var_2\s*<=\s*var_3", release_set):
        errors.append("resource-set release must require strictly ascending unique resource IDs")
    if not _ordered(release_set, "/* Validate first, then release all entries together", "level.ghc_campaign_event_lock_resource_owner[var_2] = -1"):
        errors.append("resource-set release must validate every entry before releasing any entry")
    if re.search(r"\b(wait|waittill|thread)\b", release_set):
        errors.append("resource-set release critical section must not wait, yield or start a thread")

    if not _ordered(
        release_event,
        "ghc_campaign_event_lock_resource_slot_has_active_for_event",
        "if ( completed )",
    ):
        errors.append("event completion must be rejected while any resource lease remains active")
    if "level.ghc_campaign_event_lock_complete[event_id] = 1" not in release_event:
        errors.append("event release must mark completion only when completed is explicitly true")

    if not _ordered(
        abort_slot,
        "ghc_campaign_event_lock_resource_release_all_for_slot",
        "level.ghc_campaign_event_lock_owner[var_0] = -1",
    ):
        errors.append("abort must release all resource leases before clearing event ownership")
    if "ghc_campaign_event_lock_complete" in abort_slot:
        errors.append("abort must never mark an event complete")

    for name, body, wait_token, player_expr in (
        ("trigger", wait_trigger, 'waittill( "trigger", activator )', "activator"),
        ("player-command", wait_command, "waittill( notify_name )", "player"),
    ):
        wait_pos = body.find(wait_token)
        acquire_pos = body.find("ghc_campaign_event_lock_acquire")
        slot_pos = body.find(f"ghc_campaign_event_lock_player_slot( {player_expr} )")
        if wait_pos < 0 or acquire_pos < 0 or wait_pos > acquire_pos:
            errors.append(f"{name} helper must wait for input before acquiring the event lock")
        if slot_pos < 0 or slot_pos > acquire_pos:
            errors.append(f"{name} helper must validate the actual player slot before acquiring the event lock")
        if body.count("ghc_campaign_native_pair_is_current()") < 2:
            errors.append(f"{name} helper must revalidate the native player pair after the wait")
        if f"return {player_expr};" not in body and f"return {player_expr}" not in body:
            errors.append(f"{name} helper must return the validated player entity")

    if "ghc_campaign_event_lock_release( player, event_id, completed )" not in release_wrapper:
        errors.append("release wrapper must delegate to the validated event-lock release API")
    if "ghc_campaign_event_lock_abort_player( player )" not in abort_wrapper:
        errors.append("abort wrapper must delegate to the player-slot abort API")

    defined_handlers = [
        name for name in MISSION_HANDLER_NAMES
        if re.search(rf"(?m)^\s*{re.escape(name)}\s*\([^)]*\)\s*\{{", source)
    ]
    if defined_handlers:
        errors.append("helper module must not define or replace original mission handlers: " + ", ".join(defined_handlers))

    if phase85.get("status") != "REUSABLE_CAMPAIGN_EVENT_LOCK_BUILT_AND_PINNED":
        errors.append("Phase 85 event-lock API is not in its built-and-pinned state")
    if phase88.get("integration_status") != "PLANNED_NOT_WIRED_TO_ORIGINAL_MISSION_HANDLERS" or phase88.get("mission_handlers_modified") is not False:
        errors.append("Phase 88 must keep original mission handlers unchanged and unwired")
    if phase132.get("status") != "STATIC_LEASE_LIFECYCLE_VALIDATED_NOT_WIRED":
        errors.append("Phase 132 lease lifecycle plan is not in its expected not-wired state")
    if phase132.get("integration_boundary", {}).get("mission_handler_patch_authorized") is not False:
        errors.append("Phase 132 must keep mission-handler patch authorization false")

    plan = {
        "schema_version": 1,
        "phase": 133,
        "title": "GSC event-lock helper contract audit",
        "status": "HELPER_CONTRACT_VALIDATED_NOT_WIRED" if not errors else "FAIL",
        "source": {
            "path": source_path,
            "sha256": source_sha256,
            "mission_handler_definitions_found": defined_handlers,
            "original_mission_handlers_modified": False,
        },
        "helper_checks": {
            "resource_set_acquire_is_atomic_and_ascending": not any("resource-set acquire" in error for error in errors),
            "resource_set_release_validates_before_mutation": not any("resource-set release" in error for error in errors),
            "event_release_requires_zero_active_resource_leases": not any("event completion" in error for error in errors),
            "abort_releases_resources_without_completing_event": not any("abort" in error for error in errors),
            "trigger_wait_revalidates_native_pair_before_acquire": not any("trigger helper" in error for error in errors),
            "player_command_wait_revalidates_native_pair_before_acquire": not any("player-command helper" in error for error in errors),
            "release_and_abort_wrappers_delegate_to_lock_api": not any("wrapper" in error for error in errors),
            "original_mission_handlers_are_not_defined_in_helper_module": not defined_handlers,
        },
        "integration_boundary": {
            "phase88_status": phase88.get("integration_status"),
            "phase132_status": phase132.get("status"),
            "event_lock_api_wired_to_original_mission_handlers": False,
            "native_campaign_player_two_proven": False,
            "player_two": "NOT_PROVEN",
            "shared_interactions_ready": "0/4",
            "mission_handler_patch_authorized": False,
        },
        "limitations": [
            "This is a source-level contract audit, not a PS3 runtime test.",
            "The helper module is not wired to the original Black Ice, Carrier or Cornered handlers.",
            "The audit does not prove the trigger event argument semantics on a physical PS3.",
            "Native Campaign Player 2 and independent controller, camera and HUD behavior remain NOT_PROVEN.",
        ],
    }
    validation = {
        "schema_version": 1,
        "phase": 133,
        "title": "GSC event-lock helper contract validation",
        "status": "PASS_HELPER_CONTRACT_NOT_WIRED" if not errors else "FAIL",
        "checks": plan["helper_checks"],
        "errors": errors,
    }
    return plan, validation


def _reports_dir(root: Path) -> Path:
    lower = Path(root) / "reports"
    upper = Path(root) / "Reports"
    return lower if lower.is_dir() else upper if upper.is_dir() else lower


def _gsc_source_path(project_root: Path) -> Path:
    root = Path(project_root)
    candidates = (
        root / "client" / "ps3" / "gsc" / "ghc_campaign_local_session.gsc",
        root / "Experimental_GSC_Not_Installed" / "ghc_campaign_local_session.gsc",
    )
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return candidates[0]


def load_inputs(project_root: Path) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], str]:
    root = Path(project_root)
    reports = _reports_dir(root)
    source_path = _gsc_source_path(root)
    source = source_path.read_text(encoding="utf-8")
    phase85 = json.loads((reports / "PHASE85_EVENT_LOCK_API.json").read_text(encoding="utf-8"))
    phase88 = json.loads((reports / "PHASE88_MISSION_EVENT_LOCK_MAP.json").read_text(encoding="utf-8"))
    phase132 = json.loads((reports / "PHASE132_EVENT_LOCK_LIFECYCLE_PLAN.json").read_text(encoding="utf-8"))
    return phase85, phase88, phase132, source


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
    parser.add_argument("--plan-output", type=Path, default=reports / "PHASE133_EVENT_LOCK_HELPER_CONTRACT_PLAN.json")
    parser.add_argument("--validation-output", type=Path, default=reports / "PHASE133_VALIDATION.json")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    try:
        phase85, phase88, phase132, source = load_inputs(args.project_root)
        source_path = _gsc_source_path(args.project_root)
        plan, validation = audit_helper_contract(
            source,
            phase85=phase85,
            phase88=phase88,
            phase132=phase132,
            source_path="client/ps3/gsc/ghc_campaign_local_session.gsc",
            source_sha256=sha256_file(source_path),
        )
        if validation["status"] == "PASS_HELPER_CONTRACT_NOT_WIRED":
            _write_json(args.plan_output, plan, args.overwrite)
        _write_json(args.validation_output, validation, args.overwrite)
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        print(f"FAIL: {exc}")
        return 2
    print(f"Plan: {plan['status']}")
    print(f"Validation: {validation['status']}")
    print("Original mission handlers: NOT WIRED")
    print("Player 2: NOT_PROVEN")
    for error in validation["errors"]:
        print(f"ERROR: {error}")
    return 0 if validation["status"] == "PASS_HELPER_CONTRACT_NOT_WIRED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
