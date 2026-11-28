import unittest

from tools.ps3mapi.validate_campaign_player_pair_capture import validate_capture


def player(index: int, *, primary: bool) -> dict:
    entity = f"entity-{index}"
    base = 0x10000 + index * 0x1000
    return {
        "entity_id": entity,
        "local_client_index": index,
        "controller_port": index,
        "is_splitscreen_player": True,
        "is_primary": primary,
        "gentity_address": f"0x{base:08x}",
        "gclient_address": f"0x{base + 0x100:08x}",
        "player_state_address": f"0x{base + 0x200:08x}",
        "camera_state_address": f"0x{base + 0x300:08x}",
        "hud_state_address": f"0x{base + 0x400:08x}",
        "camera_owner_entity_id": entity,
        "hud_owner_entity_id": entity,
    }


def observation(timestamp: int, *, connected: bool = True) -> dict:
    players = [player(0, primary=True), player(1, primary=False)] if connected else [player(0, primary=True)]
    return {
        "timestamp_ms": timestamp,
        "split_screen": connected,
        "player_array_count": len(players),
        "players": players,
        "level_player_entity_id": "entity-0",
        "playengineeffects_entity_id": "entity-1" if connected else None,
    }



def behavior_sample(timestamp: int, port: int, *, other_moves: bool = False, overlapping: bool = False, camera_owner_mismatch: bool = False, no_input: bool = False, include_camera_hud: bool = False, camera_other_moves: bool = False, camera_target_static: bool = False, hud_wrong_owner: bool = False, hud_both_visible: bool = False) -> dict:
    controlled_index = port
    other_index = 1 - port
    controlled_before = [float(controlled_index * 10), 0.0, 0.0]
    controlled_after = [controlled_before[0] + 1.0, 0.0, 0.0]
    other_before = [float(other_index * 10), 0.0, 0.0]
    other_after = [other_before[0] + (1.0 if other_moves else 0.0), 0.0, 0.0]
    players = []
    for index in (0, 1):
        entity = f"entity-{index}"
        viewport_x = 500 if overlapping and index == 1 else index * 960
        record = {
            "entity_id": entity,
            "local_client_index": index,
            "camera_owner_entity_id": "wrong-owner" if camera_owner_mismatch and index == 1 else entity,
            "camera_local_client_index": index,
            "hud_owner_entity_id": entity,
            "hud_local_client_index": index,
            "viewport": {"x": viewport_x, "y": 0, "width": 960, "height": 1080},
        }
        if include_camera_hud:
            camera_before = [float(index * 10), 0.0, 0.0]
            camera_delta = (
                0.0 if index == port and camera_target_static
                else 1.0 if index == port or (index != port and camera_other_moves)
                else 0.0
            )
            prompt_visible = index == port or (hud_both_visible and index != port)
            record.update({
                "camera_origin_before": camera_before,
                "camera_origin_after": [camera_before[0] + camera_delta, 0.0, 0.0],
                "hud_prompt_owner_entity_id": "wrong-owner" if hud_wrong_owner and index == port else entity,
                "hud_prompt_local_client_index": index,
                "hud_prompt_visible": prompt_visible,
                "hud_prompt_id": f"prompt-{index}" if prompt_visible else None,
            })
        players.append(record)
    return {
        "timestamp_ms": timestamp,
        "controller_port": port,
        "input_buttons": 0,
        "input_forwardmove": 0 if no_input else (127 if port == 0 else -127),
        "input_rightmove": 0,
        "controlled_entity_id": f"entity-{controlled_index}",
        "other_entity_id": f"entity-{other_index}",
        "controlled_origin_before": controlled_before,
        "controlled_origin_after": controlled_after,
        "other_origin_before": other_before,
        "other_origin_after": other_after,
        "players": players,
    }


def valid_capture() -> dict:
    return {
        "schema_version": 1,
        "capture_id": "synthetic-test-only",
        "title_id": "BLUS31270",
        "title_update": "01.16",
        "mode": "CAMPAIGN",
        "evidence_source": "synthetic-unit-test",
        "observations": [observation(i * 250) for i in range(5)],
    }


