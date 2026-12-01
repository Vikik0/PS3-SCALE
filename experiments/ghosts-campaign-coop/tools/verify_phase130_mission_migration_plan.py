#!/usr/bin/env python3
"""Cross-check the pinned mission-handler lineage, refactor graph and resource map."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

EXPECTED_EVENT_IDS = [0, 1, 2, 3]
EXPECTED_RESOURCE_MAP = {0: [4], 1: [5], 2: [0, 1, 2], 3: [0, 1, 3]}
EXPECTED_SOURCE_ARCHIVE_SHA256 = "ca4c0fb46a12b6179b406bc6f7ee5e10729c66ac7a7d2664bf9c3d3cfa14a77a"


def _source_sha256_maps(phase89: dict[str, Any], phase90: dict[str, Any]) -> tuple[dict[str, str], list[str]]:
    errors: list[str] = []
    map89: dict[str, str] = {}
    map90: dict[str, str] = {}
    for name, item in phase89.get("source_hashes", {}).items():
        observed = item.get("observed_sha256")
        expected = item.get("expected_sha256")
        if item.get("matches") is not True or observed != expected:
            errors.append(f"Phase 89 source hash is not pinned consistently: {name}")
        if isinstance(observed, str):
            map89[name] = observed
    for name, item in phase90.get("source_hashes", {}).items():
        value = item.get("sha256")
        if isinstance(value, str):
            map90[name] = value
    if map89 != map90:
        errors.append("Phase 89 and Phase 90 source SHA-256 maps differ")
    if len(map89) != 5:
        errors.append("exactly five source files must be pinned by the Phase 89/90 reports")
    return map89, errors


def validate_migration_plan(
    phase89: dict[str, Any],
    phase90: dict[str, Any],
    phase125: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    errors: list[str] = []
    archive_hashes = {
        phase89.get("input_archive_sha256"),
        phase90.get("input_archive_sha256"),
        phase125.get("source_archive_sha256"),
    }
    archive_hashes.discard(None)
    archive_hash = phase89.get("input_archive_sha256")
    if archive_hash != EXPECTED_SOURCE_ARCHIVE_SHA256 or len(archive_hashes) != 1:
        errors.append("Phase 89, 90 and 125 must pin the same expected source archive SHA-256")

    source_hashes, source_errors = _source_sha256_maps(phase89, phase90)
    errors.extend(source_errors)

    if phase89.get("phase") != 89 or phase90.get("phase") != 90 or phase125.get("phase") != 125:
        errors.append("input reports must be exactly Phase 89, Phase 90 and Phase 125")
    if phase90.get("status") != "REFRACTOR_DEPENDENCIES_MAPPED_PATCHES_BLOCKED_PENDING_NATIVE_PLAYER":
        errors.append("Phase 90 must retain its pending-native-player patch boundary")

    interactions = phase89.get("shared_interactions")
    event_profiles = phase125.get("event_resource_map")
    chains = phase90.get("chains")
    nodes = phase90.get("nodes")
    if not isinstance(interactions, list) or not isinstance(event_profiles, list) or not isinstance(chains, list) or not isinstance(nodes, list):
        errors.append("input reports are missing their interaction, resource, chain or node arrays")
        interactions = interactions if isinstance(interactions, list) else []
        event_profiles = event_profiles if isinstance(event_profiles, list) else []
        chains = chains if isinstance(chains, list) else []
        nodes = nodes if isinstance(nodes, list) else []

    interaction_by_id = {
        item.get("event_lock_id"): item for item in interactions if isinstance(item, dict)
    }
    profile_by_id = {
        item.get("event_lock_id"): item for item in event_profiles if isinstance(item, dict)
    }
    chain_by_id = {
        item.get("event_lock_id"): item for item in chains if isinstance(item, dict)
    }
    if sorted(interaction_by_id) != EXPECTED_EVENT_IDS:
        errors.append("Phase 89 must describe exactly the four shared event IDs 0, 1, 2 and 3")
    if sorted(profile_by_id) != EXPECTED_EVENT_IDS:
        errors.append("Phase 125 must describe exactly the four shared event IDs 0, 1, 2 and 3")
    if sorted(chain_by_id) != EXPECTED_EVENT_IDS:
        errors.append("Phase 90 must describe exactly the four corresponding mission refactor chains")

    node_index = {
        (item.get("source"), item.get("function")): item
        for item in nodes if isinstance(item, dict)
    }
    plan_interactions: list[dict[str, Any]] = []
    for event_id in EXPECTED_EVENT_IDS:
        interaction = interaction_by_id.get(event_id)
        profile = profile_by_id.get(event_id)
        chain = chain_by_id.get(event_id)
        if not interaction or not profile or not chain:
            continue

        mission = interaction.get("mission")
        routine = interaction.get("routine")
        source = interaction.get("source")
        source_hash = interaction.get("source_sha256")
        helper = interaction.get("helper")
        helper_source = interaction.get("helper_source")
        if (
            mission != profile.get("mission")
            or routine != profile.get("interaction")
            or interaction.get("event_lock_id") != profile.get("event_lock_id")
        ):
            errors.append(f"event {event_id} Phase 89 interaction does not match the Phase 125 resource profile")
        if chain.get("mission") != mission:
            errors.append(f"event {event_id} Phase 90 chain mission does not match Phase 89")
        if source_hashes.get(source) != source_hash:
            errors.append(f"event {event_id} source SHA-256 does not match the pinned source inventory")
        if interaction.get("safe_to_wire_event_lock") is not False:
            errors.append(f"event {event_id} must remain blocked until activator lineage is refactored")
        if interaction.get("has_explicit_player_context") is not False:
            errors.append(f"event {event_id} current report unexpectedly claims explicit player context")
        if not interaction.get("required_refactor"):
            errors.append(f"event {event_id} is missing its required player-context refactor")

        node = node_index.get((source, routine))
        if node is None:
            errors.append(f"event {event_id} handler is missing from the Phase 90 node graph")
        else:
            if node.get("line") != interaction.get("definition_line"):
                errors.append(f"event {event_id} handler definition line differs between Phase 89 and Phase 90")
            if node.get("role") not in ("shared_interaction_player_handler", "player_owned_rope_interaction", "player_weapon_state_handler", "player_upload_state_handler"):
                errors.append(f"event {event_id} handler node has an unexpected role")

        player_refactor = chain.get("player_refactor", [])
        if routine not in player_refactor:
            errors.append(f"event {event_id} handler is missing from the Phase 90 player-refactor sequence")
        if not chain.get("single_owner_rule"):
            errors.append(f"event {event_id} chain is missing its shared-state ownership rule")

        resource_ids = profile.get("resource_ids")
        if not isinstance(resource_ids, list) or not resource_ids or resource_ids != sorted(set(resource_ids)):
            errors.append(f"event {event_id} resource IDs must be non-empty, sorted and unique")
        elif resource_ids != EXPECTED_RESOURCE_MAP[event_id]:
            errors.append(f"event {event_id} does not match the Phase 125 resource profile pinned for this interaction")

        plan_interactions.append({
            "event_lock_id": event_id,
            "mission": mission,
            "handler": routine,
            "source_file": source,
            "source_sha256": source_hash,
            "definition_line": interaction.get("definition_line"),
            "parameters": interaction.get("parameters", []),
            "call_sites": interaction.get("call_sites", []),
            "trigger_helper": helper,
            "trigger_helper_source": helper_source,
            "current_player_context": {
                "target_level_player_references": interaction.get("target_level_player_references"),
                "helper_level_player_references": interaction.get("helper_level_player_references"),
                "captures_trigger_activator": interaction.get("target_captures_trigger_activator"),
                "helper_captures_trigger_activator": interaction.get("helper_captures_trigger_activator"),
                "has_explicit_player_context": interaction.get("has_explicit_player_context"),
                "safe_to_wire_event_lock": interaction.get("safe_to_wire_event_lock"),
            },
            "resource_ids": resource_ids,
            "resource_conflicts": [
                conflict for conflict in phase125.get("conflicts", [])
                if event_id in conflict.get("events", [])
            ],
            "phase90_player_refactor_sequence": player_refactor,
            "shared_state": chain.get("shared_state", []),
            "single_owner_rule": chain.get("single_owner_rule"),
            "blocker": interaction.get("reason"),
            "required_refactor": interaction.get("required_refactor"),
            "patch_authorized": False,
        })

    plan = {
        "schema_version": 1,
        "phase": 130,
        "title": "Mission handler migration plan and lineage consistency",
        "status": "STATIC_MIGRATION_PLAN_READY_BLOCKED_RUNTIME" if not errors else "FAIL",
        "source_archive": {
            "filename": phase89.get("input_archive"),
            "sha256_pinned_by_phase89_90_125": archive_hash,
            "source_files": [
                {"filename": name, "sha256": digest}
                for name, digest in sorted(source_hashes.items())
            ],
            "archive_reopened_in_phase130": False,
        },
        "interactions": plan_interactions,
        "migration_order": [
            "Prove a native Campaign Local Client 1 with independent controller, player state, camera and HUD.",
            "Add an activator-aware trigger path and propagate the validated player through the original handler call chain.",
            "Move player-owned state to the explicit player object while keeping mission-global state under one coordinator.",
            "Acquire the event resource set before shared-state mutation and release it on every completion, abort and failure path.",
            "Migrate one interaction at a time, compile and decompile round-trip the GSC, then test both players in the real mission.",
            "Validate death, checkpoint reload, mission transitions and player disconnect/reconnect before expanding coverage.",
        ],
        "runtime_preconditions": {
            "native_campaign_player_two": "NOT_PROVEN",
            "independent_controller_input": "NOT_PROVEN_IN_CAMPAIGN_RUNTIME",
            "independent_player_state": "NOT_PROVEN",
            "independent_camera_and_hud": "NOT_PROVEN",
            "checkpoint_and_respawn_persistence": "NOT_PROVEN",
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
            "This plan cross-checks the previously pinned Phase 89/90/125 reports; it does not reopen the user-owned source archive.",
            "The original mission handlers remain blocked because they currently lack validated per-player trigger activator lineage.",
            "The plan is not a GSC patch, compiled FastFile, EBOOT modification or playable co-op build.",
            "Native Campaign Player 2 and real two-controller Campaign behavior remain unproven.",
        ],
    }
    validation = {
        "schema_version": 1,
        "phase": 130,
        "title": "Mission handler migration plan consistency gate",
        "status": "PASS_STATIC_MIGRATION_PLAN" if not errors else "FAIL",
        "checks": {
            "source_archive_hash_is_consistent_across_pinned_reports": len(archive_hashes) == 1 and archive_hash == EXPECTED_SOURCE_ARCHIVE_SHA256,
            "phase89_and_phase90_source_hash_maps_match": map89_equals_map90(source_hashes, phase90),
            "four_interactions_match_phase125_resource_profiles": sorted(interaction_by_id) == EXPECTED_EVENT_IDS and sorted(profile_by_id) == EXPECTED_EVENT_IDS,
            "four_phase90_refactor_chains_are_present": sorted(chain_by_id) == EXPECTED_EVENT_IDS,
            "handler_nodes_match_source_and_definition_lines": not any("definition line differs" in error or "missing from the Phase 90 node graph" in error for error in errors),
            "all_handlers_remain_blocked_pending_player_context": all(
                interaction.get("safe_to_wire_event_lock") is False
                for interaction in interaction_by_id.values()
            ),
            "patch_authorization_remains_false": plan["authorization"]["mission_handler_patch_authorized"] is False,
            "native_campaign_player_two_remains_unproven": plan["authorization"]["native_campaign_player_two_proven"] is False,
        },
        "errors": errors,
    }
    return plan, validation


def map89_equals_map90(source_hashes: dict[str, str], phase90: dict[str, Any]) -> bool:
    return source_hashes == {
        name: item.get("sha256")
        for name, item in phase90.get("source_hashes", {}).items()
        if isinstance(item, dict)
    }


def load_inputs(project_root: Path) -> dict[str, Any]:
    reports = Path(project_root) / "reports"
    return {
        "phase89": json.loads((reports / "PHASE89_MISSION_EVENT_ACTIVATOR_AUDIT.json").read_text(encoding="utf-8")),
        "phase90": json.loads((reports / "PHASE90_MISSION_EVENT_REFACTOR_GRAPH.json").read_text(encoding="utf-8")),
        "phase125": json.loads((reports / "PHASE125_SHARED_RESOURCE_MAP.json").read_text(encoding="utf-8")),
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
    parser.add_argument("--plan-output", type=Path, default=default_root / "reports" / "PHASE130_MISSION_HANDLER_MIGRATION_PLAN.json")
    parser.add_argument("--validation-output", type=Path, default=default_root / "reports" / "PHASE130_VALIDATION.json")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)

    try:
        plan, validation = validate_migration_plan(**load_inputs(args.project_root))
        if validation["status"] == "PASS_STATIC_MIGRATION_PLAN":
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
    return 0 if validation["status"] == "PASS_STATIC_MIGRATION_PLAN" else 1


if __name__ == "__main__":
    raise SystemExit(main())
