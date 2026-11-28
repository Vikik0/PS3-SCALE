#!/usr/bin/env python3
"""Validate operator-supplied native Campaign player-pair runtime observations.

This tool validates evidence; it does not collect PS3 memory or infer missing
addresses. A structural PASS requires a stable pair with distinct native clients, input
ports, player structures, camera/HUD ownership, and Campaign aliases. Optional
behavior samples are evaluated separately and never authenticate their source.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

EXPECTED_TITLE_ID = "BLUS31270"
EXPECTED_TITLE_UPDATE = "01.16"
DEFAULT_MAX_SAMPLE_GAP_MS = 1000
DEFAULT_MOVEMENT_EPSILON = 0.01
ADDRESS_RE = re.compile(r"^0x[0-9a-fA-F]{8,16}$")
REQUIRED_PLAYER_FIELDS = (
    "entity_id",
    "local_client_index",
    "controller_port",
    "is_splitscreen_player",
    "is_primary",
    "gentity_address",
    "gclient_address",
    "player_state_address",
    "camera_state_address",
    "hud_state_address",
    "camera_owner_entity_id",
    "hud_owner_entity_id",
)


def _address(value: Any) -> bool:
    return (
        isinstance(value, str)
        and ADDRESS_RE.fullmatch(value) is not None
        and int(value, 16) != 0
    )


def _is_explicit_pair_loss(observation: dict[str, Any]) -> bool:
    """Return true only for an observed split-screen loss or sub-two-player array.

    A malformed pointer, alias mismatch, or other structural validation error
    is not evidence that the native pair disconnected and must not be used to
    claim a reconnect/rebind cycle.
    """
    if observation.get("split_screen") is False:
        return True
    players = observation.get("players")
    count = observation.get("player_array_count")
    return (
        type(count) is int
        and count < 2
        and isinstance(players, list)
        and len(players) < 2
    )


def _valid_observation(observation: dict[str, Any]) -> tuple[bool, str, tuple | None]:
    split_screen = observation["split_screen"]
    players = observation["players"]
    player_array_count = observation["player_array_count"]

    if split_screen is not True:
        return False, "split_screen_not_active", None
    if player_array_count != len(players):
        return False, "player_array_count_mismatch", None
    if player_array_count != 2 or len(players) != 2:
        return False, "native_player_count_not_two", None

    for player in players:
        if not isinstance(player, dict):
            return False, "player_record_not_object", None
        missing = [field for field in REQUIRED_PLAYER_FIELDS if field not in player]
        if missing:
            return False, "missing_player_fields:" + ",".join(missing), None
        if not isinstance(player["entity_id"], str) or not player["entity_id"].strip():
            return False, "invalid_entity_id", None
        if type(player["local_client_index"]) is not int or player["local_client_index"] not in (0, 1):
            return False, "invalid_local_client_index", None
        if type(player["controller_port"]) is not int or player["controller_port"] not in (0, 1):
            return False, "invalid_controller_port", None
        if type(player["is_splitscreen_player"]) is not bool or type(player["is_primary"]) is not bool:
            return False, "non_boolean_player_flags", None
        if player["is_splitscreen_player"] is not True:
            return False, "player_not_native_split_screen", None
        for field in (
            "gentity_address",
            "gclient_address",
            "player_state_address",
            "camera_state_address",
            "hud_state_address",
        ):
            if not _address(player[field]):
                return False, "invalid_" + field, None
        if player["camera_owner_entity_id"] != player["entity_id"]:
            return False, "camera_owner_mismatch", None
        if player["hud_owner_entity_id"] != player["entity_id"]:
            return False, "hud_owner_mismatch", None

    if {p["local_client_index"] for p in players} != {0, 1}:
        return False, "local_client_indices_not_distinct", None
    if {p["controller_port"] for p in players} != {0, 1}:
        return False, "controller_ports_not_distinct", None
    if {p["is_primary"] for p in players} != {False, True}:
        return False, "primary_secondary_roles_invalid", None

    for field in (
        "entity_id",
        "gentity_address",
        "gclient_address",
        "player_state_address",
        "camera_state_address",
        "hud_state_address",
    ):
        if len({p[field] for p in players}) != 2:
            return False, field + "_not_distinct", None

    primary = next(p for p in players if p["is_primary"])
    secondary = next(p for p in players if not p["is_primary"])
    if observation.get("level_player_entity_id") != primary["entity_id"]:
        return False, "level_player_alias_mismatch", None
    if observation.get("playengineeffects_entity_id") != secondary["entity_id"]:
        return False, "playengineeffects_alias_mismatch", None

    signature = tuple(
        (
            p["local_client_index"],
            p["controller_port"],
            p["entity_id"],
            p["gentity_address"].lower(),
            p["gclient_address"].lower(),
            p["player_state_address"].lower(),
            p["camera_state_address"].lower(),
            p["hud_state_address"].lower(),
            p["is_primary"],
        )
        for p in sorted(players, key=lambda item: item["local_client_index"])
    )
    return True, "valid_native_pair", signature



def _vector3(value: Any) -> tuple[float, float, float] | None:
    if not isinstance(value, list) or len(value) != 3:
        return None
    coordinates = []
    for component in value:
        if isinstance(component, bool) or not isinstance(component, (int, float)):
            return None
        if not math.isfinite(float(component)):
            return None
        coordinates.append(float(component))
    return tuple(coordinates)


def _viewport_bounds(value: Any) -> tuple[float, float, float, float] | None:
    if not isinstance(value, dict):
        return None
    values = []
    for field in ("x", "y", "width", "height"):
        component = value.get(field)
        if isinstance(component, bool) or not isinstance(component, (int, float)):
            return None
        if not math.isfinite(float(component)):
            return None
        values.append(float(component))
    x, y, width, height = values
    if x < 0 or y < 0 or width <= 0 or height <= 0:
        return None
    return (x, y, x + width, y + height)


def _viewports_overlap(first: tuple, second: tuple) -> bool:
    return (
        min(first[2], second[2]) > max(first[0], second[0])
        and min(first[3], second[3]) > max(first[1], second[1])
    )


def _distance(first: tuple, second: tuple) -> float:
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(first, second)))


def _validate_behavior_samples(
    samples: Any,
    pair_signature: tuple | None,
    movement_epsilon: float = DEFAULT_MOVEMENT_EPSILON,
) -> dict[str, Any]:
    result = {
        "status": "NOT_PROVIDED" if samples is None else "INCOMPLETE_OR_INVALID_BEHAVIORAL_EVIDENCE",
        "sample_count": len(samples) if isinstance(samples, list) else 0,
        "movement_epsilon": movement_epsilon,
        "controller_ports_tested": [],
        "camera_hud_ports_tested": [],
        "independent_controller_behavior_validated": False,
        "camera_hud_ownership_and_viewports_validated": False,
        "behavioral_independence_validated": False,
        "errors": [],
    }
    if samples is None:
        return result
    if not isinstance(samples, list) or not samples:
        result["errors"].append({"index": None, "category": "general", "reason": "behavior_samples_must_be_a_non_empty_array"})
        return result
    if pair_signature is None:
        result["errors"].append({"index": None, "category": "general", "reason": "stable_native_pair_required_before_behavior_validation"})
        return result

    expected_by_port = {
        row[1]: {"entity_id": row[2], "local_client_index": row[0]}
        for row in pair_signature
    }
    expected_by_entity = {row[2]: row[0] for row in pair_signature}
    controller_ports = set()
    camera_hud_ports = set()
    controller_errors = []
    camera_errors = []
    general_errors = []
    previous_timestamp = -1

    def add_error(target: list, index: int, reason: str) -> None:
        target.append({"index": index, "reason": reason})

    for index, sample in enumerate(samples):
        if not isinstance(sample, dict):
            add_error(general_errors, index, "behavior_sample_not_object")
            continue

        timestamp = sample.get("timestamp_ms")
        if type(timestamp) is not int or timestamp < 0:
            add_error(general_errors, index, "timestamp_ms_must_be_non_negative_integer")
        elif timestamp <= previous_timestamp:
            add_error(general_errors, index, "behavior_timestamps_must_be_strictly_increasing")
        else:
            previous_timestamp = timestamp

        port = sample.get("controller_port")
        expected = expected_by_port.get(port) if type(port) is int else None
        if expected is None:
            add_error(controller_errors, index, "controller_port_not_mapped_to_stable_pair")
        else:
            input_buttons = sample.get("input_buttons")
            forwardmove = sample.get("input_forwardmove")
            rightmove = sample.get("input_rightmove")
            if type(input_buttons) is not int or input_buttons < 0:
                add_error(controller_errors, index, "input_buttons_must_be_non_negative_integer")
            if type(forwardmove) is not int or not -127 <= forwardmove <= 127:
                add_error(controller_errors, index, "input_forwardmove_must_be_int8")
            if type(rightmove) is not int or not -127 <= rightmove <= 127:
                add_error(controller_errors, index, "input_rightmove_must_be_int8")
            if type(forwardmove) is int and type(rightmove) is int and forwardmove == 0 and rightmove == 0:
                add_error(controller_errors, index, "controller_sample_has_no_movement_input")

            controlled_id = sample.get("controlled_entity_id")
            other_id = sample.get("other_entity_id")
            other = next(
                (value for value in expected_by_port.values() if value["entity_id"] != expected["entity_id"]),
                None,
            )
            if controlled_id != expected["entity_id"]:
                add_error(controller_errors, index, "controller_port_to_controlled_entity_mismatch")
            if other is None or other_id != other["entity_id"]:
                add_error(controller_errors, index, "other_entity_id_mismatch")

            vectors = (
                _vector3(sample.get("controlled_origin_before")),
                _vector3(sample.get("controlled_origin_after")),
                _vector3(sample.get("other_origin_before")),
                _vector3(sample.get("other_origin_after")),
            )
            if any(value is None for value in vectors):
                add_error(controller_errors, index, "origin_vectors_must_be_finite_xyz")
            else:
                controlled_before, controlled_after, other_before, other_after = vectors
                if _distance(controlled_before, controlled_after) <= movement_epsilon:
                    add_error(controller_errors, index, "controlled_player_did_not_move")
                if _distance(other_before, other_after) > movement_epsilon:
                    add_error(controller_errors, index, "other_player_moved_during_isolation_test")

            if not any(error["index"] == index for error in controller_errors):
                controller_ports.add(port)

        players = sample.get("players")
        if not isinstance(players, list) or len(players) != 2:
            add_error(camera_errors, index, "behavior_players_must_contain_exactly_two_records")
            continue

        seen_entities = set()
        viewports = []
        camera_sample_valid = True
        for player in players:
            if not isinstance(player, dict):
                add_error(camera_errors, index, "behavior_player_record_not_object")
                camera_sample_valid = False
                continue
            entity_id = player.get("entity_id")
            expected_local_index = expected_by_entity.get(entity_id)
            if expected_local_index is None or entity_id in seen_entities:
                add_error(camera_errors, index, "behavior_player_entity_missing_or_duplicated")
                camera_sample_valid = False
                continue
            seen_entities.add(entity_id)
            if type(player.get("local_client_index")) is not int or player["local_client_index"] != expected_local_index:
                add_error(camera_errors, index, "behavior_player_local_client_index_mismatch")
                camera_sample_valid = False
            if player.get("camera_owner_entity_id") != entity_id:
                add_error(camera_errors, index, "behavior_camera_owner_mismatch")
                camera_sample_valid = False
            if type(player.get("camera_local_client_index")) is not int or player["camera_local_client_index"] != expected_local_index:
                add_error(camera_errors, index, "behavior_camera_local_client_index_mismatch")
                camera_sample_valid = False
            if player.get("hud_owner_entity_id") != entity_id:
                add_error(camera_errors, index, "behavior_hud_owner_mismatch")
                camera_sample_valid = False
            if type(player.get("hud_local_client_index")) is not int or player["hud_local_client_index"] != expected_local_index:
                add_error(camera_errors, index, "behavior_hud_local_client_index_mismatch")
                camera_sample_valid = False
            bounds = _viewport_bounds(player.get("viewport"))
            if bounds is None:
                add_error(camera_errors, index, "behavior_viewport_invalid")
                camera_sample_valid = False
            else:
                viewports.append(bounds)

        if seen_entities != set(expected_by_entity):
            add_error(camera_errors, index, "behavior_player_set_does_not_match_stable_pair")
            camera_sample_valid = False
        if len(viewports) == 2 and _viewports_overlap(viewports[0], viewports[1]):
            add_error(camera_errors, index, "behavior_viewports_overlap")
            camera_sample_valid = False
        if camera_sample_valid and type(port) is int and port in (0, 1):
            camera_hud_ports.add(port)

    if controller_ports != {0, 1}:
        missing = sorted({0, 1} - controller_ports)
        if missing:
            controller_errors.append({"index": None, "reason": "missing_controller_isolation_samples:" + ",".join(map(str, missing))})
    if camera_hud_ports != {0, 1}:
        missing = sorted({0, 1} - camera_hud_ports)
        if missing:
            camera_errors.append({"index": None, "reason": "missing_camera_hud_samples:" + ",".join(map(str, missing))})

    controller_valid = not controller_errors and not general_errors and controller_ports == {0, 1}
    camera_valid = not camera_errors and not general_errors and camera_hud_ports == {0, 1}
    result["controller_ports_tested"] = sorted(controller_ports)
    result["camera_hud_ports_tested"] = sorted(camera_hud_ports)
    result["independent_controller_behavior_validated"] = controller_valid
    result["camera_hud_ownership_and_viewports_validated"] = camera_valid
    result["behavioral_independence_validated"] = controller_valid and camera_valid
    result["errors"] = (
        [{"index": item["index"], "category": "general", "reason": item["reason"]} for item in general_errors]
        + [{"index": item["index"], "category": "controller", "reason": item["reason"]} for item in controller_errors]
        + [{"index": item["index"], "category": "camera_hud", "reason": item["reason"]} for item in camera_errors]
    )
    if result["behavioral_independence_validated"]:
        result["status"] = "PASS_BEHAVIORAL_EVIDENCE_VALIDATION"
    return result



def _validate_camera_hud_runtime_samples(
    samples: Any,
    pair_signature: tuple | None,
    movement_epsilon: float = DEFAULT_MOVEMENT_EPSILON,
) -> dict[str, Any]:
    result = {
        "status": "NOT_PROVIDED" if samples is None else "INCOMPLETE_OR_INVALID_CAMERA_HUD_BEHAVIOR",
        "sample_count": len(samples) if isinstance(samples, list) else 0,
        "movement_epsilon": movement_epsilon,
        "camera_ports_tested": [],
        "hud_prompt_ports_tested": [],
        "independent_camera_motion_validated": False,
        "independent_hud_prompt_behavior_validated": False,
        "camera_hud_runtime_behavior_validated": False,
        "camera_errors": [],
        "hud_prompt_errors": [],
    }
    if samples is None:
        return result
    if not isinstance(samples, list) or not samples:
        result["camera_errors"].append({"index": None, "reason": "camera_hud_behavior_samples_must_be_a_non_empty_array"})
        result["hud_prompt_errors"].append({"index": None, "reason": "camera_hud_behavior_samples_must_be_a_non_empty_array"})
        return result
    if pair_signature is None:
        result["camera_errors"].append({"index": None, "reason": "stable_native_pair_required_before_camera_validation"})
        result["hud_prompt_errors"].append({"index": None, "reason": "stable_native_pair_required_before_hud_validation"})
        return result

    expected_by_port = {
        row[1]: {"entity_id": row[2], "local_client_index": row[0]}
        for row in pair_signature
    }
    expected_by_entity = {row[2]: row[0] for row in pair_signature}
    camera_ports = set()
    hud_ports = set()

    for index, sample in enumerate(samples):
        if not isinstance(sample, dict):
            result["camera_errors"].append({"index": index, "reason": "behavior_sample_not_object"})
            result["hud_prompt_errors"].append({"index": index, "reason": "behavior_sample_not_object"})
            continue
        port = sample.get("controller_port")
        expected = expected_by_port.get(port) if type(port) is int else None
        if expected is None:
            result["camera_errors"].append({"index": index, "reason": "controller_port_not_mapped_to_stable_pair"})
            result["hud_prompt_errors"].append({"index": index, "reason": "controller_port_not_mapped_to_stable_pair"})
            continue

        players = sample.get("players")
        if not isinstance(players, list) or len(players) != 2:
            result["camera_errors"].append({"index": index, "reason": "camera_hud_players_must_contain_exactly_two_records"})
            result["hud_prompt_errors"].append({"index": index, "reason": "camera_hud_players_must_contain_exactly_two_records"})
            continue

        camera_sample_valid = True
        hud_sample_valid = True
        seen_entities = set()
        camera_vectors = {}
        for player in players:
            if not isinstance(player, dict):
                result["camera_errors"].append({"index": index, "reason": "camera_player_record_not_object"})
                result["hud_prompt_errors"].append({"index": index, "reason": "hud_player_record_not_object"})
                camera_sample_valid = False
                hud_sample_valid = False
                continue
            entity_id = player.get("entity_id")
            local_index = expected_by_entity.get(entity_id)
            if local_index is None or entity_id in seen_entities:
                result["camera_errors"].append({"index": index, "reason": "camera_player_entity_missing_or_duplicated"})
                result["hud_prompt_errors"].append({"index": index, "reason": "hud_player_entity_missing_or_duplicated"})
                camera_sample_valid = False
                hud_sample_valid = False
                continue
            seen_entities.add(entity_id)
            before = _vector3(player.get("camera_origin_before"))
            after = _vector3(player.get("camera_origin_after"))
            if before is None or after is None:
                result["camera_errors"].append({"index": index, "reason": "camera_origin_vectors_must_be_finite_xyz"})
                camera_sample_valid = False
            else:
                camera_vectors[entity_id] = (before, after)

            if player.get("hud_prompt_owner_entity_id") != entity_id:
                result["hud_prompt_errors"].append({"index": index, "reason": "hud_prompt_owner_mismatch"})
                hud_sample_valid = False
            if type(player.get("hud_prompt_local_client_index")) is not int or player["hud_prompt_local_client_index"] != local_index:
                result["hud_prompt_errors"].append({"index": index, "reason": "hud_prompt_local_client_index_mismatch"})
                hud_sample_valid = False
            visible = player.get("hud_prompt_visible")
            if type(visible) is not bool:
                result["hud_prompt_errors"].append({"index": index, "reason": "hud_prompt_visible_must_be_boolean"})
                hud_sample_valid = False
            prompt_id = player.get("hud_prompt_id")
            is_controlled = entity_id == expected["entity_id"]
            if is_controlled:
                if visible is not True:
                    result["hud_prompt_errors"].append({"index": index, "reason": "controlled_player_hud_prompt_not_visible"})
                    hud_sample_valid = False
                if not isinstance(prompt_id, str) or not prompt_id.strip():
                    result["hud_prompt_errors"].append({"index": index, "reason": "controlled_player_hud_prompt_id_missing"})
                    hud_sample_valid = False
            else:
                if visible is not False:
                    result["hud_prompt_errors"].append({"index": index, "reason": "inactive_player_hud_prompt_visible_during_isolation_test"})
                    hud_sample_valid = False
                if prompt_id not in (None, ""):
                    result["hud_prompt_errors"].append({"index": index, "reason": "inactive_player_hud_prompt_id_must_be_empty"})
                    hud_sample_valid = False

        if seen_entities != set(expected_by_entity):
            result["camera_errors"].append({"index": index, "reason": "camera_player_set_does_not_match_stable_pair"})
            result["hud_prompt_errors"].append({"index": index, "reason": "hud_player_set_does_not_match_stable_pair"})
            camera_sample_valid = False
            hud_sample_valid = False

        controlled_id = expected["entity_id"]
        other_id = next(entity for entity in expected_by_entity if entity != controlled_id)
        if controlled_id in camera_vectors and other_id in camera_vectors:
            controlled_before, controlled_after = camera_vectors[controlled_id]
            other_before, other_after = camera_vectors[other_id]
            if _distance(controlled_before, controlled_after) <= movement_epsilon:
                result["camera_errors"].append({"index": index, "reason": "controlled_player_camera_did_not_move"})
                camera_sample_valid = False
            if _distance(other_before, other_after) > movement_epsilon:
                result["camera_errors"].append({"index": index, "reason": "other_camera_moved_during_isolation_test"})
                camera_sample_valid = False
        else:
            camera_sample_valid = False

        if camera_sample_valid:
            camera_ports.add(port)
        if hud_sample_valid:
            hud_ports.add(port)

    if camera_ports != {0, 1}:
        result["camera_errors"].append({"index": None, "reason": "camera_motion_samples_required_for_both_controller_ports"})
    if hud_ports != {0, 1}:
        result["hud_prompt_errors"].append({"index": None, "reason": "hud_prompt_isolation_samples_required_for_both_controller_ports"})

    camera_valid = not result["camera_errors"] and camera_ports == {0, 1}
    hud_valid = not result["hud_prompt_errors"] and hud_ports == {0, 1}
    result["camera_ports_tested"] = sorted(camera_ports)
    result["hud_prompt_ports_tested"] = sorted(hud_ports)
    result["independent_camera_motion_validated"] = camera_valid
    result["independent_hud_prompt_behavior_validated"] = hud_valid
    result["camera_hud_runtime_behavior_validated"] = camera_valid and hud_valid
    if result["camera_hud_runtime_behavior_validated"]:
        result["status"] = "PASS_CAMERA_HUD_RUNTIME_VALIDATION"
    return result

def validate_capture(
    data: dict[str, Any],
    required_stable_samples: int = 5,
    max_sample_gap_ms: int = DEFAULT_MAX_SAMPLE_GAP_MS,
) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise ValueError("capture root must be a JSON object")
    if data.get("schema_version") != 1:
        raise ValueError("schema_version must be 1")
    if data.get("title_id") != EXPECTED_TITLE_ID:
        raise ValueError(f"title_id must be {EXPECTED_TITLE_ID}")
    if data.get("title_update") != EXPECTED_TITLE_UPDATE:
        raise ValueError(f"title_update must be {EXPECTED_TITLE_UPDATE}")
    if data.get("mode") != "CAMPAIGN":
        raise ValueError("mode must be CAMPAIGN")
    if not isinstance(data.get("capture_id"), str) or not data["capture_id"].strip():
        raise ValueError("capture_id is required")
    if not isinstance(data.get("evidence_source"), str) or not data["evidence_source"].strip():
        raise ValueError("evidence_source is required")
    if type(required_stable_samples) is not int or required_stable_samples < 2:
        raise ValueError("required_stable_samples must be an integer >= 2")
    if type(max_sample_gap_ms) is not int or max_sample_gap_ms < 1:
        raise ValueError("max_sample_gap_ms must be a positive integer")

    observations = data.get("observations")
    if not isinstance(observations, list) or not observations:
        raise ValueError("observations must be a non-empty array")

    previous_timestamp = -1
    current_signature = None
    current_run = 0
    best_run = 0
    best_signature = None
    saw_explicit_pair_loss = False
    reconnect_run = 0
    reconnect_signature = None
    best_reconnect_run = 0
    best_reconnect_signature = None
    rejected = []
    continuity_breaks = []

    for index, observation in enumerate(observations):
        if not isinstance(observation, dict):
            raise ValueError(f"observation {index} must be an object")
        timestamp = observation.get("timestamp_ms")
        if type(timestamp) is not int or timestamp < 0:
            raise ValueError(f"observation {index} timestamp_ms must be a non-negative integer")
        if timestamp <= previous_timestamp:
            raise ValueError("observation timestamps must be strictly increasing")

        required_observation_fields = ("split_screen", "players", "player_array_count")
        missing_observation_fields = [
            field for field in required_observation_fields if field not in observation
        ]
        if missing_observation_fields:
            raise ValueError(
                f"observation {index} missing required fields: "
                + ", ".join(missing_observation_fields)
            )

        if previous_timestamp >= 0:
            sample_gap = timestamp - previous_timestamp
            if sample_gap > max_sample_gap_ms:
                continuity_breaks.append({
                    "index": index,
                    "timestamp_ms": timestamp,
                    "gap_ms": sample_gap,
                    "reason": "sample_gap_exceeded",
                })
                current_signature = None
                current_run = 0
                reconnect_signature = None
                reconnect_run = 0
        previous_timestamp = timestamp

        if type(observation.get("split_screen")) is not bool:
            raise ValueError(f"observation {index} split_screen must be boolean")
        players = observation.get("players")
        if not isinstance(players, list):
            raise ValueError(f"observation {index} players must be an array")
        count = observation.get("player_array_count")
        if type(count) is not int or count < 0:
            raise ValueError(f"observation {index} player_array_count must be a non-negative integer")

        valid, reason, signature = _valid_observation(observation)
        if not valid:
            rejected.append({
                "index": index,
                "timestamp_ms": timestamp,
                "reason": reason,
                "explicit_pair_loss": _is_explicit_pair_loss(observation),
            })
            if _is_explicit_pair_loss(observation):
                saw_explicit_pair_loss = True
            current_signature = None
            current_run = 0
            reconnect_signature = None
            reconnect_run = 0
            continue

        if signature == current_signature:
            current_run += 1
        else:
            current_signature = signature
            current_run = 1
        if current_run > best_run:
            best_run = current_run
            best_signature = signature

        if saw_explicit_pair_loss:
            if signature == reconnect_signature:
                reconnect_run += 1
            else:
                reconnect_signature = signature
                reconnect_run = 1
            if reconnect_run > best_reconnect_run:
                best_reconnect_run = reconnect_run
                best_reconnect_signature = signature

    stable = best_run >= required_stable_samples
    reconnect = best_reconnect_run >= required_stable_samples
    behavior = _validate_behavior_samples(data.get("behavior_samples"), best_signature if stable else None)
    camera_hud_runtime = _validate_camera_hud_runtime_samples(
        data.get("behavior_samples"),
        best_signature if stable else None,
    )
    best_pair_mapping = []
    if best_signature is not None:
        for row in best_signature:
            best_pair_mapping.append({
                "local_client_index": row[0],
                "controller_port": row[1],
                "entity_id": row[2],
                "role": "PRIMARY" if row[8] else "SECONDARY",
            })

    return {
        "status": "PASS_STRUCTURAL_CAPTURE_VALIDATION" if stable else "INCOMPLETE_PAIR_OBSERVATION_DATA",
        "capture_id": data["capture_id"],
        "evidence_source": data["evidence_source"],
        "evidence_authenticity": "NOT_AUTHENTICATED_BY_THIS_TOOL",
        "title_id": data["title_id"],
        "title_update": data["title_update"],
        "mode": data["mode"],
        "observation_count": len(observations),
        "required_stable_samples": required_stable_samples,
        "max_sample_gap_ms": max_sample_gap_ms,
        "best_stable_run": best_run,
        "stable_pair_observation_validated": stable,
        "explicit_pair_loss_observed": saw_explicit_pair_loss,
        "reconnect_stable_run_after_pair_loss": best_reconnect_run,
        "reconnect_current_run_after_last_break": reconnect_run,
        "best_reconnect_pair_signature": best_reconnect_signature,
        "auto_rebind_cycle_observed_in_supplied_data": reconnect,
        "native_local_client_fields_consistent": stable,
        "controller_to_player_mapping_fields_consistent": stable,
        "distinct_camera_hud_state_fields_consistent": stable,
        "independent_camera_hud_fields_consistent": behavior["camera_hud_ownership_and_viewports_validated"],
        "independent_controller_behavior_validated": behavior["independent_controller_behavior_validated"],
        "camera_hud_ownership_and_viewports_validated": behavior["camera_hud_ownership_and_viewports_validated"],
        "independent_camera_hud_behavior_proven": False,
        "native_campaign_player_two_proven": False,
        "player_two_evidence_status": ("BEHAVIORAL_EVIDENCE_UNAUTHENTICATED" if behavior["behavioral_independence_validated"] else "NOT_PROVEN"),
        "behavioral_evidence_validation": behavior,
        "independent_camera_motion_validated": camera_hud_runtime["independent_camera_motion_validated"],
        "independent_hud_prompt_behavior_validated": camera_hud_runtime["independent_hud_prompt_behavior_validated"],
        "camera_hud_runtime_behavior_validated": camera_hud_runtime["camera_hud_runtime_behavior_validated"],
        "camera_hud_runtime_behavior_validation": camera_hud_runtime,
        "campaign_alias_fields_consistent": stable,
        "best_pair_signature": best_signature,
        "best_pair_mapping": best_pair_mapping,
        "rejected_observations": rejected,
        "continuity_breaks": continuity_breaks,
        "limitations": [
            "The validator checks supplied observations; it does not read PS3 memory or authenticate the operator's capture source.",
            "A structural validation error is not treated as proof of a disconnect; reconnect requires an explicit split-screen loss or sub-two-player array observation.",
            "Stable samples must be no more than max_sample_gap_ms apart; widely separated snapshots cannot be combined into one stable run.",
            "A structural pair PASS alone does not validate independent controller movement; behavior_samples must contain directed isolation tests for both controller ports.",
            "Behavior samples are operator-supplied and unauthenticated. Even a behavioral validation PASS does not prove that the observations came from a physical PS3.",
            "Phase 124 camera/HUD runtime validation requires measured camera origins and a per-player prompt isolation test; a PASS still does not authenticate the measurement source.",
            "A Phase 124 camera/HUD runtime PASS does not prove physical PS3 execution or make native Campaign Player 2 proven.",
            "A passing pair capture does not by itself prove that the original mission handlers are safe to patch.",
            "A reconnect cycle is reported separately and requires an explicit pair-loss observation followed by a new stable run; the best qualifying post-loss run is retained even if later samples break continuity.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", type=Path, required=True)
    parser.add_argument("--required-stable-samples", type=int, default=5)
    parser.add_argument("--max-sample-gap-ms", type=int, default=DEFAULT_MAX_SAMPLE_GAP_MS)
    args = parser.parse_args(argv)
    try:
        data = json.loads(args.capture.read_text(encoding="utf-8"))
        result = validate_capture(
            data,
            required_stable_samples=args.required_stable_samples,
            max_sample_gap_ms=args.max_sample_gap_ms,
        )
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0 if result["stable_pair_observation_validated"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
