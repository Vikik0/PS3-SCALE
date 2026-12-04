import copy
import json
import unittest
from pathlib import Path

from tools.verify_phase134_resource_table_implementation import (
    load_inputs,
    sha256_file,
    validate_resource_table,
)

PROJECT = Path(__file__).resolve().parents[1]


class Phase134ResourceTableImplementationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.phase85, cls.phase125, cls.phase132, cls.source, cls.source_path = load_inputs(PROJECT)

    def audit(self, source=None, phase125=None, phase132=None):
        return validate_resource_table(
            self.source if source is None else source,
            phase85=self.phase85,
            phase125=copy.deepcopy(self.phase125) if phase125 is None else phase125,
            phase132=copy.deepcopy(self.phase132) if phase132 is None else phase132,
            source_path="client/ps3/gsc/ghc_campaign_local_session.gsc",
            source_sha256=sha256_file(self.source_path),
        )

    def test_gsc_resource_allowlist_matches_phase125_and_phase132(self):
        plan, validation = self.audit()
        self.assertEqual(validation["status"], "PASS_RESOURCE_TABLE_IMPLEMENTATION_NOT_WIRED", validation["errors"])
        self.assertEqual(plan["status"], "RESOURCE_TABLE_IMPLEMENTATION_VALIDATED_NOT_WIRED")
        self.assertEqual(
            [item["resource_ids"] for item in plan["resource_allowlist"]],
            [[4], [5], [0, 1, 2], [0, 1, 3]],
        )

    def test_checked_in_phase134_plan_and_validation_match_live_source_audit(self):
        plan, validation = self.audit()
        checked_plan = json.loads(
            (PROJECT / "reports" / "PHASE134_RESOURCE_TABLE_IMPLEMENTATION_PLAN.json").read_text(encoding="utf-8")
        )
        checked_validation = json.loads(
            (PROJECT / "reports" / "PHASE134_VALIDATION.json").read_text(encoding="utf-8")
        )
        self.assertEqual(plan, checked_plan)
        self.assertEqual(validation, checked_validation)

    def test_checked_in_phase134_plan_and_validation_match_live_source_audit(self):
        plan, validation = self.audit()
        checked_plan = json.loads(
            (PROJECT / "reports" / "PHASE134_RESOURCE_TABLE_IMPLEMENTATION_PLAN.json").read_text(encoding="utf-8")
        )
        checked_validation = json.loads(
            (PROJECT / "reports" / "PHASE134_VALIDATION.json").read_text(encoding="utf-8")
        )
        self.assertEqual(plan, checked_plan)
        self.assertEqual(validation, checked_validation)

    def test_event_zero_must_only_own_flarestack_resource_four(self):
        source = self.source.replace("event_id == 0 && resource_id == 4", "event_id == 0 && resource_id == 5", 1)
        _, validation = self.audit(source=source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("event 0 resource 4" in error for error in validation["errors"]))

    def test_event_id_validator_must_reject_id_sixteen(self):
        start = self.source.index("ghc_campaign_event_lock_event_id_is_valid(")
        end = self.source.index("ghc_campaign_event_lock_slot_is_valid(", start)
        body = self.source[start:end].replace(
            "|| event_id == 14 || event_id == 15 )",
            "|| event_id == 14 || event_id == 15 || event_id == 16 )",
            1,
        )
        source = self.source[:start] + body + self.source[end:]
        _, validation = self.audit(source=source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("event ID validator must reject IDs 16 and above" in error for error in validation["errors"]))

    def test_resource_id_validator_must_reject_resource_six(self):
        start = self.source.index("ghc_campaign_event_lock_resource_id_is_valid(")
        end = self.source.index("ghc_campaign_event_lock_event_allows_resource(", start)
        body = self.source[start:end].replace(
            "|| resource_id == 3 || resource_id == 4 || resource_id == 5 )",
            "|| resource_id == 3 || resource_id == 4 || resource_id == 5 || resource_id == 6 )",
            1,
        )
        source = self.source[:start] + body + self.source[end:]
        _, validation = self.audit(source=source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("resource ID validator must reject resource IDs 6 and above" in error for error in validation["errors"]))

    def test_cornered_upload_must_keep_resource_three(self):
        source = self.source.replace("resource_id == 3 )", "resource_id == 2 )", 1)
        _, validation = self.audit(source=source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("event 3 resource 3" in error for error in validation["errors"]))

    def test_abort_cleanup_must_clear_owner_and_event_for_every_resource(self):
        source = self.source.replace(
            "level.ghc_campaign_event_lock_resource_event[var_0] = -1;",
            "level.ghc_campaign_event_lock_resource_event[var_0] = 0;",
            1,
        )
        _, validation = self.audit(source=source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("clear both resource owner and event ID" in error for error in validation["errors"]))

    def test_invalid_active_resource_query_must_fail_closed(self):
        source = self.source.replace(
            "return 1;\n\n    for ( var_0 = 0; var_0 < 6; var_0++ )",
            "return 0;\n\n    for ( var_0 = 0; var_0 < 6; var_0++ )",
            1,
        )
        _, validation = self.audit(source=source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("fail closed" in error for error in validation["errors"]))

    def test_lock_state_validator_must_keep_exact_resource_table_sizes(self):
        start = self.source.index("ghc_campaign_event_lock_state_is_valid(")
        end = self.source.index("ghc_campaign_event_lock_init(", start)
        body = self.source[start:end].replace(
            "level.ghc_campaign_event_lock_resource_owner.size != 6",
            "level.ghc_campaign_event_lock_resource_owner.size != 5",
            1,
        )
        source = self.source[:start] + body + self.source[end:]
        _, validation = self.audit(source=source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("resource owner table" in error for error in validation["errors"]))

    def test_initializer_must_fill_all_six_resource_slots(self):
        start = self.source.index("ghc_campaign_event_lock_recover_transient_state()\n{")
        end = self.source.index("ghc_campaign_event_lock_init()\n{", start)
        body = self.source[start:end].replace("var_2 < 6", "var_2 < 5", 1)
        source = self.source[:start] + body + self.source[end:]
        _, validation = self.audit(source=source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("resource owner/event arrays" in error for error in validation["errors"]))

    def test_phase125_resource_membership_drift_is_rejected(self):
        phase125 = copy.deepcopy(self.phase125)
        phase125["resources"][0]["event_ids"] = [2]
        _, validation = self.audit(phase125=phase125)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("resource 0 event membership" in error for error in validation["errors"]))

    def test_phase132_resource_plan_drift_is_rejected(self):
        phase132 = copy.deepcopy(self.phase132)
        phase132["leases"][3]["resource_ids_acquire_in_order"] = [0, 1, 2]
        _, validation = self.audit(phase132=phase132)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("Phase 132 lease plan differs" in error for error in validation["errors"]))


if __name__ == "__main__":
    unittest.main()
