#!/usr/bin/env python3
"""Build a per-player/shared-state ownership matrix from the pinned mission audits."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

EXPECTED_EVENT_IDS = [0, 1, 2, 3]
EXPECTED_RESOURCE_IDS = {0: [4], 1: [5], 2: [0, 1, 2], 3: [0, 1, 3]}
PLAYER_STATE_TARGETS = {
    0: [
        "validated trigger activator identity",
        "per-player console input and interaction wait state",
    ],
    1: [
        "melee command registration and input watcher state",
        "callbutton state and cut eligibility",
        "player-specific proximity and interaction checks",
    ],
    2: [
        "weapon snapshots and weapon-method state",
        "player-specific input and hold-count state",
    ],
    3: [
        "player camera, weapon, movement and input state",
        "player upload progress and area-leave watcher state",
    ],
}
RUNTIME_ACCEPTANCE = {
    0: [
        "Two validated local players can independently reach the console interaction.",
        "The flare-stack progression, flags and animation timeline still have one mission owner.",
        "A cancelled or failed interaction leaves no stale per-player input watcher.",
    ],
    1: [
        "The validated player is passed separately from the rope entity and map struct.",
        "Only one player owns an active rope-cut operation at a time under Event ID 1.",
        "Both players can independently register input and eligibility without duplicate rope or AI setup.",
        "The shared hint reflects aggregate eligibility and the lock is released on every abort path.",
    ],
    2: [
        "Weapon snapshots and input checks are independent for each validated player.",
        "The shared ammoCounterHide and aim_aimAssistRangeScale dvars have one serialized owner.",
        "Weapon switching, firing, interruption and player death do not leak state between players.",
    ],
    3: [
        "The actual trigger activator is propagated through upload_progress, upload_virus_exit and upload_virus_enter.",
        "Only one coordinator owns the physical device, shared animation arrays and mission flags.",
        "Camera, weapon, movement and input state remain player-scoped.",
        "Leaving the area, aborting, checkpoint reload and mission transition release player watchers safely.",
    ],
}


def _source_hash_map(phase89: dict[str, Any], phase90: dict[str, Any]) -> tuple[dict[str, str], list[str]]:
    errors: list[str] = []
    first: dict[str, str] = {}
    second: dict[str, str] = {}
    for filename, item in phase89.get("source_hashes", {}).items():
        observed = item.get("observed_sha256")
        if item.get("matches") is not True or observed != item.get("expected_sha256"):
            errors.append(f"Phase 89 source hash is not pinned consistently: {filename}")
        if isinstance(observed, str):
            first[filename] = observed
    for filename, item in phase90.get("source_hashes", {}).items():
        value = item.get("sha256")
        if isinstance(value, str):
            second[filename] = value
    if first != second:
        errors.append("Phase 89 and Phase 90 source SHA-256 maps differ")
    if len(first) != 5:
        errors.append("exactly five source files must be pinned")
    return first, errors


def build_ownership_plan(
    phase89: dict[str, Any],
    phase90: dict[str, Any],
    phase125: dict[str, Any],
    phase130: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    errors: list[str] = []
    archive_hashes = {
        phase89.get("input_archive_sha256"),
        phase90.get("input_archive_sha256"),
        phase125.get("source_archive_sha256"),
        phase130.get("source_archive", {}).get("sha256_pinned_by_phase89_90_125"),
    }
    if len(archive_hashes) != 1 or None in archive_hashes:
        errors.append("Phase 89, 90, 125 and 130 must pin the same source archive SHA-256")
    if [phase89.get("phase"), phase90.get("phase"), phase125.get("phase"), phase130.get("phase")] != [89, 90, 125, 130]:
        errors.append("ownership inputs must be exactly Phase 89, 90, 125 and 130")
    if phase130.get("status") != "STATIC_MIGRATION_PLAN_READY_BLOCKED_RUNTIME":
        errors.append("Phase 130 migration plan is not in its expected static-plan state")
    authorization = phase130.get("authorization", {})
    if (
        authorization.get("mission_handler_patch_authorized") is not False
        or authorization.get("native_campaign_player_two_proven") is not False
        or authorization.get("player_two") != "NOT_PROVEN"
        or authorization.get("shared_interactions_ready") != "0/4"
    ):
        errors.append("Phase 130 attempts to promote runtime proof or patch authorization")

    source_hashes, hash_errors = _source_hash_map(phase89, phase90)
    errors.extend(hash_errors)
    interactions = phase89.get("shared_interactions", [])
    chains = phase90.get("chains", [])
    nodes = phase90.get("nodes", [])
    profiles = phase125.get("event_resource_map", [])
    phase130_items = phase130.get("interactions", [])
    if not all(isinstance(value, list) for value in (interactions, chains, nodes, profiles, phase130_items)):
        errors.append("one or more ownership source arrays are malformed")
        interactions = interactions if isinstance(interactions, list) else []
        chains = chains if isinstance(chains, list) else []
        nodes = nodes if isinstance(nodes, list) else []
        profiles = profiles if isinstance(profiles, list) else []
        phase130_items = phase130_items if isinstance(phase130_items, list) else []

    interaction_by_id = {item.get("event_lock_id"): item for item in interactions if isinstance(item, dict)}
    chain_by_id = {item.get("event_lock_id"): item for item in chains if isinstance(item, dict)}
    profile_by_id = {item.get("event_lock_id"): item for item in profiles if isinstance(item, dict)}
    phase130_by_id = {item.get("event_lock_id"): item for item in phase130_items if isinstance(item, dict)}
    for name, index in (
        ("Phase 89 interactions", interaction_by_id),
        ("Phase 90 chains", chain_by_id),
        ("Phase 125 resource profiles", profile_by_id),
        ("Phase 130 migration interactions", phase130_by_id),
    ):
        if sorted(index) != EXPECTED_EVENT_IDS:
            errors.append(f"{name} must contain exactly event IDs 0, 1, 2 and 3")

    node_index = {
        (item.get("source"), item.get("function")): item
        for item in nodes if isinstance(item, dict)
    }
    shared_helper_warning = phase90.get("shared_helper_warning", {})
    helper_policy = shared_helper_warning.get("rule", "")
    if "Do not globally rewrite" not in helper_policy:
        errors.append("shared generic trigger helpers must remain unchanged; use a mission-scoped player-aware helper")

    carrier_contract = phase90.get("carrier_entity_contract", {})
    do_not_conflate = carrier_contract.get("do_not_conflate", [])
    if not all(value in do_not_conflate for value in ("self rope entity", "var_0 map struct/animation target", "player entity")):
        errors.append("Carrier rope, map struct and player entity must remain three distinct values")

    ownership_items: list[dict[str, Any]] = []
    for event_id in EXPECTED_EVENT_IDS:
        interaction = interaction_by_id.get(event_id)
        chain = chain_by_id.get(event_id)
        profile = profile_by_id.get(event_id)
        phase130_item = phase130_by_id.get(event_id)
        if not all((interaction, chain, profile, phase130_item)):
            continue

        mission = interaction.get("mission")
        routine = interaction.get("routine")
        source = interaction.get("source")
        source_hash = interaction.get("source_sha256")
        handler_node = node_index.get((source, routine))
        if handler_node is None:
            errors.append(f"event {event_id} handler node is missing from Phase 90")
            handler_reference_count = None
        else:
            handler_reference_count = handler_node.get("level_player_references")
            if handler_node.get("line") != interaction.get("definition_line"):
                errors.append(f"event {event_id} handler definition line differs from Phase 89")
            if handler_reference_count != interaction.get("target_level_player_references"):
                errors.append(f"event {event_id} Phase 89 and Phase 90 player-reference counts differ")
        if source_hashes.get(source) != source_hash:
            errors.append(f"event {event_id} handler source hash differs from the pinned source inventory")
        if phase130_item.get("source_file") != source or phase130_item.get("source_sha256") != source_hash:
            errors.append(f"event {event_id} Phase 130 lineage differs from Phase 89")
        if phase130_item.get("patch_authorized") is not False:
            errors.append(f"event {event_id} Phase 130 item must keep patch authorization false")

        resource_ids = profile.get("resource_ids")
        if resource_ids != EXPECTED_RESOURCE_IDS[event_id] or phase130_item.get("resource_ids") != resource_ids:
            errors.append(f"event {event_id} resource set differs from the pinned shared-resource map")
        if chain.get("mission") != mission or phase130_item.get("mission") != mission:
            errors.append(f"event {event_id} mission name differs across the source reports")
        if interaction.get("safe_to_wire_event_lock") is not False:
            errors.append(f"event {event_id} cannot be wired until activator lineage is proven")
        if interaction.get("has_explicit_player_context") is not False:
            errors.append(f"event {event_id} unexpectedly claims existing explicit player context")

        steps: list[dict[str, Any]] = []
        for step in chain.get("player_refactor", []):
            if step == "new player-aware trigger helper":
                steps.append({
                    "step": step,
                    "source": interaction.get("helper_source"),
                    "node_status": "PLANNED_NEW_MISSION_SCOPED_HELPER",
                    "level_player_references_before_refactor": None,
                })
                continue
            if "::" in step:
                helper_source, helper_function = step.split("::", 1)
                helper_nodes = [n for n in nodes if n.get("source") == helper_source and n.get("function") == helper_function]
                steps.append({
                    "step": step,
                    "source": helper_source,
                    "node_status": "EXTERNAL_SHARED_HELPER_NOT_REWRITTEN",
                    "level_player_references_before_refactor": helper_nodes[0].get("level_player_references") if helper_nodes else None,
                })
                continue
            node = node_index.get((source, step))
            if node is None:
                errors.append(f"event {event_id} refactor step is missing from Phase 90 nodes: {step}")
                steps.append({
                    "step": step,
                    "source": source,
                    "node_status": "MISSING_FROM_PHASE90_GRAPH",
                    "level_player_references_before_refactor": None,
                })
            else:
                steps.append({
                    "step": step,
                    "source": source,
                    "node_status": "EXISTING_NODE_REQUIRES_PLAYER_OWNERSHIP_REVIEW",
                    "role": node.get("role"),
                    "definition_line": node.get("line"),
                    "level_player_references_before_refactor": node.get("level_player_references"),
                })

        call_sites = interaction.get("call_sites", [])
        if not isinstance(call_sites, list) or not call_sites:
            errors.append(f"event {event_id} must retain at least one original call site")
            call_sites = []
        for call in call_sites:
            if not isinstance(call, dict) or not isinstance(call.get("line"), int) or call.get("line") <= 0 or not call.get("caller"):
                errors.append(f"event {event_id} has an incomplete original call-site record")
            elif not str(call.get("source", "")).endswith(source):
                errors.append(f"event {event_id} call site does not resolve to the handler source file")

        ownership_items.append({
            "event_lock_id": event_id,
            "mission": mission,
            "handler": routine,
            "source_file": source,
            "source_sha256": source_hash,
            "handler_definition_line": interaction.get("definition_line"),
            "original_call_sites": call_sites,
            "activation_boundary": {
                "trigger_helper": interaction.get("helper"),
                "trigger_helper_source": interaction.get("helper_source"),
                "helper_level_player_references_before_refactor": interaction.get("helper_level_player_references"),
                "handler_level_player_references_before_refactor": handler_reference_count,
                "current_has_explicit_player_context": interaction.get("has_explicit_player_context"),
                "current_safe_to_wire_event_lock": interaction.get("safe_to_wire_event_lock"),
                "required_activator_refactor": interaction.get("required_refactor"),
            },
            "player_owned_state_targets": PLAYER_STATE_TARGETS[event_id],
            "shared_mission_state": chain.get("shared_state", []),
            "single_shared_owner_rule": chain.get("single_owner_rule"),
            "resource_ids_to_acquire": resource_ids,
            "resource_conflicts": [
                conflict for conflict in phase125.get("conflicts", [])
                if event_id in conflict.get("events", [])
            ],
            "ordered_refactor_steps": steps,
            "carrier_entity_contract": carrier_contract if event_id == 1 else None,
            "runtime_acceptance_tests": RUNTIME_ACCEPTANCE[event_id],
            "patch_authorized": False,
        })

    expected_conflict = [{"events": [2, 3], "resource_ids": [0, 1]}]
    actual_conflicts = [
        {"events": item.get("events"), "resource_ids": item.get("resource_ids")}
        for item in phase125.get("conflicts", [])
    ]
    if actual_conflicts != expected_conflict:
        errors.append("Phase 125 shared-resource conflict must remain Cornered events 2 and 3 on resource IDs 0 and 1")

    plan = {
        "schema_version": 1,
        "phase": 131,
        "title": "Per-player state ownership and trigger-activator migration matrix",
        "status": "STATIC_OWNERSHIP_PLAN_READY_BLOCKED_RUNTIME" if not errors else "FAIL",
        "source_archive": {
            "filename": phase89.get("input_archive"),
            "sha256_pinned_by_phase89_90_125_130": next(iter(archive_hashes)) if len(archive_hashes) == 1 else None,
            "source_files": [
                {"filename": name, "sha256": digest}
                for name, digest in sorted(source_hashes.items())
            ],
            "archive_reopened_in_phase131": False,
        },
        "shared_generic_helper_policy": helper_policy,
        "interactions": ownership_items,
        "cross_interaction_resource_conflicts": actual_conflicts,
        "runtime_preconditions": {
            "native_campaign_player_two": "NOT_PROVEN",
            "independent_controller_input": "NOT_PROVEN_IN_CAMPAIGN_RUNTIME",
            "independent_player_state": "NOT_PROVEN",
            "independent_camera_and_hud": "NOT_PROVEN",
        },
        "authorization": {
            "mission_handler_patch_authorized": False,
            "original_mission_handlers_modified": False,
            "retail_eboot_modified": False,
            "retail_self_modified": False,
            "retail_fastfiles_modified": False,
            "native_campaign_player_two_proven": False,
            "player_two": "NOT_PROVEN",
            "shared_interactions_ready": "0/4",
        },
        "limitations": [
            "The ownership matrix is derived from the previously pinned Phase 89, 90, 125 and 130 reports; the source archive is not reopened.",
            "Player-owned state targets describe the required refactor, not a claim that native Campaign Player 2 already exists.",
            "Generic shared trigger helpers must not be globally rewritten; a mission-scoped activator-aware path is required.",
            "The matrix does not modify GSC, compile a FastFile, patch retail EBOOT/SELF files or produce a playable co-op build.",
            "Native Campaign Player 2 and all four shared interactions remain unproven.",
        ],
    }
    validation = {
        "schema_version": 1,
        "phase": 131,
        "title": "Player-state ownership matrix validation",
        "status": "PASS_STATIC_OWNERSHIP_PLAN" if not errors else "FAIL",
        "checks": {
            "four_phase89_interactions_and_phase90_chains_present": all(sorted(index) == EXPECTED_EVENT_IDS for index in (interaction_by_id, chain_by_id, profile_by_id, phase130_by_id)),
            "source_archive_and_five_source_hashes_match": len(archive_hashes) == 1 and None not in archive_hashes and not hash_errors,
            "handler_player_reference_counts_match": not any("player-reference counts differ" in error for error in errors),
            "all_player_refactor_steps_resolve_or_are_explicitly_planned": not any("missing from Phase 90 nodes" in error for error in errors),
            "shared_generic_helpers_are_not_globally_rewritten": "Do not globally rewrite" in helper_policy,
            "carrier_rope_map_struct_and_player_are_distinct": all(value in do_not_conflate for value in ("self rope entity", "var_0 map struct/animation target", "player entity")),
            "cornered_resource_conflict_remains_serialized": actual_conflicts == expected_conflict,
            "patch_authorization_and_player_two_proof_remain_false": plan["authorization"]["mission_handler_patch_authorized"] is False and plan["authorization"]["native_campaign_player_two_proven"] is False,
        },
        "errors": errors,
    }
    return plan, validation


def _reports_dir(project_root: Path) -> Path:
    root = Path(project_root)
    lower = root / "reports"
    upper = root / "Reports"
    if lower.is_dir():
        return lower
    if upper.is_dir():
        return upper
    return lower


def load_inputs(project_root: Path) -> dict[str, Any]:
    reports = _reports_dir(project_root)
    filenames = {
        "phase89": "PHASE89_MISSION_EVENT_ACTIVATOR_AUDIT.json",
        "phase90": "PHASE90_MISSION_EVENT_REFACTOR_GRAPH.json",
        "phase125": "PHASE125_SHARED_RESOURCE_MAP.json",
        "phase130": "PHASE130_MISSION_HANDLER_MIGRATION_PLAN.json",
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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=default_root)
    default_reports = _reports_dir(default_root)
    parser.add_argument("--plan-output", type=Path, default=default_reports / "PHASE131_PLAYER_STATE_OWNERSHIP_PLAN.json")
    parser.add_argument("--validation-output", type=Path, default=default_reports / "PHASE131_VALIDATION.json")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    try:
        plan, validation = build_ownership_plan(**load_inputs(args.project_root))
        if validation["status"] == "PASS_STATIC_OWNERSHIP_PLAN":
            _write_json(args.plan_output, plan, args.overwrite)
        _write_json(args.validation_output, validation, args.overwrite)
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        print(f"FAIL: {exc}")
        return 2
    print(f"Plan: {plan['status']}")
    print(f"Validation: {validation['status']}")
    print(f"Interactions mapped: {len(plan['interactions'])}/4")
    print("Patch authorization: BLOCKED")
    print("Player 2: NOT_PROVEN")
    for error in validation["errors"]:
        print(f"ERROR: {error}")
    return 0 if validation["status"] == "PASS_STATIC_OWNERSHIP_PLAN" else 1


if __name__ == "__main__":
    raise SystemExit(main())
