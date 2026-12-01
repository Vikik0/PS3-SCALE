#!/usr/bin/env python3
"""Verify parity between the canonical mission resource map, GSC bridge and C host model."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any


def _mask_noncode(source: str) -> str:
    """Mask comments and quoted strings while preserving offsets and newlines."""
    out = list(source)
    index = 0
    quote: str | None = None
    line_comment = False
    block_comment = False
    escaped = False

    while index < len(source):
        char = source[index]
        next_char = source[index + 1] if index + 1 < len(source) else ""

        if line_comment:
            if char == "\n":
                line_comment = False
            else:
                out[index] = " "
            index += 1
            continue

        if block_comment:
            if char == "*" and next_char == "/":
                out[index] = out[index + 1] = " "
                block_comment = False
                index += 2
            else:
                if char != "\n":
                    out[index] = " "
                index += 1
            continue

        if quote:
            if char != "\n":
                out[index] = " "
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = None
            index += 1
            continue

        if char == "/" and next_char == "/":
            out[index] = out[index + 1] = " "
            line_comment = True
            index += 2
            continue
        if char == "/" and next_char == "*":
            out[index] = out[index + 1] = " "
            block_comment = True
            index += 2
            continue
        if char in ('"', "'"):
            out[index] = " "
            quote = char
        index += 1

    return "".join(out)


def _function_body(source: str, name: str) -> str | None:
    masked = _mask_noncode(source)
    pattern = re.compile(
        rf"(?m)^[ \t]*(?:static[ \t]+)?"
        rf"(?:(?:int|void|uint8_t|GhcCampaignEventLockStatus)[ \t]+)?"
        rf"{re.escape(name)}[ \t]*\([^;{{}}]*\)[ \t]*\{{"
    )
    match = pattern.search(masked)
    if not match:
        return None

    opening = match.end() - 1
    depth = 0
    for index in range(opening, len(masked)):
        if masked[index] == "{":
            depth += 1
        elif masked[index] == "}":
            depth -= 1
            if depth == 0:
                return source[opening + 1:index]
    return None


def _if_conditions(body: str) -> list[str]:
    masked = _mask_noncode(body)
    conditions: list[str] = []
    cursor = 0

    while cursor < len(masked):
        match = re.search(r"\bif\s*\(", masked[cursor:])
        if not match:
            break
        opening = cursor + match.end() - 1
        depth = 1
        index = opening + 1
        while index < len(masked) and depth:
            if masked[index] == "(":
                depth += 1
            elif masked[index] == ")":
                depth -= 1
            index += 1
        if depth:
            break
        condition = masked[opening + 1:index - 1]
        if re.search(r"\bevent_id\b", condition) and re.search(r"\bresource_id\b", condition):
            conditions.append(condition)
        cursor = index

    return conditions


def _parse_event_resource_mapping(
    body: str | None,
    enum_values: dict[str, int] | None = None,
) -> tuple[dict[int, list[int]], list[str]]:
    errors: list[str] = []
    mapping: dict[int, set[int]] = {}

    if body is None:
        return {}, ["required event-resource mapping function is missing"]

    for condition in _if_conditions(body):
        event_tokens = re.findall(r"\bevent_id\s*==\s*(\d+)", condition)
        if len(set(event_tokens)) != 1:
            errors.append("event-resource condition must identify exactly one event ID")
            continue
        event_id = int(event_tokens[0])
        resource_tokens = re.findall(
            r"\bresource_id\s*==\s*([A-Za-z_][A-Za-z0-9_]*|\d+)",
            condition,
        )
        if not resource_tokens:
            errors.append(f"event {event_id} has no resource IDs in its condition")
            continue

        for token in resource_tokens:
            if token.isdigit():
                resource_id = int(token)
            elif enum_values is not None and token in enum_values:
                resource_id = enum_values[token]
            else:
                errors.append(f"unknown resource enum in event {event_id}: {token}")
                continue
            mapping.setdefault(event_id, set()).add(resource_id)

    return {event: sorted(resources) for event, resources in sorted(mapping.items())}, errors


def _expected_mapping(data: dict[str, Any]) -> tuple[dict[int, list[int]], list[str]]:
    errors: list[str] = []
    resources = data.get("resources")
    events = data.get("event_resource_map")
    if not isinstance(resources, list) or not isinstance(events, list):
        return {}, ["canonical resource map must contain resources and event_resource_map arrays"]

    resource_ids = [item.get("id") for item in resources if isinstance(item, dict)]
    if resource_ids != list(range(6)):
        errors.append("canonical resource IDs must be exactly 0 through 5 in order")

    mapping: dict[int, list[int]] = {}
    for item in events:
        if not isinstance(item, dict):
            errors.append("event resource entries must be objects")
            continue
        event_id = item.get("event_lock_id")
        ids = item.get("resource_ids")
        if not isinstance(event_id, int) or isinstance(event_id, bool):
            errors.append("event_lock_id must be an integer")
            continue
        if event_id in mapping:
            errors.append(f"duplicate event resource profile: {event_id}")
            continue
        if not isinstance(ids, list) or not ids:
            errors.append(f"event {event_id} must have a non-empty resource list")
            continue
        if any(not isinstance(value, int) or isinstance(value, bool) for value in ids):
            errors.append(f"event {event_id} resource IDs must be integers")
            continue
        if ids != sorted(set(ids)):
            errors.append(f"event {event_id} resource IDs must be sorted and unique")
        if any(value not in resource_ids for value in ids):
            errors.append(f"event {event_id} references an unknown resource ID")
        mapping[event_id] = ids

    if sorted(mapping) != [0, 1, 2, 3]:
        errors.append("the four shared interactions must map exactly to event IDs 0, 1, 2 and 3")

    return mapping, errors


def _conflicts(mapping: dict[int, list[int]]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    event_ids = sorted(mapping)
    for index, left in enumerate(event_ids):
        for right in event_ids[index + 1:]:
            shared = sorted(set(mapping[left]) & set(mapping[right]))
            if shared:
                result.append({"events": [left, right], "resource_ids": shared})
    return result


def validate_contract(
    resource_map: dict[str, Any],
    gsc_source: str,
    c_model_source: str,
    c_header_source: str,
    phase126_validation: dict[str, Any],
) -> dict[str, Any]:
    errors: list[str] = []
    expected, map_errors = _expected_mapping(resource_map)
    errors.extend(map_errors)

    enum_values = {
        name: int(value)
        for name, value in re.findall(
            r"\b(GHC_CAMPAIGN_RESOURCE_[A-Z0-9_]+)\s*=\s*(\d+)",
            c_header_source,
        )
    }
    if sorted(enum_values.values()) != list(range(6)):
        errors.append("C resource enum must define each resource ID from 0 through 5 exactly once")

    gsc_body = _function_body(gsc_source, "ghc_campaign_event_lock_event_allows_resource")
    gsc_mapping, gsc_errors = _parse_event_resource_mapping(gsc_body)
    errors.extend(f"GSC mapping: {item}" for item in gsc_errors)

    c_body = _function_body(c_model_source, "event_allows_resource")
    c_mapping, c_errors = _parse_event_resource_mapping(c_body, enum_values)
    errors.extend(f"C model mapping: {item}" for item in c_errors)

    if gsc_mapping != expected:
        errors.append(f"GSC event-resource mapping differs from canonical map: {gsc_mapping}")
    if c_mapping != expected:
        errors.append(f"C host-model event-resource mapping differs from canonical map: {c_mapping}")

    resource_count_match = re.search(
        r"#define\s+GHC_CAMPAIGN_EVENT_LOCK_RESOURCE_COUNT\s+(\d+)u",
        c_header_source,
    )
    if not resource_count_match or int(resource_count_match.group(1)) != len(resource_map.get("resources", [])):
        errors.append("C resource count does not match the canonical resource map")

    gsc_acquire = _function_body(gsc_source, "ghc_campaign_event_lock_resource_set_acquire")
    gsc_release = _function_body(gsc_source, "ghc_campaign_event_lock_resource_set_release")
    c_acquire = _function_body(c_model_source, "ghc_campaign_event_lock_model_resource_set_acquire")
    c_release = _function_body(c_model_source, "ghc_campaign_event_lock_model_resource_set_release")

    for label, body in (
        ("GSC acquire", gsc_acquire),
        ("GSC release", gsc_release),
        ("C model acquire", c_acquire),
        ("C model release", c_release),
    ):
        if body is None:
            errors.append(f"{label} function is missing")
        elif re.search(r"\b(wait|thread|sleep)\b", _mask_noncode(body), re.IGNORECASE):
            errors.append(f"{label} critical section must not wait, yield or start a thread")

    gsc_acquire_order = bool(
        gsc_acquire
        and 0 <= gsc_acquire.find("resource_owner[var_2] != -1")
        < gsc_acquire.find("resource_owner[var_2] = var_0")
    )
    gsc_release_order = bool(
        gsc_release
        and 0 <= gsc_release.find("resource_owner[var_2] != var_0")
        < gsc_release.find("resource_owner[var_2] = -1")
    )
    c_acquire_order = bool(
        c_acquire
        and 0 <= c_acquire.find("resource_owner_by_resource[resource_id] != GHC_CAMPAIGN_EVENT_LOCK_NO_OWNER")
        < c_acquire.find("resource_owner_by_resource[resource_id] = (int8_t)player_slot")
    )
    c_release_order = bool(
        c_release
        and 0 <= c_release.find("resource_owner_by_resource[resource_id] != player_slot")
        < c_release.find("resource_owner_by_resource[resource_id] = GHC_CAMPAIGN_EVENT_LOCK_NO_OWNER")
    )

    if not gsc_acquire_order:
        errors.append("GSC acquire must validate the full set before assigning resource owners")
    if not gsc_release_order:
        errors.append("GSC release must validate full ownership before clearing resource owners")
    if not c_acquire_order:
        errors.append("C model acquire must validate the full set before assigning resource owners")
    if not c_release_order:
        errors.append("C model release must validate full ownership before clearing resource owners")

    actual_conflicts = _conflicts(expected)
    expected_conflicts = [{"events": [2, 3], "resource_ids": [0, 1]}]
    if actual_conflicts != expected_conflicts:
        errors.append(f"shared-resource conflict map changed unexpectedly: {actual_conflicts}")
    if resource_map.get("conflicts") != actual_conflicts:
        errors.append("canonical conflict summary does not match its event resource map")

    runtime = phase126_validation.get("runtime_boundary", {})
    runtime_boundary_preserved = (
        runtime.get("physical_ps3_tested") is False
        and runtime.get("native_campaign_player_two_proven") is False
        and runtime.get("player_two") == "NOT_PROVEN"
        and runtime.get("shared_interactions_ready") == "0/4"
        and runtime.get("original_mission_handlers_modified") is False
    )
    if not runtime_boundary_preserved:
        errors.append("Phase 126 runtime boundary must remain explicitly unproven until real evidence is recorded")

    checks = {
        "canonical_map_has_four_sorted_event_profiles": not map_errors,
        "gsc_mapping_matches_canonical_map": gsc_mapping == expected,
        "c_model_mapping_matches_canonical_map": c_mapping == expected,
        "resource_count_matches_canonical_map": bool(resource_count_match)
        and int(resource_count_match.group(1)) == len(resource_map.get("resources", [])),
        "gsc_acquire_is_validate_then_commit": gsc_acquire_order,
        "gsc_release_is_validate_then_clear": gsc_release_order,
        "c_model_acquire_is_validate_then_commit": c_acquire_order,
        "c_model_release_is_validate_then_clear": c_release_order,
        "critical_sections_are_non_yielding": not any(
            re.search(r"\b(wait|thread|sleep)\b", _mask_noncode(body), re.IGNORECASE)
            for body in (gsc_acquire, gsc_release, c_acquire, c_release)
            if body is not None
        ),
        "only_cornered_events_two_and_three_share_resources": actual_conflicts == expected_conflicts,
        "phase126_runtime_boundary_remains_unproven": runtime_boundary_preserved,
    }

    event_resource_map = [
        {
            "event_lock_id": item["event_lock_id"],
            "mission": item["mission"],
            "interaction": item["interaction"],
            "resource_ids": item["resource_ids"],
        }
        for item in resource_map.get("event_resource_map", [])
        if isinstance(item, dict)
    ]

    return {
        "schema_version": 1,
        "phase": 127,
        "title": "Mission event resource-profile parity and atomicity gate",
        "status": "STATIC_CONTRACT_PARITY_PASS" if not errors else "FAIL",
        "checks": checks,
        "event_resource_map": event_resource_map,
        "conflicts": actual_conflicts,
        "runtime_boundary": {
            "physical_ps3_tested": False,
            "native_campaign_player_two_proven": False,
            "player_two": "NOT_PROVEN",
            "shared_interactions_ready": "0/4",
            "original_mission_handlers_modified": False,
            "retail_eboot_modified": False,
            "retail_self_modified": False,
            "retail_fastfiles_modified": False,
        },
        "errors": errors,
    }


def load_project(project_root: Path) -> dict[str, Any]:
    reports = project_root / "reports"
    client = project_root / "client" / "ps3"
    tests = project_root / "tests"
    return {
        "resource_map": json.loads((reports / "PHASE125_SHARED_RESOURCE_MAP.json").read_text(encoding="utf-8")),
        "gsc_source": (client / "gsc" / "ghc_campaign_local_session.gsc").read_text(encoding="utf-8"),
        "c_model_source": (tests / "campaign_event_lock_model.c").read_text(encoding="utf-8"),
        "c_header_source": (tests / "campaign_event_lock_model.h").read_text(encoding="utf-8"),
        "phase126_validation": json.loads((reports / "PHASE126_VALIDATION.json").read_text(encoding="utf-8")),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--project-root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="Ghosts Campaign Co-op project directory",
    )
    parser.add_argument("--output", type=Path, help="optional JSON report output path")
    args = parser.parse_args()

    report = validate_contract(**load_project(args.project_root))
    encoded = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(encoded, encoding="utf-8")
    print(encoded, end="")
    return 0 if report["status"] == "STATIC_CONTRACT_PARITY_PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
