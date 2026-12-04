#!/usr/bin/env python3
"""Audit runtime Campaign trigger adapters without claiming retail mission migration."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
from typing import Any
from tools.verify_phase136_rebind_progress_persistence import extract_function

FUNCTIONS = (
    "ghc_campaign_wait_for_owned_trigger",
    "ghc_campaign_wait_for_owned_player_command",
    "ghc_campaign_release_owned_trigger",
    "ghc_campaign_abort_owned_trigger",
)

def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def audit_runtime_trigger_adapters(source: str, inventory: dict[str, Any], *, source_sha256: str | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
    errors: list[str] = []
    bodies: dict[str, str] = {}
    for name in FUNCTIONS:
        try:
            bodies[name] = extract_function(source, name)
        except ValueError as exc:
            errors.append(str(exc))
    trigger = bodies.get("ghc_campaign_wait_for_owned_trigger", "")
    command = bodies.get("ghc_campaign_wait_for_owned_player_command", "")
    release = bodies.get("ghc_campaign_release_owned_trigger", "")
    abort = bodies.get("ghc_campaign_abort_owned_trigger", "")

    trigger_wait = trigger.find('trigger_ent waittill( "trigger", activator );')
    trigger_post_guard = trigger.find("!isdefined( trigger_ent ) || !isdefined( activator )")
    if trigger_wait < 0:
        errors.append("entity-trigger adapter must capture the actual trigger activator")
    if trigger_post_guard < 0 or trigger_post_guard < trigger_wait:
        errors.append("entity-trigger adapter must revalidate trigger and activator lifetime after waittill")
    if trigger.count("ghc_campaign_native_pair_is_current()") < 2:
        errors.append("entity-trigger adapter must validate the native pair both before and after waittill")
    if "ghc_campaign_event_lock_player_slot( activator )" not in trigger or "ghc_campaign_event_lock_acquire( activator, event_id )" not in trigger:
        errors.append("entity-trigger adapter must map the activator to a native slot and acquire the shared event lock")
    if "level.player" in trigger or "level.playengineeffects" in trigger:
        errors.append("entity-trigger adapter must use the actual activator, not a global player alias")

    if "ghc_campaign_wait_for_owned_player_command( player, notify_name, command_string, event_id )" not in source:
        errors.append("player-command adapter must expose explicit player, notify name, command string and event ID")
    register = command.find("player notifyonplayercommand( notify_name, command_string );")
    wait = command.find("player waittill( notify_name );")
    if register < 0 or wait < 0 or register > wait:
        errors.append("player-command adapter must register notifyonplayercommand on the explicit player before waiting")
    if command.count("ghc_campaign_native_pair_is_current()") < 2:
        errors.append("player-command adapter must validate the native pair before and after waittill")
    if "ghc_campaign_event_lock_player_slot( player )" not in command or "ghc_campaign_event_lock_acquire( player, event_id )" not in command:
        errors.append("player-command adapter must revalidate explicit player membership and acquire the shared event lock")
    if "level.player" in command or "level.playengineeffects" in command:
        errors.append("player-command adapter must not fall back to a global player alias")

    if "ghc_campaign_event_lock_event_id_is_valid( event_id )" not in release:
        errors.append("release adapter must validate the event ID")
    if "!isdefined( completed )" not in release or "( completed != 0 && completed != 1 )" not in release:
        errors.append("release adapter must validate the completion boolean as numeric 0 or 1")
    if "ghc_campaign_event_lock_release( player, event_id, completed )" not in release:
        errors.append("release adapter must delegate to the shared event-lock release path")
    if "ghc_campaign_event_lock_abort_player( player )" not in abort:
        errors.append("abort adapter must delegate to the shared event-lock abort path")

    summary = inventory.get("summary", {}) if isinstance(inventory, dict) else {}
    callsites = inventory.get("callsites", []) if isinstance(inventory, dict) else []
    interactions = inventory.get("critical_shared_interactions", []) if isinstance(inventory, dict) else []
    if summary.get("total") != 15 or summary.get("migrated") != 0 or len(callsites) != 15:
        errors.append("the pinned original mission inventory must remain 15 call sites with zero migrated")
    if len(interactions) != 4 or any(item.get("status") != "BLOCKED_ACTIVATOR_LINEAGE_MISSING" for item in interactions if isinstance(item, dict)):
        errors.append("all four critical shared interactions must remain blocked pending real activator lineage")
    if not isinstance(inventory.get("decision"), str) or "do not mass-replace legacy helper calls" not in inventory["decision"].lower():
        errors.append("the trigger inventory must continue to prohibit mass replacement of legacy helpers")

    plan = {
        "schema_version": 1,
        "phase": 144,
        "title": "Runtime Campaign trigger adapter hardening",
        "status": "RUNTIME_TRIGGER_ADAPTERS_VALIDATED_NOT_WIRED" if not errors else "FAIL",
        "source": {"path": "client/ps3/gsc/ghc_campaign_local_session.gsc", "sha256": source_sha256},
        "adapter_contract": {
            "entity_trigger_captures_real_activator": True,
            "entity_trigger_checks_trigger_and_activator_after_wait": True,
            "both_adapters_revalidate_native_pair_around_wait": True,
            "player_command_registers_on_explicit_player": True,
            "player_command_uses_explicit_player_not_global_alias": True,
            "both_adapters_acquire_shared_event_lock": True,
            "release_validates_event_id_and_completion_boolean": True,
            "abort_uses_shared_event_lock_cleanup": True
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
            "These are bridge primitives; no original mission call site is migrated.",
            "The player-command adapter waits on one explicit player; a mission coordinator must own multi-player watcher lifetime and cancel losing watchers.",
            "Adapter compilation is not proof that the target PS3 emits the expected trigger/command notifications.",
            "Native Campaign Player 2 remains NOT_PROVEN."
        ]
    }
    validation = {
        "schema_version": 1,
        "phase": 144,
        "title": "Runtime Campaign trigger adapter validation",
        "status": "PASS_RUNTIME_TRIGGER_ADAPTERS_NOT_WIRED" if not errors else "FAIL",
        "checks": plan["adapter_contract"],
        "inventory_boundary": plan["mission_migration_boundary"],
        "errors": errors
    }
    return plan, validation

def main(argv: list[str] | None = None) -> int:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=root)
    parser.add_argument("--plan-output", type=Path, default=root / "reports" / "PHASE144_RUNTIME_TRIGGER_ADAPTER_PLAN.json")
    parser.add_argument("--validation-output", type=Path, default=root / "reports" / "PHASE144_VALIDATION.json")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    source_path = args.project_root / "client" / "ps3" / "gsc" / "ghc_campaign_local_session.gsc"
    inventory_path = args.project_root / "reports" / "PHASE118_TRIGGER_CALLSITE_INVENTORY.json"
    try:
        source = source_path.read_text(encoding="utf-8")
        inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
        plan, validation = audit_runtime_trigger_adapters(source, inventory, source_sha256=sha256_file(source_path))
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
    return 0 if validation["status"] == "PASS_RUNTIME_TRIGGER_ADAPTERS_NOT_WIRED" else 1

if __name__ == "__main__":
    raise SystemExit(main())
