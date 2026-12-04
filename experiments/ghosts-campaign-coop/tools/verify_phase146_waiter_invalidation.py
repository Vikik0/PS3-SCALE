#!/usr/bin/env python3
"""Audit cancellation of suspended Campaign trigger/command waiters on session/player loss."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
from typing import Any
from tools.verify_phase136_rebind_progress_persistence import extract_function

INVALIDATED_EVENT = "ghc_campaign_session_invalidated"
PLAYER_CANCEL_EVENT = "ghc_campaign_owned_command_watch_cancel"

def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def audit_waiter_invalidation(source: str, inventory: dict[str, Any], *, source_sha256: str | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
    errors: list[str] = []
    def body(name: str) -> str:
        try:
            return extract_function(source, name)
        except ValueError as exc:
            errors.append(str(exc))
            return ""

    invalidate = body("ghc_campaign_invalidate_local_session")
    trigger = body("ghc_campaign_wait_for_owned_trigger")
    command = body("ghc_campaign_wait_for_owned_player_command")
    cancel = body("ghc_campaign_cancel_owned_player_command_watch")

    notify = invalidate.find(f'level notify( "{INVALIDATED_EVENT}" );')
    clear = invalidate.find("ghc_campaign_event_lock_clear_active()")
    ready_off = invalidate.find("level.ghc_campaign_session_ready = 0;")
    if notify < 0 or (clear >= 0 and notify > clear) or (ready_off >= 0 and notify > ready_off):
        errors.append("session invalidation must notify suspended waiters before clearing locks or readiness")

    trigger_endon = trigger.find(f'level endon( "{INVALIDATED_EVENT}" );')
    trigger_wait = trigger.find('trigger_ent waittill( "trigger", activator );')
    if trigger_endon < 0 or trigger_wait < 0 or trigger_endon > trigger_wait:
        errors.append("entity-trigger wait must end when the Campaign session is invalidated")

    command_level_endon = command.find(f'level endon( "{INVALIDATED_EVENT}" );')
    disconnect_endon = command.find('player endon( "disconnect" );')
    death_endon = command.find('player endon( "death" );')
    cancel_endon = command.find(f'player endon( "{PLAYER_CANCEL_EVENT}" );')
    command_register = command.find("player notifyonplayercommand( notify_name, command_string );")
    command_wait = command.find("player waittill( notify_name );")
    endons = [command_level_endon, disconnect_endon, death_endon, cancel_endon]
    if any(index < 0 for index in endons) or command_register < 0 or command_wait < 0:
        errors.append("player-command wait must end on session invalidation, disconnect, death and explicit cancellation")
    elif not all(index < command_register < command_wait for index in endons):
        errors.append("all player/session endon guards must be armed before command registration and waittill")

    if f'player notify( "{PLAYER_CANCEL_EVENT}" );' not in cancel:
        errors.append("explicit watcher cancellation helper must notify the matching player-scoped cancel event")
    if "ghc_campaign_native_pair_is_current()" not in trigger or "ghc_campaign_native_pair_is_current()" not in command:
        errors.append("both waiters must retain native-pair revalidation after waking")
    if "level.player" in trigger or "level.player" in command or "level.player" in cancel:
        errors.append("waiter invalidation must remain bound to explicit player entities")

    summary = inventory.get("summary", {}) if isinstance(inventory, dict) else {}
    callsites = inventory.get("callsites", []) if isinstance(inventory, dict) else []
    if summary.get("total") != 15 or summary.get("migrated") != 0 or len(callsites) != 15:
        errors.append("original mission inventory must remain 15 call sites with zero migrated")
    interactions = inventory.get("critical_shared_interactions", []) if isinstance(inventory, dict) else []
    if len(interactions) != 4 or any(item.get("status") != "BLOCKED_ACTIVATOR_LINEAGE_MISSING" for item in interactions if isinstance(item, dict)):
        errors.append("all four critical interactions must remain blocked pending physical activator lineage")

    plan = {
        "schema_version": 1,
        "phase": 146,
        "title": "Session and player lifetime cancellation for suspended waiters",
        "status": "WAITER_INVALIDATION_VALIDATED_NOT_WIRED" if not errors else "FAIL",
        "source": {"path": "client/ps3/gsc/ghc_campaign_local_session.gsc", "sha256": source_sha256},
        "lifetime_contract": {
            "session_invalidation_notifies_before_teardown": True,
            "entity_trigger_wait_ends_on_session_invalidation": True,
            "player_command_wait_ends_on_session_invalidation": True,
            "player_command_wait_ends_on_disconnect": True,
            "player_command_wait_ends_on_death": True,
            "player_command_wait_ends_on_explicit_cancel": True,
            "all_endon_guards_armed_before_wait": True,
            "native_pair_revalidated_after_wait": True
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
            "This cancels suspended bridge waiters; it does not release an already-acquired mission lock after a winner later dies. The mission coordinator must still abort/release that lock.",
            "No retail mission coordinator calls these helpers yet.",
            "GSC compilation does not prove real PS3 disconnect/death notify timing.",
            "Native Campaign Player 2 remains NOT_PROVEN."
        ]
    }
    validation = {
        "schema_version": 1,
        "phase": 146,
        "title": "Campaign waiter lifetime validation",
        "status": "PASS_WAITER_INVALIDATION_NOT_WIRED" if not errors else "FAIL",
        "checks": plan["lifetime_contract"],
        "mission_migration_boundary": plan["mission_migration_boundary"],
        "errors": errors
    }
    return plan, validation

def main(argv: list[str] | None = None) -> int:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=root)
    parser.add_argument("--plan-output", type=Path, default=root / "reports" / "PHASE146_WAITER_INVALIDATION_PLAN.json")
    parser.add_argument("--validation-output", type=Path, default=root / "reports" / "PHASE146_VALIDATION.json")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    source_path = args.project_root / "client" / "ps3" / "gsc" / "ghc_campaign_local_session.gsc"
    inventory_path = args.project_root / "reports" / "PHASE118_TRIGGER_CALLSITE_INVENTORY.json"
    try:
        source = source_path.read_text(encoding="utf-8")
        inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
        plan, validation = audit_waiter_invalidation(source, inventory, source_sha256=sha256_file(source_path))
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
    return 0 if validation["status"] == "PASS_WAITER_INVALIDATION_NOT_WIRED" else 1

if __name__ == "__main__":
    raise SystemExit(main())
