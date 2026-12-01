import copy
import json
import unittest
from pathlib import Path

from tools.verify_phase133_event_lock_helper_contract import audit_helper_contract, load_inputs, sha256_file

PROJECT = Path(__file__).resolve().parents[1]
SOURCE_PATH = PROJECT / "client" / "ps3" / "gsc" / "ghc_campaign_local_session.gsc"


class Phase133EventLockHelperContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.phase85, cls.phase88, cls.phase132, cls.source = load_inputs(PROJECT)

    def audit(self, source=None, phase88=None, phase132=None):
        return audit_helper_contract(
            self.source if source is None else source,
            phase85=self.phase85,
            phase88=copy.deepcopy(self.phase88) if phase88 is None else phase88,
            phase132=copy.deepcopy(self.phase132) if phase132 is None else phase132,
            source_path="client/ps3/gsc/ghc_campaign_local_session.gsc",
            source_sha256=sha256_file(SOURCE_PATH),
        )

    def test_current_helper_module_satisfies_the_static_contract(self):
        plan, validation = self.audit()
        self.assertEqual(validation["status"], "PASS_HELPER_CONTRACT_NOT_WIRED", validation["errors"])
        self.assertEqual(plan["status"], "HELPER_CONTRACT_VALIDATED_NOT_WIRED")
        self.assertFalse(plan["integration_boundary"]["event_lock_api_wired_to_original_mission_handlers"])
        self.assertEqual(plan["integration_boundary"]["player_two"], "NOT_PROVEN")

    def test_resource_set_acquire_rejects_descending_or_duplicate_ids(self):
        source = self.source.replace("var_2 <= var_3", "var_2 < var_3", 1)
        _, validation = self.audit(source=source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("duplicate or descending resource IDs" in error for error in validation["errors"]))

    def test_resource_set_acquire_validates_before_mutating(self):
        source = self.source.replace(
            "/* All checks passed: commit the complete set without yielding. */",
            "level.ghc_campaign_event_lock_resource_owner[var_2] = var_0;\n    /* All checks passed: commit the complete set without yielding. */",
            1,
        )
        _, validation = self.audit(source=source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("validate the complete set before committing" in error for error in validation["errors"]))

    def test_trigger_wait_must_precede_lock_acquire(self):
        source = self.source.replace(
            'trigger_ent waittill( "trigger", activator );',
            'ghc_campaign_event_lock_acquire( activator, event_id );\n    trigger_ent waittill( "trigger", activator );',
            1,
        )
        _, validation = self.audit(source=source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("trigger helper must wait for input before acquiring" in error for error in validation["errors"]))

    def test_trigger_wait_must_revalidate_native_pair_after_wait(self):
        start = self.source.index("ghc_campaign_wait_for_owned_trigger(")
        end = self.source.index("ghc_campaign_wait_for_owned_player_command(", start)
        body = self.source[start:end]
        body = body.replace("if ( !ghc_campaign_native_pair_is_current() )", "if ( 0 )")
        source = self.source[:start] + body + self.source[end:]
        _, validation = self.audit(source=source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("trigger helper must revalidate the native player pair" in error for error in validation["errors"]))

    def test_event_cannot_complete_with_an_active_resource_lease(self):
        source = self.source.replace(
            "if ( ghc_campaign_event_lock_resource_slot_has_active_for_event( var_0, event_id ) )\n        return 0;\n\n    if ( completed )",
            "if ( completed )",
            1,
        )
        _, validation = self.audit(source=source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("event completion must be rejected" in error for error in validation["errors"]))

    def test_abort_must_not_mark_the_event_complete(self):
        source = self.source.replace(
            "/* Abort releases every resource lease and never marks the event complete. */",
            "level.ghc_campaign_event_lock_complete[var_0] = 1;\n    /* Abort releases every resource lease and never marks the event complete. */",
            1,
        )
        _, validation = self.audit(source=source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("abort must never mark an event complete" in error for error in validation["errors"]))

    def test_helper_module_must_not_define_original_mission_handlers(self):
        source = self.source + "\ncut_the_rope( player ) { return player; }\n"
        _, validation = self.audit(source=source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("must not define or replace original mission handlers" in error for error in validation["errors"]))

    def test_phase88_and_phase132_must_keep_the_unwired_boundary(self):
        phase88 = copy.deepcopy(self.phase88)
        phase88["mission_handlers_modified"] = True
        _, validation = self.audit(phase88=phase88)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("Phase 88 must keep original mission handlers unchanged" in error for error in validation["errors"]))

    def test_checked_in_phase133_plan_and_validation_match_live_source_audit(self):
        plan, validation = self.audit()
        checked_plan = json.loads(
            (PROJECT / "reports" / "PHASE133_EVENT_LOCK_HELPER_CONTRACT_PLAN.json").read_text(encoding="utf-8")
        )
        checked_validation = json.loads(
            (PROJECT / "reports" / "PHASE133_VALIDATION.json").read_text(encoding="utf-8")
        )
        self.assertEqual(plan, checked_plan)
        self.assertEqual(validation, checked_validation)


if __name__ == "__main__":
    unittest.main()
