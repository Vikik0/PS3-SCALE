import json
import unittest
from pathlib import Path
from tools.verify_phase142_event_lock_recovery import audit_event_lock_recovery, sha256_file
from tools.verify_phase136_rebind_progress_persistence import extract_function

PROJECT = Path(__file__).resolve().parents[1]
SOURCE_PATH = PROJECT / "client" / "ps3" / "gsc" / "ghc_campaign_local_session.gsc"

class Phase142EventLockRecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SOURCE_PATH.read_text(encoding="utf-8")
        cls.source_hash = sha256_file(SOURCE_PATH)

    def audit(self, source=None):
        return audit_event_lock_recovery(self.source if source is None else source, source_sha256=self.source_hash)

    def test_recovery_contract_is_valid_but_not_runtime_proven(self):
        plan, validation = self.audit()
        self.assertEqual(validation["status"], "PASS_TRANSIENT_EVENT_LOCK_RECOVERY_NOT_PROVEN", validation["errors"])
        self.assertEqual(plan["status"], "TRANSIENT_EVENT_LOCK_RECOVERY_VALIDATED_NOT_PROVEN")
        self.assertFalse(plan["runtime_boundary"]["native_campaign_player_two_proven"])

    def test_checked_in_phase142_plan_and_validation_match_source(self):
        plan, validation = self.audit()
        self.assertEqual(plan, json.loads((PROJECT / "reports" / "PHASE142_EVENT_LOCK_RECOVERY_PLAN.json").read_text(encoding="utf-8")))
        checked_validation = json.loads((PROJECT / "reports" / "PHASE142_VALIDATION.json").read_text(encoding="utf-8"))
        self.assertEqual(validation["phase"], checked_validation["phase"])
        self.assertEqual(validation["title"], checked_validation["title"])
        self.assertEqual(validation["checks"], checked_validation["checks"])
        self.assertEqual(validation["errors"], checked_validation["errors"])

    def test_recovery_must_validate_completion_table_before_mutation(self):
        source = self.source.replace(
            "if ( !ghc_campaign_event_lock_complete_table_is_valid() )\n        return 0;",
            "if ( 0 ) return 0;", 1
        )
        _, validation = self.audit(source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("before mutation" in e or "before resetting" in e for e in validation["errors"]))

    def test_recovery_must_never_reset_completion_flags(self):
        source = self.source.replace(
            "level.ghc_campaign_event_lock_owner = [];",
            "level.ghc_campaign_event_lock_complete = [];\n    level.ghc_campaign_event_lock_owner = [];", 1
        )
        _, validation = self.audit(source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("never replace" in e for e in validation["errors"]))

    def test_init_must_recover_invalid_transient_state(self):
        body = extract_function(self.source, "ghc_campaign_event_lock_init")
        source = self.source.replace(body, body.replace("return ghc_campaign_event_lock_recover_transient_state();", "return 0;"))
        _, validation = self.audit(source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("event-lock init" in e for e in validation["errors"]))

    def test_clear_active_must_recover_invalid_transient_state(self):
        body = extract_function(self.source, "ghc_campaign_event_lock_clear_active")
        source = self.source.replace(body, body.replace("return ghc_campaign_event_lock_recover_transient_state();", "return 0;"))
        _, validation = self.audit(source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("clear-active must recover" in e for e in validation["errors"]))

    def test_corrupt_completion_table_must_fail_closed(self):
        body = extract_function(self.source, "ghc_campaign_event_lock_complete_table_is_valid")
        source = self.source.replace(
            body,
            body.replace(
                "level.ghc_campaign_event_lock_complete[var_0] != 1",
                "level.ghc_campaign_event_lock_complete[var_0] != 2", 1
            )
        )
        _, validation = self.audit(source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("exact numeric booleans" in e for e in validation["errors"]))

if __name__ == "__main__":
    unittest.main()
