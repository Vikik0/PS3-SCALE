import copy
import unittest
from pathlib import Path

from tools.verify_phase130_mission_migration_plan import load_inputs, validate_migration_plan

PROJECT = Path(__file__).resolve().parents[1]


class Phase130MissionMigrationPlanTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = load_inputs(PROJECT)

    def audit(self, **overrides):
        values = copy.deepcopy(self.inputs)
        values.update(overrides)
        return validate_migration_plan(**values)

    def test_pinned_phase89_phase90_and_phase125_reports_produce_four_handler_plan(self):
        plan, validation = self.audit()
        self.assertEqual(validation["status"], "PASS_STATIC_MIGRATION_PLAN", validation["errors"])
        self.assertEqual(plan["status"], "STATIC_MIGRATION_PLAN_READY_BLOCKED_RUNTIME")
        self.assertEqual([item["event_lock_id"] for item in plan["interactions"]], [0, 1, 2, 3])
        self.assertEqual(
            [item["resource_ids"] for item in plan["interactions"]],
            [[4], [5], [0, 1, 2], [0, 1, 3]],
        )

    def test_checked_in_plan_and_validation_match_live_report_audit(self):
        plan, validation = self.audit()
        checked_plan = __import__("json").loads(
            (PROJECT / "reports" / "PHASE130_MISSION_HANDLER_MIGRATION_PLAN.json").read_text(encoding="utf-8")
        )
        checked_validation = __import__("json").loads(
            (PROJECT / "reports" / "PHASE130_VALIDATION.json").read_text(encoding="utf-8")
        )
        self.assertEqual(plan, checked_plan)
        self.assertEqual(validation, checked_validation)

    def test_source_archive_hash_drift_is_rejected(self):
        phase125 = copy.deepcopy(self.inputs["phase125"])
        phase125["source_archive_sha256"] = "0" * 64
        _, validation = self.audit(phase125=phase125)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("same expected source archive SHA-256" in item for item in validation["errors"]))

    def test_phase90_source_hash_drift_is_rejected(self):
        phase90 = copy.deepcopy(self.inputs["phase90"])
        phase90["source_hashes"]["black_ice_flarestack.gsc"]["sha256"] = "0" * 64
        _, validation = self.audit(phase90=phase90)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("source SHA-256 maps differ" in item for item in validation["errors"]))

    def test_missing_shared_interaction_is_rejected(self):
        phase89 = copy.deepcopy(self.inputs["phase89"])
        phase89["shared_interactions"] = phase89["shared_interactions"][:-1]
        _, validation = self.audit(phase89=phase89)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("exactly the four shared event IDs" in item for item in validation["errors"]))

    def test_resource_profile_drift_is_rejected(self):
        phase125 = copy.deepcopy(self.inputs["phase125"])
        phase125["event_resource_map"][2]["resource_ids"] = [0, 1]
        _, validation = self.audit(phase125=phase125)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("does not match the Phase 125 resource profile" in item for item in validation["errors"]))

    def test_missing_phase90_chain_is_rejected(self):
        phase90 = copy.deepcopy(self.inputs["phase90"])
        phase90["chains"] = phase90["chains"][:-1]
        _, validation = self.audit(phase90=phase90)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("exactly the four corresponding mission refactor chains" in item for item in validation["errors"]))

    def test_activator_blocker_cannot_be_promoted_without_a_new_audit(self):
        phase89 = copy.deepcopy(self.inputs["phase89"])
        phase89["shared_interactions"][0]["safe_to_wire_event_lock"] = True
        _, validation = self.audit(phase89=phase89)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("must remain blocked" in item for item in validation["errors"]))

    def test_handler_lineage_mismatch_is_rejected(self):
        phase90 = copy.deepcopy(self.inputs["phase90"])
        target = next(
            node for node in phase90["nodes"]
            if node["source"] == "black_ice_flarestack.gsc"
            and node["function"] == "event_player_turns_key"
        )
        target["line"] += 1
        _, validation = self.audit(phase90=phase90)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("definition line differs" in item for item in validation["errors"]))

    def test_migration_plan_never_authorizes_patches_or_claims_player_two(self):
        plan, validation = self.audit()
        self.assertEqual(validation["status"], "PASS_STATIC_MIGRATION_PLAN")
        self.assertFalse(plan["authorization"]["mission_handler_patch_authorized"])
        self.assertFalse(plan["authorization"]["native_campaign_player_two_proven"])
        self.assertEqual(plan["authorization"]["player_two"], "NOT_PROVEN")
        self.assertEqual(plan["authorization"]["shared_interactions_ready"], "0/4")


if __name__ == "__main__":
    unittest.main()
