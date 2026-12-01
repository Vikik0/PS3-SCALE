import copy
import json
import unittest
from pathlib import Path

from tools.verify_phase131_player_state_ownership import build_ownership_plan, load_inputs

PROJECT = Path(__file__).resolve().parents[1]


class Phase131PlayerStateOwnershipTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = load_inputs(PROJECT)

    def audit(self, **overrides):
        values = copy.deepcopy(self.inputs)
        values.update(overrides)
        return build_ownership_plan(**values)

    def test_four_interactions_have_separate_player_and_shared_state_owners(self):
        plan, validation = self.audit()
        self.assertEqual(validation["status"], "PASS_STATIC_OWNERSHIP_PLAN", validation["errors"])
        self.assertEqual(plan["status"], "STATIC_OWNERSHIP_PLAN_READY_BLOCKED_RUNTIME")
        self.assertEqual([item["event_lock_id"] for item in plan["interactions"]], [0, 1, 2, 3])
        self.assertEqual([item["resource_ids_to_acquire"] for item in plan["interactions"]], [[4], [5], [0, 1, 2], [0, 1, 3]])
        self.assertEqual(plan["authorization"]["player_two"], "NOT_PROVEN")

    def test_checked_in_phase131_plan_and_validation_match_live_audit(self):
        plan, validation = self.audit()
        checked_plan = json.loads(
            (PROJECT / "reports" / "PHASE131_PLAYER_STATE_OWNERSHIP_PLAN.json").read_text(encoding="utf-8")
        )
        checked_validation = json.loads(
            (PROJECT / "reports" / "PHASE131_VALIDATION.json").read_text(encoding="utf-8")
        )
        self.assertEqual(plan, checked_plan)
        self.assertEqual(validation, checked_validation)

    def test_phase90_player_reference_counts_must_match_phase89_audit(self):
        phase90 = copy.deepcopy(self.inputs["phase90"])
        target = next(node for node in phase90["nodes"] if node["source"] == "black_ice_flarestack.gsc" and node["function"] == "event_player_turns_key")
        target["level_player_references"] += 1
        _, validation = self.audit(phase90=phase90)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("player-reference counts differ" in error for error in validation["errors"]))

    def test_resource_conflict_between_cornered_interactions_must_remain(self):
        phase125 = copy.deepcopy(self.inputs["phase125"])
        phase125["conflicts"] = []
        _, validation = self.audit(phase125=phase125)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("Cornered events 2 and 3" in error for error in validation["errors"]))

    def test_carrier_rope_entity_and_map_struct_cannot_be_used_as_player(self):
        phase90 = copy.deepcopy(self.inputs["phase90"])
        phase90["carrier_entity_contract"]["do_not_conflate"].remove("player entity")
        _, validation = self.audit(phase90=phase90)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("three distinct values" in error for error in validation["errors"]))

    def test_generic_shared_trigger_helper_must_not_be_globally_rewritten(self):
        phase90 = copy.deepcopy(self.inputs["phase90"])
        phase90["shared_helper_warning"]["rule"] = "Rewrite shared helper globally"
        _, validation = self.audit(phase90=phase90)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("mission-scoped player-aware helper" in error for error in validation["errors"]))

    def test_phase130_cannot_authorize_patch_or_promote_player_two(self):
        phase130 = copy.deepcopy(self.inputs["phase130"])
        phase130["authorization"]["native_campaign_player_two_proven"] = True
        phase130["authorization"]["player_two"] = "PROVEN"
        _, validation = self.audit(phase130=phase130)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("attempts to promote runtime proof" in error for error in validation["errors"]))

    def test_missing_refactor_function_is_rejected(self):
        phase90 = copy.deepcopy(self.inputs["phase90"])
        phase90["nodes"] = [
            node for node in phase90["nodes"]
            if not (node["source"] == "carrier_code_zodiac.gsc" and node["function"] == "monitor_callbutton")
        ]
        _, validation = self.audit(phase90=phase90)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("refactor step is missing from Phase 90 nodes: monitor_callbutton" in error for error in validation["errors"]))

    def test_call_site_source_and_line_must_be_valid(self):
        phase89 = copy.deepcopy(self.inputs["phase89"])
        phase89["shared_interactions"][0]["call_sites"][0]["line"] = 0
        _, validation = self.audit(phase89=phase89)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("incomplete original call-site record" in error for error in validation["errors"]))

    def test_phase131_plan_never_authorizes_source_or_retail_patches(self):
        plan, validation = self.audit()
        self.assertEqual(validation["status"], "PASS_STATIC_OWNERSHIP_PLAN")
        self.assertFalse(plan["authorization"]["mission_handler_patch_authorized"])
        self.assertFalse(plan["authorization"]["original_mission_handlers_modified"])
        self.assertFalse(plan["authorization"]["retail_eboot_modified"])
        self.assertFalse(plan["authorization"]["retail_self_modified"])
        self.assertFalse(plan["authorization"]["retail_fastfiles_modified"])
        self.assertEqual(plan["authorization"]["shared_interactions_ready"], "0/4")


if __name__ == "__main__":
    unittest.main()
