import copy
import json
import json
import unittest
from pathlib import Path

from tools.verify_phase132_event_lock_lifecycle import load_inputs, validate_event_lock_lifecycle

PROJECT = Path(__file__).resolve().parents[1]


class Phase132EventLockLifecycleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = load_inputs(PROJECT)

    def audit(self, **overrides):
        values = copy.deepcopy(self.inputs)
        values.update(overrides)
        return validate_event_lock_lifecycle(**values)

    def test_four_event_leases_match_the_lock_map_and_resource_map(self):
        plan, validation = self.audit()
        self.assertEqual(validation["status"], "PASS_STATIC_LEASE_LIFECYCLE", validation["errors"])
        self.assertEqual(plan["status"], "STATIC_LEASE_LIFECYCLE_VALIDATED_NOT_WIRED")
        self.assertEqual([item["event_lock_id"] for item in plan["leases"]], [0, 1, 2, 3])
        self.assertEqual([item["resource_ids_acquire_in_order"] for item in plan["leases"]], [[4], [5], [0, 1, 2], [0, 1, 3]])

    def test_checked_in_phase132_plan_and_validation_match_live_audit(self):
        plan, validation = self.audit()
        checked_plan = json.loads(
            (PROJECT / "reports" / "PHASE132_EVENT_LOCK_LIFECYCLE_PLAN.json").read_text(encoding="utf-8")
        )
        checked_validation = json.loads(
            (PROJECT / "reports" / "PHASE132_VALIDATION.json").read_text(encoding="utf-8")
        )
        self.assertEqual(plan, checked_plan)
        self.assertEqual(validation, checked_validation)

    def test_checked_in_phase132_plan_and_validation_match_live_audit(self):
        plan, validation = self.audit()
        checked_plan = json.loads(
            (PROJECT / "reports" / "PHASE132_EVENT_LOCK_LIFECYCLE_PLAN.json").read_text(encoding="utf-8")
        )
        checked_validation = json.loads(
            (PROJECT / "reports" / "PHASE132_VALIDATION.json").read_text(encoding="utf-8")
        )
        self.assertEqual(plan, checked_plan)
        self.assertEqual(validation, checked_validation)

    def test_cornered_events_keep_shared_resources_zero_and_one(self):
        plan, validation = self.audit()
        self.assertEqual(validation["status"], "PASS_STATIC_LEASE_LIFECYCLE")
        self.assertEqual(plan["cross_event_conflicts"], [{"events": [2, 3], "resource_ids": [0, 1]}])
        self.assertEqual(plan["leases"][2]["conflicts"], plan["leases"][3]["conflicts"])

    def test_resource_acquisition_must_be_nonblocking_and_ascending(self):
        phase125 = copy.deepcopy(self.inputs["phase125"])
        phase125["resource_policy"]["acquisition"] = "blocking; arbitrary order"
        _, validation = self.audit(phase125=phase125)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("non-blocking and ascending" in error for error in validation["errors"]))

    def test_every_lease_must_be_released_before_event_completion(self):
        phase125 = copy.deepcopy(self.inputs["phase125"])
        phase125["resource_policy"]["release"] = "release after completion"
        _, validation = self.audit(phase125=phase125)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("released before event completion" in error for error in validation["errors"]))

    def test_abort_and_session_invalidation_must_clear_all_player_slot_leases(self):
        phase125 = copy.deepcopy(self.inputs["phase125"])
        phase125["resource_policy"]["abort"] = "leave leases until next initialization"
        _, validation = self.audit(phase125=phase125)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("clear every lease" in error for error in validation["errors"]))

    def test_phase88_mission_coordinators_must_not_receive_event_locks(self):
        phase88 = copy.deepcopy(self.inputs["phase88"])
        phase88["events"][0]["event_lock_id"] = 4
        _, validation = self.audit(phase88=phase88)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("exactly the four shared interactions" in error for error in validation["errors"]))

    def test_resource_membership_must_match_event_resource_sets(self):
        phase125 = copy.deepcopy(self.inputs["phase125"])
        phase125["resources"][0]["event_ids"] = [2]
        _, validation = self.audit(phase125=phase125)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("resource 0 membership differs" in error for error in validation["errors"]))

    def test_event_lock_api_must_remain_unwired_and_not_create_players(self):
        phase85 = copy.deepcopy(self.inputs["phase85"])
        phase85["implementation"]["creates_players"] = True
        _, validation = self.audit(phase85=phase85)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("creates_players" in error for error in validation["errors"]))

    def test_phase131_runtime_and_patch_boundaries_remain_closed(self):
        phase131 = copy.deepcopy(self.inputs["phase131"])
        phase131["authorization"]["mission_handler_patch_authorized"] = True
        _, validation = self.audit(phase131=phase131)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("patch authorization false" in error for error in validation["errors"]))

    def test_event_two_and_three_resource_order_must_be_sorted(self):
        phase125 = copy.deepcopy(self.inputs["phase125"])
        phase125["event_resource_map"][2]["resource_ids"] = [1, 0, 2]
        _, validation = self.audit(phase125=phase125)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("resource IDs differ" in error for error in validation["errors"]))


if __name__ == "__main__":
    unittest.main()
