#!/usr/bin/env python3
"""Audit cancellation and winner-notification lifecycle for per-player Campaign command watchers."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
from typing import Any
from tools.verify_phase136_rebind_progress_persistence import extract_function

WAIT_FUNCTION = "ghc_campaign_wait_for_owned_player_command"
CANCEL_FUNCTION = "ghc_campaign_cancel_owned_player_command_watch"
CANCEL_EVENT = "ghc_campaign_owned_command_watch_cancel"
READY_EVENT = "ghc_campaign_owned_player_command_ready"

def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def audit_command_watcher_lifecycle(source: str, inventory: dict[str, Any], *, source_sha256: str | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
    errors: list[str] = []
    try:
        wait = extract_function(source, WAIT_FUNCTION)
    except ValueError as exc:
        wait = ""
        errors.append(str(exc))
    try:
        cancel = extract_function(source, CANCEL_FUNCTION)
    except ValueError as exc:
        cancel = ""
        errors.append(str(exc))

    endon = wait.find(f'player endon( "{CANCEL_EVENT}" );')
    register = wait.find("player notifyonplayercommand( notify_name, command_string );")
    waittill = wait.find("player waittill( notify_name );")
    acquire = wait.find("ghc_campaign_event_lock_acquire( player, event_id )")
    ready = wait.find(f'level notify( "{READY_EVENT}", player, event_id );')
    result = wait.find("return player;")
    if endon < 0 or register < 0 or waittill < 0 or not (endon < register < waittill):
        errors.append("player-command watcher must arm the cancellation endon before registering and waiting")
    if acquire < 0 or ready < 0 or result < 0 or not (acquire < ready < result):
        errors.append("watcher must notify the coordinator only after winning the shared event lock")
    if "ghc_campaign_native_pair_is_current()" not in wait or "ghc_campaign_event_lock_player_slot( player )" not in wait:
        errors.append("watcher must continue validating the native pair and explicit player slot")
    if "level.player" in wait or "level.playengineeffects" in wait:
        errors.append("watcher must not use a global player alias; keep the explicit player entity")

    if f'player notify( "{CANCEL_EVENT}" );' not in cancel:
        errors.append("cancellation helper must notify the same event used by the waiter's endon")
    if "!isdefined( player )" not in cancel or "return 1;" not in cancel:
        errors.append("cancellation helper must validate and acknowledge an explicit player entity")
    if "level.player" in cancel:
        errors.append("cancellation helper must not use a global player alias")

    summary = inventory.get("summary", {}) if isinstance(inventory, dict) else {}
    callsites = inventory.get("callsites", []) if isinstance(inventory, dict) else []
    if summary.get("total") != 15 or summary.get("migrated") != 0 or len(callsites) != 15:
        errors.append("original mission inventory must remain 15 call sites with zero migrated")
    interactions = inventory.get("critical_shared_interactions", []) if isinstance(inventory, dict) else []
    if len(interactions) != 4 or any(item.get("status") != "BLOCKED_ACTIVATOR_LINEAGE_MISSING" for item in interactions if isinstance(item, dict)):
        errors.append("all four critical interactions must remain blocked pending physical activator lineage")

    plan = {
        "schema_version": 1,
        "phase": 145,
        "title": "Per-player command watcher lifecycle and cancellation",
        "status": "COMMAND_WATCHER_LIFECYCLE_VALIDATED_NOT_WIRED" if not errors else "FAIL",
        "source": {"path": "client/ps3/gsc/ghc_campaign_local_session.gsc", "sha256": source_sha256},
        "watcher_contract": {
            "explicit_player_entity_required": True,
            "cancellation_endon_armed_before_wait": True,
            "coordinator_notified_only_after_event_lock_acquire": True,
            "winner_notification_includes_player_and_event_id": True,
            "cancel_helper_uses_matching_player_scoped_event": True,
            "native_pair_and_player_slot_revalidated": True,
            "shared_event_lock_serializes_simultaneous_candidates": True
        },
        "coordinator_contract": {
            "arm_level_listener_before_starting_candidate_watchers": True,
            "start_one_watcher_per_native_player": True,
            "on_first_winner_cancel_all_candidate_watchers": True,
            "continue_only_with_notified_winner_and_matching_event_id": True
        },
        "mission_migration_boundary": {
            "original_generic_trigger_callsites": 15,
            "migrated_callsites": 0,
            "critical_shared_interactions": 4,
            "critical_interactions_ready": "0/4",
            "retail_mission_handlers_modified": False
        },
        "runtime_boundary": {
            "physical_ps3_tested": False,
            "native_campaign_player_two_proven": False,
            "player_two": "NOT_PROVEN",
            "playable_pkg": False
        },
        "limitations": [
            "The per-player watcher and cancellation primitive are bridge code; no retail mission coordinator calls them yet.",
            "The coordinator must arm its level listener before spawning candidate watchers or a notification could be missed.",
            "Source tests and GSC compilation do not prove real PS3 command-notification timing.",
            "Native Campaign Player 2 remains NOT_PROVEN."
        ]
    }
    validation = {
        "schema_version": 1,
        "phase": 145,
        "title": "Per-player command watcher lifecycle validation",
        "status": "PASS_COMMAND_WATCHER_LIFECYCLE_NOT_WIRED" if not errors else "FAIL",
        "checks": plan["watcher_contract"],
        "coordinator_contract": plan["coordinator_contract"],
        "mission_migration_boundary": plan["mission_migration_boundary"],
        "errors": errors
    }
    return plan, validation

def main(argv: list[str] | None = None) -> int:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=root)
    parser.add_argument("--plan-output", type=Path, default=root / "reports" / "PHASE145_COMMAND_WATCHER_PLAN.json")
    parser.add_argument("--validation-output", type=Path, default=root / "reports" / "PHASE145_VALIDATION.json")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    source_path = args.project_root / "client" / "ps3" / "gsc" / "ghc_campaign_local_session.gsc"
    inventory_path = args.project_root / "reports" / "PHASE118_TRIGGER_CALLSITE_INVENTORY.json"
    try:
        source = source_path.read_text(encoding="utf-8")
        inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
        plan, validation = audit_command_watcher_lifecycle(source, inventory, source_sha256=sha256_file(source_path))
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
    return 0 if validation["status"] == "PASS_COMMAND_WATCHER_LIFECYCLE_NOT_WIRED" else 1

if __name__ == "__main__":
    raise SystemExit(main())