class CampaignPlayerPairCaptureTests(unittest.TestCase):
    def test_five_stable_samples_validate_structural_pair_only(self):
        result = validate_capture(valid_capture())
        self.assertEqual(result["status"], "PASS_STRUCTURAL_CAPTURE_VALIDATION")
        self.assertTrue(result["stable_pair_observation_validated"])
        self.assertTrue(result["native_local_client_fields_consistent"])
        self.assertTrue(result["controller_to_player_mapping_fields_consistent"])
        self.assertTrue(result["distinct_camera_hud_state_fields_consistent"])
        self.assertFalse(result["independent_camera_hud_fields_consistent"])
        self.assertFalse(result["independent_controller_behavior_validated"])
        self.assertFalse(result["native_campaign_player_two_proven"])
        self.assertEqual(result["player_two_evidence_status"], "NOT_PROVEN")
        self.assertEqual(result["best_stable_run"], 5)
        self.assertFalse(result["explicit_pair_loss_observed"])
        self.assertFalse(result["auto_rebind_cycle_observed_in_supplied_data"])
        self.assertEqual(result["evidence_authenticity"], "NOT_AUTHENTICATED_BY_THIS_TOOL")
        self.assertEqual(result["evidence_source"], "synthetic-unit-test")

    def test_disconnect_then_five_stable_samples_proves_rebind_cycle(self):
        data = valid_capture()
        data["observations"] = [observation(0, connected=False)] + [
            observation(i * 250 + 250) for i in range(5)
        ]
        result = validate_capture(data)
        self.assertTrue(result["stable_pair_observation_validated"])
        self.assertTrue(result["explicit_pair_loss_observed"])
        self.assertEqual(result["reconnect_stable_run_after_pair_loss"], 5)
        self.assertTrue(result["auto_rebind_cycle_observed_in_supplied_data"])

    def test_structural_error_does_not_falsely_claim_disconnect_and_reconnect(self):
        data = valid_capture()
        malformed = observation(1250)
        malformed["players"][1]["camera_owner_entity_id"] = "wrong-owner"
        data["observations"] = (
            [observation(i * 250) for i in range(5)]
            + [malformed]
            + [observation(1500 + i * 250) for i in range(5)]
        )
        result = validate_capture(data)
        self.assertTrue(result["stable_pair_observation_validated"])
        self.assertFalse(result["explicit_pair_loss_observed"])
        self.assertFalse(result["auto_rebind_cycle_observed_in_supplied_data"])
        self.assertIn("camera_owner_mismatch", [x["reason"] for x in result["rejected_observations"]])

    def test_best_reconnect_run_survives_a_later_malformed_sample(self):
        data = valid_capture()
        malformed = observation(1500)
        malformed["players"][1]["camera_owner_entity_id"] = "wrong-owner"
        data["observations"] = (
            [observation(0, connected=False)]
            + [observation(i * 250 + 250) for i in range(5)]
            + [malformed]
        )
        result = validate_capture(data)
        self.assertEqual(result["reconnect_stable_run_after_pair_loss"], 5)
        self.assertEqual(result["reconnect_current_run_after_last_break"], 0)
        self.assertTrue(result["auto_rebind_cycle_observed_in_supplied_data"])

    def test_best_reconnect_run_survives_a_later_valid_identity_change(self):
        data = valid_capture()
        changed = observation(1500)
        for index, player_record in enumerate(changed["players"]):
            entity = f"replacement-{index}"
            player_record["entity_id"] = entity
            player_record["camera_owner_entity_id"] = entity
            player_record["hud_owner_entity_id"] = entity
        changed["level_player_entity_id"] = "replacement-0"
        changed["playengineeffects_entity_id"] = "replacement-1"
        data["observations"] = (
            [observation(0, connected=False)]
            + [observation(i * 250 + 250) for i in range(5)]
            + [changed]
        )
        result = validate_capture(data)
        self.assertEqual(result["reconnect_stable_run_after_pair_loss"], 5)
        self.assertEqual(result["reconnect_current_run_after_last_break"], 1)
        self.assertTrue(result["auto_rebind_cycle_observed_in_supplied_data"])



    def test_both_controllers_must_move_only_their_mapped_player(self):
        data = valid_capture()
        data["behavior_samples"] = [behavior_sample(1500, 0), behavior_sample(1750, 1)]
        result = validate_capture(data)
        self.assertTrue(result["independent_controller_behavior_validated"])
        self.assertTrue(result["camera_hud_ownership_and_viewports_validated"])
        self.assertTrue(result["behavioral_evidence_validation"]["behavioral_independence_validated"])
        self.assertTrue(result["independent_camera_hud_fields_consistent"])
        self.assertFalse(result["independent_camera_hud_behavior_proven"])
        self.assertFalse(result["native_campaign_player_two_proven"])
        self.assertEqual(result["player_two_evidence_status"], "BEHAVIORAL_EVIDENCE_UNAUTHENTICATED")

    def test_behavioral_gate_requires_both_controller_ports(self):
        data = valid_capture()
        data["behavior_samples"] = [behavior_sample(1500, 0)]
        result = validate_capture(data)
        self.assertFalse(result["independent_controller_behavior_validated"])
        self.assertFalse(result["camera_hud_ownership_and_viewports_validated"])
        self.assertIn("missing_controller_isolation_samples:1", [item["reason"] for item in result["behavioral_evidence_validation"]["errors"]])

    def test_controller_port_must_move_its_mapped_player(self):
        data = valid_capture()
        sample = behavior_sample(1500, 0)
        sample["controlled_entity_id"] = "entity-1"
        data["behavior_samples"] = [sample, behavior_sample(1750, 1)]
        result = validate_capture(data)
        self.assertFalse(result["independent_controller_behavior_validated"])
        self.assertIn("controller_port_to_controlled_entity_mismatch", [item["reason"] for item in result["behavioral_evidence_validation"]["errors"]])

    def test_other_player_must_remain_stationary_during_isolation_sample(self):
        data = valid_capture()
        data["behavior_samples"] = [behavior_sample(1500, 0, other_moves=True), behavior_sample(1750, 1)]
        result = validate_capture(data)
        self.assertFalse(result["independent_controller_behavior_validated"])
        self.assertIn("other_player_moved_during_isolation_test", [item["reason"] for item in result["behavioral_evidence_validation"]["errors"]])

    def test_camera_hud_owners_and_viewports_must_be_per_player(self):
        data = valid_capture()
        data["behavior_samples"] = [behavior_sample(1500, 0, camera_owner_mismatch=True), behavior_sample(1750, 1)]
        result = validate_capture(data)
        self.assertFalse(result["camera_hud_ownership_and_viewports_validated"])
        self.assertIn("behavior_camera_owner_mismatch", [item["reason"] for item in result["behavioral_evidence_validation"]["errors"]])

    def test_split_viewports_must_not_overlap(self):
        data = valid_capture()
        data["behavior_samples"] = [behavior_sample(1500, 0, overlapping=True), behavior_sample(1750, 1)]
        result = validate_capture(data)
        self.assertFalse(result["camera_hud_ownership_and_viewports_validated"])
        self.assertIn("behavior_viewports_overlap", [item["reason"] for item in result["behavioral_evidence_validation"]["errors"]])

    def test_behavior_sample_requires_actual_directional_input(self):
        data = valid_capture()
        data["behavior_samples"] = [behavior_sample(1500, 0, no_input=True), behavior_sample(1750, 1)]
        result = validate_capture(data)
        self.assertFalse(result["independent_controller_behavior_validated"])
        self.assertIn("controller_sample_has_no_movement_input", [item["reason"] for item in result["behavioral_evidence_validation"]["errors"]])

    def test_behavior_sample_rejects_non_finite_origin_values(self):
        data = valid_capture()
        sample = behavior_sample(1500, 0)
        sample["controlled_origin_after"][0] = float("nan")
        data["behavior_samples"] = [sample, behavior_sample(1750, 1)]
        result = validate_capture(data)
        self.assertFalse(result["independent_controller_behavior_validated"])
        self.assertIn("origin_vectors_must_be_finite_xyz", [item["reason"] for item in result["behavioral_evidence_validation"]["errors"]])

    def test_behavior_timestamps_must_be_strictly_increasing(self):
        data = valid_capture()
        data["behavior_samples"] = [behavior_sample(1750, 0), behavior_sample(1500, 1)]
        result = validate_capture(data)
        self.assertFalse(result["independent_controller_behavior_validated"])
        self.assertIn("behavior_timestamps_must_be_strictly_increasing", [item["reason"] for item in result["behavioral_evidence_validation"]["errors"]])



    def test_independent_camera_motion_and_hud_prompt_isolation_validate(self):
        data = valid_capture()
        data["behavior_samples"] = [
            behavior_sample(1500, 0, include_camera_hud=True),
            behavior_sample(1750, 1, include_camera_hud=True),
        ]
        result = validate_capture(data)
        self.assertTrue(result["independent_camera_motion_validated"])
        self.assertTrue(result["independent_hud_prompt_behavior_validated"])
        self.assertTrue(result["camera_hud_runtime_behavior_validated"])
        self.assertEqual(result["camera_hud_runtime_behavior_validation"]["status"], "PASS_CAMERA_HUD_RUNTIME_VALIDATION")
        self.assertFalse(result["independent_camera_hud_behavior_proven"])
        self.assertFalse(result["native_campaign_player_two_proven"])

    def test_other_camera_must_remain_stationary_during_player_isolation(self):
        data = valid_capture()
        data["behavior_samples"] = [
            behavior_sample(1500, 0, include_camera_hud=True, camera_other_moves=True),
            behavior_sample(1750, 1, include_camera_hud=True),
        ]
        result = validate_capture(data)
        self.assertFalse(result["independent_camera_motion_validated"])
        self.assertIn(
            "other_camera_moved_during_isolation_test",
            [item["reason"] for item in result["camera_hud_runtime_behavior_validation"]["camera_errors"]],
        )

    def test_controlled_camera_must_move_with_its_player(self):
        data = valid_capture()
        data["behavior_samples"] = [
            behavior_sample(1500, 0, include_camera_hud=True, camera_target_static=True),
            behavior_sample(1750, 1, include_camera_hud=True),
        ]
        result = validate_capture(data)
        self.assertFalse(result["independent_camera_motion_validated"])
        self.assertIn(
            "controlled_player_camera_did_not_move",
            [item["reason"] for item in result["camera_hud_runtime_behavior_validation"]["camera_errors"]],
        )

    def test_hud_prompt_owner_must_match_the_controlled_player(self):
        data = valid_capture()
        data["behavior_samples"] = [
            behavior_sample(1500, 0, include_camera_hud=True, hud_wrong_owner=True),
            behavior_sample(1750, 1, include_camera_hud=True),
        ]
        result = validate_capture(data)
        self.assertFalse(result["independent_hud_prompt_behavior_validated"])
        self.assertIn(
            "hud_prompt_owner_mismatch",
            [item["reason"] for item in result["camera_hud_runtime_behavior_validation"]["hud_prompt_errors"]],
        )

    def test_inactive_player_must_not_show_the_active_players_hud_prompt(self):
        data = valid_capture()
        data["behavior_samples"] = [
            behavior_sample(1500, 0, include_camera_hud=True, hud_both_visible=True),
            behavior_sample(1750, 1, include_camera_hud=True),
        ]
        result = validate_capture(data)
        self.assertFalse(result["independent_hud_prompt_behavior_validated"])
        self.assertIn(
            "inactive_player_hud_prompt_visible_during_isolation_test",
            [item["reason"] for item in result["camera_hud_runtime_behavior_validation"]["hud_prompt_errors"]],
        )

    def test_camera_hud_runtime_behavior_remains_not_provided_without_measurements(self):
        data = valid_capture()
        data["behavior_samples"] = [behavior_sample(1500, 0), behavior_sample(1750, 1)]
        result = validate_capture(data)
        self.assertFalse(result["camera_hud_runtime_behavior_validated"])
        self.assertEqual(result["camera_hud_runtime_behavior_validation"]["status"], "INCOMPLETE_OR_INVALID_CAMERA_HUD_BEHAVIOR")

    def test_missing_required_observation_field_fails_closed(self):
        data = valid_capture()
        del data["observations"][0]["player_array_count"]
        with self.assertRaisesRegex(ValueError, "missing required fields: player_array_count"):
            validate_capture(data)

    def test_non_object_player_record_is_rejected_without_crashing(self):
        data = valid_capture()
        data["observations"][0]["players"][1] = None
        result = validate_capture(data)
        self.assertFalse(result["stable_pair_observation_validated"])
        self.assertIn(
            "player_record_not_object",
            [item["reason"] for item in result["rejected_observations"]],
        )

    def test_four_stable_samples_are_incomplete(self):
        data = valid_capture()
        data["observations"] = data["observations"][:4]
        result = validate_capture(data)
        self.assertEqual(result["status"], "INCOMPLETE_PAIR_OBSERVATION_DATA")
        self.assertFalse(result["stable_pair_observation_validated"])

    def test_unstable_entity_identity_does_not_accumulate_stable_samples(self):
        data = valid_capture()
        data["observations"][2]["players"][1]["entity_id"] = "entity-replaced"
        data["observations"][2]["players"][1]["camera_owner_entity_id"] = "entity-replaced"
        data["observations"][2]["players"][1]["hud_owner_entity_id"] = "entity-replaced"
        result = validate_capture(data)
        self.assertFalse(result["stable_pair_observation_validated"])

    def test_samples_farther_apart_than_limit_do_not_form_a_stable_run(self):
        data = valid_capture()
        data["observations"] = [observation(i * 1500) for i in range(5)]
        result = validate_capture(data)
        self.assertFalse(result["stable_pair_observation_validated"])
        self.assertEqual(result["best_stable_run"], 1)
        self.assertEqual(len(result["continuity_breaks"]), 4)
        self.assertEqual(result["max_sample_gap_ms"], 1000)

    def test_operator_can_raise_sample_gap_limit_explicitly(self):
        data = valid_capture()
        data["observations"] = [observation(i * 1500) for i in range(5)]
        result = validate_capture(data, max_sample_gap_ms=1500)
        self.assertTrue(result["stable_pair_observation_validated"])
        self.assertEqual(result["best_stable_run"], 5)
        self.assertEqual(result["continuity_breaks"], [])

    def test_controller_port_mapping_is_reported_without_assuming_port_order(self):
        data = valid_capture()
        for sample in data["observations"]:
            sample["players"][0]["controller_port"] = 1
            sample["players"][1]["controller_port"] = 0
        result = validate_capture(data)
        self.assertTrue(result["stable_pair_observation_validated"])
        self.assertEqual(
            result["best_pair_mapping"],
            [
                {
                    "local_client_index": 0,
                    "controller_port": 1,
                    "entity_id": "entity-0",
                    "role": "PRIMARY",
                },
                {
                    "local_client_index": 1,
                    "controller_port": 0,
                    "entity_id": "entity-1",
                    "role": "SECONDARY",
                },
            ],
        )

    def test_invalid_sample_gap_limit_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "max_sample_gap_ms"):
            validate_capture(valid_capture(), max_sample_gap_ms=0)

    def test_wrong_title_id_is_rejected(self):
        data = valid_capture()
        data["title_id"] = "BLUS00000"
        with self.assertRaisesRegex(ValueError, "title_id"):
            validate_capture(data)

    def test_wrong_title_update_is_rejected(self):
        data = valid_capture()
        data["title_update"] = "01.15"
        with self.assertRaisesRegex(ValueError, "title_update"):
            validate_capture(data)

    def test_multiplayer_mode_is_rejected(self):
        data = valid_capture()
        data["mode"] = "MULTIPLAYER"
        with self.assertRaisesRegex(ValueError, "CAMPAIGN"):
            validate_capture(data)

    def test_timestamps_must_be_strictly_increasing(self):
        data = valid_capture()
        data["observations"][3]["timestamp_ms"] = data["observations"][2]["timestamp_ms"]
        with self.assertRaisesRegex(ValueError, "strictly increasing"):
            validate_capture(data)

    def test_player_array_count_mismatch_is_rejected_as_invalid_sample(self):
        data = valid_capture()
        data["observations"][1]["player_array_count"] = 3
        result = validate_capture(data)
        self.assertFalse(result["stable_pair_observation_validated"])
        self.assertIn("player_array_count_mismatch", [x["reason"] for x in result["rejected_observations"]])
        self.assertFalse(result["explicit_pair_loss_observed"])

    def test_duplicate_local_client_index_is_rejected(self):
        data = valid_capture()
        data["observations"][0]["players"][1]["local_client_index"] = 0
        result = validate_capture(data)
        self.assertFalse(result["stable_pair_observation_validated"])

    def test_duplicate_controller_port_is_rejected(self):
        data = valid_capture()
        data["observations"][0]["players"][1]["controller_port"] = 0
        result = validate_capture(data)
        self.assertFalse(result["stable_pair_observation_validated"])

    def test_duplicate_player_state_pointer_is_rejected(self):
        data = valid_capture()
        data["observations"][0]["players"][1]["player_state_address"] = data["observations"][0]["players"][0]["player_state_address"]
        result = validate_capture(data)
        self.assertFalse(result["stable_pair_observation_validated"])

    def test_swapped_campaign_aliases_are_rejected(self):
        data = valid_capture()
        data["observations"][0]["level_player_entity_id"] = "entity-1"
        result = validate_capture(data)
        self.assertFalse(result["stable_pair_observation_validated"])

    def test_camera_owner_mismatch_is_rejected(self):
        data = valid_capture()
        data["observations"][0]["players"][0]["camera_owner_entity_id"] = "entity-1"
        result = validate_capture(data)
        self.assertFalse(result["stable_pair_observation_validated"])

    def test_non_boolean_flags_are_rejected(self):
        data = valid_capture()
        data["observations"][0]["players"][0]["is_primary"] = 1
        result = validate_capture(data)
        self.assertFalse(result["stable_pair_observation_validated"])

    def test_invalid_required_sample_count_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "required_stable_samples"):
            validate_capture(valid_capture(), 1)


if __name__ == "__main__":
    unittest.main()
