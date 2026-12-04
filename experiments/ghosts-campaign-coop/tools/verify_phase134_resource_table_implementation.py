#!/usr/bin/env python3
"""Cross-check the GSC resource table and lock-state arrays against Phase 125."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any

EXPECTED_EVENT_RESOURCES = {
    0: [4],
    1: [5],
    2: [0, 1, 2],
    3: [0, 1, 3],
}
EXPECTED_RESOURCE_EVENTS = {
    0: [2, 3],
    1: [2, 3],
    2: [2],
    3: [3],
    4: [0],
    5: [1],
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def extract_function(source: str, name: str) -> str:
    match = re.search(rf"(?m)^\s*{re.escape(name)}\s*\([^)]*\)\s*\{{", source)
    if not match:
        raise ValueError(f"required GSC resource function is missing: {name}")
    opening = source.find("{", match.start())
    depth = 0
    for index in range(opening, len(source)):
        if source[index] == "{":
            depth += 1
        elif source[index] == "}":
            depth -= 1
            if depth == 0:
                return source[opening + 1:index]
    raise ValueError(f"GSC resource function has an unclosed body: {name}")


def validate_resource_table(
    source: str,
    *,
    phase85: dict[str, Any],
    phase125: dict[str, Any],
    phase132: dict[str, Any],
    source_path: str = "client/ps3/gsc/ghc_campaign_local_session.gsc",
    source_sha256: str | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    errors: list[str] = []
    names = (
        "ghc_campaign_event_lock_event_id_is_valid",
        "ghc_campaign_event_lock_resource_id_is_valid",
        "ghc_campaign_event_lock_event_allows_resource",
        "ghc_campaign_event_lock_resource_release_all_for_slot",
        "ghc_campaign_event_lock_resource_slot_has_active_for_event",
        "ghc_campaign_event_lock_state_is_valid",
        "ghc_campaign_event_lock_recover_transient_state",
        "ghc_campaign_event_lock_init",
    )
    bodies: dict[str, str] = {}
    for name in names:
        try:
            bodies[name] = extract_function(source, name)
        except ValueError as exc:
            errors.append(str(exc))

    event_valid = bodies.get(names[0], "")
    resource_valid = bodies.get(names[1], "")
    allows = bodies.get(names[2], "")
    release_all = bodies.get(names[3], "")
    has_active = bodies.get(names[4], "")
    state_valid = bodies.get(names[5], "")
    recover = bodies.get(names[6], "")
    init = bodies.get(names[7], "")

    if not all(re.search(rf"event_id\s*==\s*{value}\b", event_valid) for value in range(16)):
        errors.append("event ID validator must accept exactly the 16 allocated IDs 0 through 15")
    if not all(re.search(rf"resource_id\s*==\s*{value}\b", resource_valid) for value in range(6)):
        errors.append("resource ID validator must accept exactly resource IDs 0 through 5")
    if "return 0;" not in event_valid or "return 0;" not in resource_valid:
        errors.append("event and resource ID validators must reject all unallocated IDs")
    if re.search(r"event_id\s*==\s*(?:1[6-9]|[2-9]\d+|1\d{2,})\b", event_valid):
        errors.append("event ID validator must reject IDs 16 and above")
    if re.search(r"resource_id\s*==\s*(?:[6-9]|[1-9]\d+)\b", resource_valid):
        errors.append("resource ID validator must reject resource IDs 6 and above")

    for event_id, resource_ids in EXPECTED_EVENT_RESOURCES.items():
        for resource_id in resource_ids:
            pattern = rf"event_id\s*==\s*{event_id}\s*&&\s*\(?[\s\S]*?resource_id\s*==\s*{resource_id}"
            if not re.search(pattern, allows):
                errors.append(f"GSC event/resource allowlist is missing event {event_id} resource {resource_id}")
    if "return 0;" not in allows:
        errors.append("GSC event/resource allowlist must deny every unlisted pair")

    if "var_0 < 6" not in release_all:
        errors.append("resource abort cleanup must scan all six shared resource slots")
    if "level.ghc_campaign_event_lock_resource_owner[var_0] == slot" not in release_all:
        errors.append("resource abort cleanup must only clear leases owned by the requested player slot")
    if "level.ghc_campaign_event_lock_resource_owner[var_0] = -1" not in release_all or "level.ghc_campaign_event_lock_resource_event[var_0] = -1" not in release_all:
        errors.append("resource abort cleanup must clear both resource owner and event ID")
    if "return 1;" not in has_active.split("for (", 1)[0]:
        errors.append("active-resource query must fail closed when its state is invalid")
    if "var_0 < 6" not in has_active:
        errors.append("active-resource query must scan all six shared resource slots")

    expected_sizes = {
        "level.ghc_campaign_event_lock_owner.size != 16": "event owner table",
        "level.ghc_campaign_event_lock_active.size != 2": "player active-event table",
        "level.ghc_campaign_event_lock_complete.size != 16": "event completion table",
        "level.ghc_campaign_event_lock_resource_owner.size != 6": "resource owner table",
        "level.ghc_campaign_event_lock_resource_event.size != 6": "resource event table",
    }
    for expression, label in expected_sizes.items():
        if expression not in state_valid:
            errors.append(f"state validator must check the exact size of the {label}")
    for expression, label in (
        ("level.ghc_campaign_event_lock_owner[var_5] != var_4", "resource owner/event pair"),
        ("level.ghc_campaign_event_lock_active[var_4] != var_5", "resource slot active-event pair"),
        ("ghc_campaign_event_lock_event_allows_resource( var_5, var_3 )", "resource/event allowlist consistency"),
    ):
        if expression not in state_valid:
            errors.append(f"state validator must verify the {label}")
    for expression, label in (
        ("var_0 < 16", "event owner array"),
        ("var_1 < 2", "player active-event array"),
        ("var_2 < 6", "resource owner/event arrays"),
    ):
        if expression not in recover:
            errors.append(f"transient recovery must populate the {label}")
    if (
        "level.ghc_campaign_event_lock_initialized = 1" not in recover
        or "return ghc_campaign_event_lock_state_is_valid()" not in recover
        or "return ghc_campaign_event_lock_recover_transient_state()" not in init
    ):
        errors.append("initializer must use the guarded recovery path before declaring readiness")

    resources = phase125.get("resources", [])
    resource_index = {item.get("id"): item for item in resources if isinstance(item, dict)}
    if sorted(resource_index) != list(range(6)):
        errors.append("Phase 125 must define exactly resource IDs 0 through 5")
    for resource_id, expected_events in EXPECTED_RESOURCE_EVENTS.items():
        item = resource_index.get(resource_id)
        if not item or item.get("event_ids") != expected_events:
            errors.append(f"Phase 125 resource {resource_id} event membership differs from the canonical table")
    event_map = {
        item.get("event_lock_id"): item.get("resource_ids")
        for item in phase125.get("event_resource_map", [])
        if isinstance(item, dict)
    }
    if event_map != EXPECTED_EVENT_RESOURCES:
        errors.append("Phase 125 event resource map differs from the canonical GSC resource allowlist")

    if phase85.get("status") != "REUSABLE_CAMPAIGN_EVENT_LOCK_BUILT_AND_PINNED":
        errors.append("Phase 85 event-lock API is not in its expected built-and-pinned state")
    if phase85.get("implementation", {}).get("event_ids") != 16 or phase85.get("implementation", {}).get("player_slots") != 2:
        errors.append("Phase 85 API capacity must remain 16 event IDs and two player slots")
    if phase132.get("status") != "STATIC_LEASE_LIFECYCLE_VALIDATED_NOT_WIRED":
        errors.append("Phase 132 lifecycle plan is not in its expected not-wired state")
    phase132_map = {
        item.get("event_lock_id"): item.get("resource_ids_acquire_in_order")
        for item in phase132.get("leases", [])
        if isinstance(item, dict)
    }
    if phase132_map != EXPECTED_EVENT_RESOURCES:
        errors.append("Phase 132 lease plan differs from the canonical GSC resource table")
    if phase132.get("integration_boundary", {}).get("event_lock_api_wired_to_original_mission_events") is not False:
        errors.append("Phase 132 must keep original mission handlers unwired")

    plan = {
        "schema_version": 1,
        "phase": 134,
        "title": "GSC event/resource allowlist and lock-state table audit",
        "status": "RESOURCE_TABLE_IMPLEMENTATION_VALIDATED_NOT_WIRED" if not errors else "FAIL",
        "source": {
            "path": source_path,
            "sha256": source_sha256,
            "original_mission_handlers_modified": False,
        },
        "resource_allowlist": [
            {"event_lock_id": event_id, "resource_ids": resource_ids}
            for event_id, resource_ids in EXPECTED_EVENT_RESOURCES.items()
        ],
        "resource_membership": [
            {"resource_id": resource_id, "event_ids": event_ids}
            for resource_id, event_ids in EXPECTED_RESOURCE_EVENTS.items()
        ],
        "state_table_sizes": {
            "event_owner": 16,
            "player_active_event": 2,
            "event_complete": 16,
            "resource_owner": 6,
            "resource_event": 6,
        },
        "helper_checks": {
            "event_ids_limited_to_0_through_15": not any("event ID validator" in error for error in errors),
            "resource_ids_limited_to_0_through_5": not any("resource ID validator" in error for error in errors),
            "event_resource_allowlist_matches_phase125": not any("allowlist" in error or "event resource map" in error for error in errors),
            "abort_clears_all_owned_resource_slots": not any("resource abort cleanup" in error for error in errors),
            "invalid_active_resource_state_fails_closed": not any("fail closed" in error for error in errors),
            "state_validator_checks_all_table_sizes": not any("state validator" in error for error in errors),
            "initializer_populates_and_validates_all_tables": not any("initializer" in error for error in errors),
        },
        "integration_boundary": {
            "event_lock_api_wired_to_original_mission_handlers": False,
            "native_campaign_player_two_proven": False,
            "player_two": "NOT_PROVEN",
            "shared_interactions_ready": "0/4",
            "mission_handler_patch_authorized": False,
        },
        "limitations": [
            "The resource allowlist is verified against checked-in GSC and Phase 125 static metadata.",
            "The audit does not prove runtime lock behavior on a physical PS3.",
            "The four original mission handlers remain unwired and unchanged.",
            "Native Campaign Player 2 remains NOT_PROVEN.",
        ],
    }
    validation = {
        "schema_version": 1,
        "phase": 134,
        "title": "GSC resource table implementation validation",
        "status": "PASS_RESOURCE_TABLE_IMPLEMENTATION_NOT_WIRED" if not errors else "FAIL",
        "checks": plan["helper_checks"],
        "errors": errors,
    }
    return plan, validation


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


def load_inputs(project_root: Path) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], str, Path]:
    root = Path(project_root)
    reports = _reports_dir(root)
    source_path = _gsc_source_path(root)
    return (
        json.loads((reports / "PHASE85_EVENT_LOCK_API.json").read_text(encoding="utf-8")),
        json.loads((reports / "PHASE125_SHARED_RESOURCE_MAP.json").read_text(encoding="utf-8")),
        json.loads((reports / "PHASE132_EVENT_LOCK_LIFECYCLE_PLAN.json").read_text(encoding="utf-8")),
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
    parser.add_argument("--plan-output", type=Path, default=reports / "PHASE134_RESOURCE_TABLE_IMPLEMENTATION_PLAN.json")
    parser.add_argument("--validation-output", type=Path, default=reports / "PHASE134_VALIDATION.json")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    try:
        phase85, phase125, phase132, source, source_path = load_inputs(args.project_root)
        plan, validation = validate_resource_table(
            source,
            phase85=phase85,
            phase125=phase125,
            phase132=phase132,
            source_path="client/ps3/gsc/ghc_campaign_local_session.gsc",
            source_sha256=sha256_file(source_path),
        )
        if validation["status"] == "PASS_RESOURCE_TABLE_IMPLEMENTATION_NOT_WIRED":
            _write_json(args.plan_output, plan, args.overwrite)
        _write_json(args.validation_output, validation, args.overwrite)
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        print(f"FAIL: {exc}")
        return 2
    print(f"Plan: {plan['status']}")
    print(f"Validation: {validation['status']}")
    print("Resource IDs: 0-5")
    print("Player 2: NOT_PROVEN")
    for error in validation["errors"]:
        print(f"ERROR: {error}")
    return 0 if validation["status"] == "PASS_RESOURCE_TABLE_IMPLEMENTATION_NOT_WIRED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
