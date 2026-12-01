#!/usr/bin/env python3
"""Validate the event-lock lease lifecycle against the pinned API and resource map."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

EXPECTED_EVENTS = {
    0: ("Black Ice", "event_player_turns_key", [4]),
    1: ("Carrier", "cut_the_rope", [5]),
    2: ("Cornered", "gun_down_trigger_internal", [0, 1, 2]),
    3: ("Cornered", "upload_virus_enter", [0, 1, 3]),
}
EXPECTED_CONFLICT = [{"events": [2, 3], "resource_ids": [0, 1]}]


def validate_event_lock_lifecycle(
    phase85: dict[str, Any],
    phase88: dict[str, Any],
    phase125: dict[str, Any],
    phase131: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    errors: list[str] = []
    implementation = phase85.get("implementation", {})
    policy = phase125.get("resource_policy", {})
    if [phase85.get("phase"), phase88.get("phase"), phase125.get("phase"), phase131.get("phase")] != [85, 88, 125, 131]:
        errors.append("lifecycle inputs must be exactly Phase 85, 88, 125 and 131")
    if phase85.get("status") != "REUSABLE_CAMPAIGN_EVENT_LOCK_BUILT_AND_PINNED":
        errors.append("Phase 85 event-lock API is not in its expected built-and-pinned state")
    if phase88.get("integration_status") != "PLANNED_NOT_WIRED_TO_ORIGINAL_MISSION_HANDLERS":
        errors.append("Phase 88 must keep the original mission handlers unwired")
    if phase88.get("mission_handlers_modified") is not False:
        errors.append("Phase 88 must not claim that original mission handlers were modified")
    if phase131.get("status") != "STATIC_OWNERSHIP_PLAN_READY_BLOCKED_RUNTIME":
        errors.append("Phase 131 ownership plan is not in its expected static-plan state")
    if phase131.get("authorization", {}).get("mission_handler_patch_authorized") is not False:
        errors.append("Phase 131 must keep mission-handler patch authorization false")

    required_api = {
        "event_ids": 16,
        "player_slots": 2,
        "one_owner_per_event": True,
        "one_active_event_per_player": True,
        "different_event_ids_can_run_concurrently": True,
        "completed_events_require_explicit_reset": True,
        "abort_does_not_mark_complete": True,
        "acquire_release_validate_native_pair": True,
        "abort_active_locks_on_session_invalidation": True,
        "preserve_completed_events_across_rebind": True,
        "fail_closed_before_initialization": True,
        "no_wait_or_yield_in_atomic_lock_operations": True,
        "creates_players": False,
        "polls_controller_input": False,
        "writes_game_memory": False,
        "wired_to_original_mission_events": False,
    }
    for key, expected in required_api.items():
        if implementation.get(key) is not expected and implementation.get(key) != expected:
            errors.append(f"Phase 85 event-lock API contract mismatch: {key}")
    if phase85.get("build", {}).get("compile") != "PASS" or phase85.get("build", {}).get("decompile_round_trip") != "PASS":
        errors.append("Phase 85 event-lock source must compile and pass decompile round-trip")

    if policy.get("acquisition") != "non-blocking; acquire resource IDs in ascending order":
        errors.append("resource acquisition must remain non-blocking and ascending")
    if policy.get("critical_section") != "must not yield, wait, or start a thread while holding a lease":
        errors.append("critical sections must not yield, wait or start threads while holding leases")
    if policy.get("release") != "release every lease before completing the event":
        errors.append("every lease must be released before event completion")
    if policy.get("abort") != "event abort and session invalidation clear all leases for that player slot":
        errors.append("abort and session invalidation must clear every lease for the player slot")

    lock_events = [
        item for item in phase88.get("events", [])
        if isinstance(item, dict) and item.get("event_lock_id") is not None
    ]
    by_id = {item.get("event_lock_id"): item for item in lock_events}
    ownership_by_id = {
        item.get("event_lock_id"): item
        for item in phase131.get("interactions", [])
        if isinstance(item, dict)
    }
    resource_by_id = {
        item.get("event_lock_id"): item
        for item in phase125.get("event_resource_map", [])
        if isinstance(item, dict)
    }
    for event_id, (mission, routine, resource_ids) in EXPECTED_EVENTS.items():
        lock_event = by_id.get(event_id)
        ownership = ownership_by_id.get(event_id)
        resource_map = resource_by_id.get(event_id)
        if not lock_event or not ownership or not resource_map:
            errors.append(f"event {event_id} is missing from one of the event, resource or ownership maps")
            continue
        if lock_event.get("mission") != mission or lock_event.get("routine") != routine:
            errors.append(f"event {event_id} mission or handler differs from the canonical lock map")
        if lock_event.get("policy") != "SHARED_INTERACTION_SINGLE_OWNER" or lock_event.get("owner") != "first_valid_player_to_acquire":
            errors.append(f"event {event_id} must remain a first-valid-player single-owner interaction")
        if resource_map.get("mission") != mission or resource_map.get("interaction") != routine:
            errors.append(f"event {event_id} Phase 125 resource-map identity differs from Phase 88")
        if resource_map.get("resource_ids") != resource_ids or ownership.get("resource_ids_to_acquire") != resource_ids:
            errors.append(f"event {event_id} resource IDs differ across the lock and ownership maps")
        if resource_ids != sorted(set(resource_ids)):
            errors.append(f"event {event_id} resource IDs must be unique and ascending")
        if ownership.get("patch_authorized") is not False:
            errors.append(f"event {event_id} ownership plan attempts to authorize a mission patch")

    if sorted(by_id) != sorted(EXPECTED_EVENTS):
        errors.append("Phase 88 must map exactly the four shared interactions to event-lock IDs 0 through 3")
    resource_items = phase125.get("resources", [])
    resource_index = {item.get("id"): item for item in resource_items if isinstance(item, dict)}
    if sorted(resource_index) != list(range(6)):
        errors.append("Phase 125 must define exactly resource IDs 0 through 5")
    for resource_id, resource in resource_index.items():
        if resource.get("event_ids") != sorted(set(resource.get("event_ids", []))):
            errors.append(f"resource {resource_id} event IDs must be sorted and unique")
        expected_members = [
            event_id for event_id, (_, _, resource_ids) in EXPECTED_EVENTS.items()
            if resource_id in resource_ids
        ]
        if resource.get("event_ids") != expected_members:
            errors.append(f"resource {resource_id} membership differs from the four event resource sets")

    actual_conflicts = [
        {"events": item.get("events"), "resource_ids": item.get("resource_ids")}
        for item in phase125.get("conflicts", [])
    ]
    if actual_conflicts != EXPECTED_CONFLICT:
        errors.append("only Cornered events 2 and 3 may conflict, on shared resources 0 and 1")

    unassigned = [
        item for item in phase88.get("events", [])
        if isinstance(item, dict) and item.get("event_lock_id") is None
    ]
    if any(item.get("policy") not in ("MISSION_COORDINATOR_ONLY", "MISSION_COORDINATOR_WITH_PLAYER_INPUT_HANDLERS") for item in unassigned):
        errors.append("mission-wide coordinator events must not be assigned a shared-interaction lock")

    leases = []
    for event_id, (mission, routine, resource_ids) in EXPECTED_EVENTS.items():
        resource_details = [resource_index.get(resource_id, {}) for resource_id in resource_ids]
        conflicts = [item for item in actual_conflicts if event_id in item["events"]]
        leases.append({
            "event_lock_id": event_id,
            "mission": mission,
            "handler": routine,
            "owner_policy": "first_valid_player_to_acquire",
            "resource_ids_acquire_in_order": resource_ids,
            "resources": [
                {"id": item.get("id"), "name": item.get("name"), "description": item.get("description")}
                for item in resource_details
            ],
            "conflicts": conflicts,
            "lifecycle": {
                "acquire": "non-blocking, native-pair validated, resource IDs ascending",
                "critical_section": "no yield, wait or thread creation while any lease is held",
                "complete": "release every lease before marking event complete; completed event requires explicit reset",
                "abort": "abort active leases for the player slot; abort does not mark event complete",
                "session_invalidation": "clear all active leases for the invalidated player slot",
            },
            "runtime_status": "LEASE_API_READY_NOT_WIRED_TO_MISSION_HANDLER",
            "patch_authorized": False,
        })

    plan = {
        "schema_version": 1,
        "phase": 132,
        "title": "Campaign event-lock lease lifecycle and resource-conflict matrix",
        "status": "STATIC_LEASE_LIFECYCLE_VALIDATED_NOT_WIRED" if not errors else "FAIL",
        "event_lock_api": {
            "source": implementation.get("file"),
            "event_id_capacity": implementation.get("event_ids"),
            "player_slots": implementation.get("player_slots"),
            "one_owner_per_event": implementation.get("one_owner_per_event"),
            "one_active_event_per_player": implementation.get("one_active_event_per_player"),
            "different_event_ids_can_run_concurrently": implementation.get("different_event_ids_can_run_concurrently"),
            "completed_events_require_explicit_reset": implementation.get("completed_events_require_explicit_reset"),
            "abort_does_not_mark_complete": implementation.get("abort_does_not_mark_complete"),
            "fail_closed_before_initialization": implementation.get("fail_closed_before_initialization"),
            "no_wait_or_yield_in_atomic_lock_operations": implementation.get("no_wait_or_yield_in_atomic_lock_operations"),
        },
        "resource_policy": policy,
        "leases": leases,
        "cross_event_conflicts": actual_conflicts,
        "unlocked_mission_coordinator_events": [
            {"mission": item.get("mission"), "routine": item.get("routine"), "policy": item.get("policy")}
            for item in unassigned
        ],
        "integration_boundary": {
            "phase88_status": phase88.get("integration_status"),
            "original_mission_handlers_modified": False,
            "event_lock_api_wired_to_original_mission_events": False,
            "physical_ps3_runtime_tested": False,
            "native_campaign_player_two_proven": False,
            "player_two": "NOT_PROVEN",
            "shared_interactions_ready": "0/4",
            "mission_handler_patch_authorized": False,
        },
        "limitations": [
            "The lease lifecycle matrix validates pinned API and static resource metadata only.",
            "The event-lock API does not create native Campaign Local Client 1 or poll controller input.",
            "The four original mission handlers remain unwired and unchanged.",
            "Resource leases serialize short shared-state critical sections; they do not implement player-aware mission logic.",
            "Cornered events 2 and 3 share resources 0 and 1 and therefore must not mutate those resources concurrently.",
        ],
    }
    validation = {
        "schema_version": 1,
        "phase": 132,
        "title": "Event-lock lease lifecycle validation",
        "status": "PASS_STATIC_LEASE_LIFECYCLE" if not errors else "FAIL",
        "checks": {
            "phase85_api_built_compiled_and_round_trip_valid": phase85.get("status") == "REUSABLE_CAMPAIGN_EVENT_LOCK_BUILT_AND_PINNED" and phase85.get("build", {}).get("compile") == "PASS" and phase85.get("build", {}).get("decompile_round_trip") == "PASS",
            "all_four_phase88_and_phase125_event_mappings_match": sorted(by_id) == sorted(EXPECTED_EVENTS) and sorted(resource_by_id) == sorted(EXPECTED_EVENTS),
            "all_resource_sets_are_sorted_and_match_phase131": len(leases) == 4 and not any("resource IDs differ" in error for error in errors),
            "lease_release_abort_and_invalidation_contracts_are_preserved": not any("lease" in error or "release" in error or "abort" in error or "acquisition" in error or "resource" in error for error in errors),
            "cornered_shared_resource_conflict_is_preserved": actual_conflicts == EXPECTED_CONFLICT,
            "mission_coordinator_events_remain_unlocked": not any("must not be assigned" in error for error in errors),
            "original_handlers_remain_unmodified_and_unwired": phase88.get("mission_handlers_modified") is False and implementation.get("wired_to_original_mission_events") is False,
            "player_two_and_patch_authorization_remain_unproven": phase131.get("authorization", {}).get("player_two") == "NOT_PROVEN" and phase131.get("authorization", {}).get("mission_handler_patch_authorized") is False,
        },
        "errors": errors,
    }
    return plan, validation


def _reports_dir(root: Path) -> Path:
    lower = Path(root) / "reports"
    upper = Path(root) / "Reports"
    return lower if lower.is_dir() else upper if upper.is_dir() else lower


def load_inputs(project_root: Path) -> dict[str, Any]:
    reports = _reports_dir(project_root)
    filenames = {
        "phase85": "PHASE85_EVENT_LOCK_API.json",
        "phase88": "PHASE88_MISSION_EVENT_LOCK_MAP.json",
        "phase125": "PHASE125_SHARED_RESOURCE_MAP.json",
        "phase131": "PHASE131_PLAYER_STATE_OWNERSHIP_PLAN.json",
    }
    return {
        key: json.loads((reports / filename).read_text(encoding="utf-8"))
        for key, filename in filenames.items()
    }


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
    parser.add_argument("--plan-output", type=Path, default=reports / "PHASE132_EVENT_LOCK_LIFECYCLE_PLAN.json")
    parser.add_argument("--validation-output", type=Path, default=reports / "PHASE132_VALIDATION.json")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    try:
        plan, validation = validate_event_lock_lifecycle(**load_inputs(args.project_root))
        if validation["status"] == "PASS_STATIC_LEASE_LIFECYCLE":
            _write_json(args.plan_output, plan, args.overwrite)
        _write_json(args.validation_output, validation, args.overwrite)
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        print(f"FAIL: {exc}")
        return 2
    print(f"Plan: {plan['status']}")
    print(f"Validation: {validation['status']}")
    print(f"Leases mapped: {len(plan['leases'])}/4")
    print(f"Shared resource conflicts: {len(plan['cross_event_conflicts'])}")
    print("Original mission handlers: NOT WIRED")
    print("Player 2: NOT_PROVEN")
    for error in validation["errors"]:
        print(f"ERROR: {error}")
    return 0 if validation["status"] == "PASS_STATIC_LEASE_LIFECYCLE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
