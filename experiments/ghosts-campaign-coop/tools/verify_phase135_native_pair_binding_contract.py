#!/usr/bin/env python3
"""Audit native Campaign player-pair binding, revalidation and invalidation in GSC."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any


FUNCTIONS = (
    "ghc_campaign_watch_native_session",
    "ghc_campaign_bind_native_local_pair",
    "ghc_campaign_clear_session_aliases",
    "ghc_campaign_invalidate_local_session",
    "ghc_campaign_native_pair_is_current",
    "ghc_campaign_player_for_slot",
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def extract_function(source: str, name: str) -> str:
    match = re.search(rf"(?m)^\s*{re.escape(name)}\s*\([^)]*\)\s*\{{", source)
    if not match:
        raise ValueError(f"required native-pair GSC function is missing: {name}")
    opening = source.find("{", match.start())
    depth = 0
    for index in range(opening, len(source)):
        if source[index] == "{":
            depth += 1
        elif source[index] == "}":
            depth -= 1
            if depth == 0:
                return source[opening + 1:index]
    raise ValueError(f"native-pair GSC function has an unclosed body: {name}")


def _ordered(body: str, first: str, second: str) -> bool:
    a = body.find(first)
    b = body.find(second)
    return a >= 0 and b >= 0 and a < b


def audit_native_pair_contract(
    source: str,
    *,
    phase85: dict[str, Any],
    phase88: dict[str, Any],
    phase134: dict[str, Any],
    source_path: str = "client/ps3/gsc/ghc_campaign_local_session.gsc",
    source_sha256: str | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    errors: list[str] = []
    bodies: dict[str, str] = {}
    for name in FUNCTIONS:
        try:
            bodies[name] = extract_function(source, name)
        except ValueError as exc:
            errors.append(str(exc))

    watcher = bodies.get("ghc_campaign_watch_native_session", "")
    bind = bodies.get("ghc_campaign_bind_native_local_pair", "")
    clear = bodies.get("ghc_campaign_clear_session_aliases", "")
    invalidate = bodies.get("ghc_campaign_invalidate_local_session", "")
    current = bodies.get("ghc_campaign_native_pair_is_current", "")
    player_for_slot = bodies.get("ghc_campaign_player_for_slot", "")

    for token, label in (
        ("level.ghc_campaign_session_ready = 0", "session ready flag"),
        ("level.ghc_campaign_player_0 = undefined", "primary alias"),
        ("level.ghc_campaign_player_1 = undefined", "secondary alias"),
        ("issplitscreen()", "native split-screen state"),
        ("var_0 != 2", "exactly two native split-screen players"),
        ("level.ghc_campaign_player_0 = var_2", "primary native entity"),
        ("level.ghc_campaign_player_1 = var_2", "secondary native entity"),
    ):
        if token not in bind:
            errors.append(f"native pair bind must validate and assign the {label}")

    if "level.ghc_campaign_session_status = 4" not in bind or "level.ghc_campaign_session_status = 5" not in bind:
        errors.append("native pair bind must reject duplicate primary and duplicate secondary identities")
    if "level.ghc_campaign_session_status = 6" not in bind:
        errors.append("native pair bind must reject any count other than exactly two")
    if not _ordered(bind, "level.player = level.ghc_campaign_player_0", "level.playengineeffects = level.ghc_campaign_player_1"):
        errors.append("Campaign aliases must be assigned from the validated primary and secondary entities")
    if not _ordered(bind, "ghc_campaign_event_lock_init()", "level.ghc_campaign_session_ready = 1"):
        errors.append("event-lock initialization must succeed before the native session is marked ready")
    if not _ordered(bind, "ghc_campaign_drill_state_init()", "level.ghc_campaign_session_ready = 1"):
        errors.append("per-player drill state must be initialized before the native session is marked ready")

    for token, label in (
        ("!issplitscreen()", "active native split-screen"),
        ("!level.ghc_campaign_player_0 issplitscreenplayer()", "primary split-screen identity"),
        ("!level.ghc_campaign_player_0 issplitscreenplayerprimary()", "primary identity flag"),
        ("!level.ghc_campaign_player_1 issplitscreenplayer()", "secondary split-screen identity"),
        ("level.ghc_campaign_player_1 issplitscreenplayerprimary()", "secondary identity flag"),
        ('getentarray( "player", "classname" )', "fresh engine player array"),
        ("var_1 != 2 || !var_2 || !var_3", "exact native-pair membership"),
    ):
        if token not in current:
            errors.append(f"native pair revalidation must check {label}")
    if "level.playerpiggyback = var_0" not in current:
        errors.append("native pair revalidation must refresh the original Campaign player array")
    if "else\n            return 0;" not in current:
        errors.append("native pair revalidation must reject unexpected third split-screen entities")

    if not _ordered(watcher, "ghc_campaign_native_pair_is_current()", "level.player == level.ghc_campaign_player_0"):
        errors.append("session watcher must verify the native pair before trusting Campaign aliases")
    if "var_0 >= 8" not in watcher or "ghc_campaign_invalidate_local_session()" not in watcher:
        errors.append("session watcher must invalidate after eight consecutive stale-pair checks")
    if "issplitscreen() && isdefined( var_1 ) && var_1.size >= 2" not in watcher:
        errors.append("session watcher must wait for an active two-player engine array before attempting rebind")
    if "wait 0.25;" not in watcher:
        errors.append("session watcher retry cadence must remain 250 ms")
    if not _ordered(watcher, "if ( isdefined( level.ghc_campaign_session_ready )", "wait 0.25;"):
        errors.append("session watcher must poll both ready and rebind states before its retry wait")
    if not _ordered(watcher, "if ( isdefined( level.ghc_campaign_session_ready )\n        && level.ghc_campaign_session_ready )\n        ghc_campaign_invalidate_local_session();", "level.ghc_campaign_session_monitor_active = undefined"):
        errors.append("session watcher shutdown must invalidate a ready native pair before stopping")

    for token, label in (
        ("ghc_campaign_event_lock_clear_active()", "active event/resource locks"),
        ("ghc_campaign_drill_abort_slot( 0 )", "primary drill state"),
        ("ghc_campaign_drill_abort_slot( 1 )", "secondary drill state"),
        ("ghc_campaign_clear_session_aliases()", "Campaign player aliases"),
        ("level.ghc_campaign_session_ready = 0", "session ready state"),
        ("level.ghc_campaign_session_status = 8", "invalidated session status"),
    ):
        if token not in invalidate:
            errors.append(f"session invalidation must clear {label}")

    if 'getentarray( "player", "classname" )' not in clear or "level.playerpiggyback = var_0" not in clear:
        errors.append("session alias cleanup must rebuild the original playerpiggyback array from live engine entities")
    if "level.playengineeffects = undefined" not in clear or "level.ghc_campaign_player_1 = undefined" not in clear:
        errors.append("session alias cleanup must clear the secondary alias and secondary identity")
    if "level.player = var_1" not in clear or "level.player = var_2" not in clear:
        errors.append("session alias cleanup must restore a live primary/fallback player when one remains")

    if "if ( !isdefined( level.ghc_campaign_session_ready )" not in player_for_slot:
        errors.append("player-for-slot lookup must fail closed while the native session is not ready")
    if "return level.ghc_campaign_player_0" not in player_for_slot or "return level.ghc_campaign_player_1" not in player_for_slot:
        errors.append("player-for-slot lookup must return the exact validated native entity for each slot")

    if re.search(r"\b(spawn|cloneplayer|createplayer)\s*\(", bind, re.IGNORECASE):
        errors.append("native pair bind must not spawn, clone or create player entities")
    if phase85.get("status") != "REUSABLE_CAMPAIGN_EVENT_LOCK_BUILT_AND_PINNED":
        errors.append("Phase 85 event-lock API is not in its expected built-and-pinned state")
    if phase88.get("integration_status") != "PLANNED_NOT_WIRED_TO_ORIGINAL_MISSION_HANDLERS" or phase88.get("mission_handlers_modified") is not False:
        errors.append("Phase 88 must keep original mission handlers unchanged and unwired")
    if phase134.get("status") != "RESOURCE_TABLE_IMPLEMENTATION_VALIDATED_NOT_WIRED":
        errors.append("Phase 134 resource table implementation is not in its expected not-wired state")

    plan = {
        "schema_version": 1,
        "phase": 135,
        "title": "Native Campaign local-player pair binding and invalidation audit",
        "status": "NATIVE_PAIR_BINDING_CONTRACT_VALIDATED_NOT_PROVEN" if not errors else "FAIL",
        "source": {
            "path": source_path,
            "sha256": source_sha256,
            "original_mission_handlers_modified": False,
        },
        "binding_contract": {
            "requires_native_issplitscreen": True,
            "requires_exactly_two_native_split_screen_players": True,
            "requires_one_primary_and_one_secondary_identity": True,
            "campaign_primary_alias": "level.player",
            "campaign_secondary_alias": "level.playengineeffects",
            "event_lock_initialized_before_session_ready": True,
            "fresh_player_array_revalidated_after_binding": True,
            "stale_pair_invalidation_threshold": 8,
            "watcher_retry_interval_ms": 250,
            "session_invalidation_clears_event_locks_and_drill_state": True,
            "session_cleanup_rebuilds_original_playerpiggyback": True,
            "creates_or_clones_players": False,
        },
        "helper_checks": {
            "bind_rejects_missing_or_duplicate_native_identities": not any("duplicate primary" in error or "exactly two" in error for error in errors),
            "aliases_point_to_validated_primary_and_secondary": not any("Campaign aliases" in error for error in errors),
            "event_lock_and_drill_init_precede_ready_flag": not any("before the native session is marked ready" in error for error in errors),
            "native_pair_revalidation_uses_fresh_engine_array": not any("native pair revalidation" in error for error in errors),
            "watcher_rebind_and_invalidation_lifecycle_is_safe": not any("session watcher" in error for error in errors),
            "invalidation_clears_all_player_owned_state": not any("session invalidation" in error for error in errors),
            "cleanup_restores_original_campaign_player_array": not any("session alias cleanup" in error for error in errors),
            "player_lookup_is_bound_to_validated_slots": not any("player-for-slot" in error for error in errors),
            "native_players_are_never_created_or_cloned": not any("must not spawn" in error for error in errors),
        },
        "runtime_boundary": {
            "native_campaign_player_two_proven": False,
            "physical_ps3_tested": False,
            "independent_controller_input": "NOT_PROVEN",
            "independent_camera_and_hud": "NOT_PROVEN",
            "player_two": "NOT_PROVEN",
            "shared_interactions_ready": "0/4",
            "mission_handler_patch_authorized": False,
        },
        "limitations": [
            "This audit verifies the source-level binding contract only; it does not prove that the engine exposes two native local players in Campaign.",
            "The trigger argument semantics and Local Client 1 lifecycle still require physical PS3 capture and testing.",
            "No original Black Ice, Carrier or Cornered mission handler is modified or wired by this phase.",
            "Native Campaign Player 2 remains NOT_PROVEN.",
        ],
    }
    validation = {
        "schema_version": 1,
        "phase": 135,
        "title": "Native Campaign pair binding contract validation",
        "status": "PASS_NATIVE_PAIR_BINDING_CONTRACT_NOT_PROVEN" if not errors else "FAIL",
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
        json.loads((reports / "PHASE88_MISSION_EVENT_LOCK_MAP.json").read_text(encoding="utf-8")),
        json.loads((reports / "PHASE134_RESOURCE_TABLE_IMPLEMENTATION_PLAN.json").read_text(encoding="utf-8")),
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
    parser.add_argument("--plan-output", type=Path, default=reports / "PHASE135_NATIVE_PAIR_BINDING_PLAN.json")
    parser.add_argument("--validation-output", type=Path, default=reports / "PHASE135_VALIDATION.json")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    try:
        phase85, phase88, phase134, source, source_path = load_inputs(args.project_root)
        plan, validation = audit_native_pair_contract(
            source,
            phase85=phase85,
            phase88=phase88,
            phase134=phase134,
            source_path="client/ps3/gsc/ghc_campaign_local_session.gsc",
            source_sha256=sha256_file(source_path),
        )
        if validation["status"] == "PASS_NATIVE_PAIR_BINDING_CONTRACT_NOT_PROVEN":
            _write_json(args.plan_output, plan, args.overwrite)
        _write_json(args.validation_output, validation, args.overwrite)
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        print(f"FAIL: {exc}")
        return 2
    print(f"Plan: {plan['status']}")
    print(f"Validation: {validation['status']}")
    print("Native Campaign Player 2: NOT_PROVEN")
    print("Original mission handlers: NOT WIRED")
    for error in validation["errors"]:
        print(f"ERROR: {error}")
    return 0 if validation["status"] == "PASS_NATIVE_PAIR_BINDING_CONTRACT_NOT_PROVEN" else 1


if __name__ == "__main__":
    raise SystemExit(main())
