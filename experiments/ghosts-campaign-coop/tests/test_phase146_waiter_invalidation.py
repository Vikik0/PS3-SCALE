import json
import unittest
from pathlib import Path
from tools.verify_phase136_rebind_progress_persistence import extract_function
from tools.verify_phase146_waiter_invalidation import audit_waiter_invalidation, sha256_file

PROJECT = Path(__file__).resolve().parents[1]
SOURCE_PATH = PROJECT / "client" / "ps3" / "gsc" / "ghc_campaign_local_session.gsc"
INVENTORY_PATH = PROJECT / "reports" / "PHASE118_TRIGGER_CALLSITE_INVENTORY.json"

class Phase146WaiterInvalidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SOURCE_PATH.read_text(encoding="utf-8")
        cls.inventory = json.loads(INVENTORY_PATH.read_text(encoding="utf-8"))
        cls.source_hash = sha256_file(SOURCE_PATH)

    def audit(self, source=None, inventory=None):
        return audit_waiter_invalidation(
            self.source if source is None else source,
            self.inventory if inventory is None else inventory,
            source_sha256=self.source_hash,
        )

    def test_lifetime_contract_passes_without_claiming_mission_migration(self):
        plan, validation = self.audit()
        self.assertEqual(validation["status"], "PASS_WAITER_INVALIDATION_NOT_WIRED", validation["errors"])
        self.assertEqual(plan["mission_migration_boundary"]["migrated_callsites"], 0)

    def test_checked_in_phase146_plan_and_validation_match_source(self):
        plan, validation = self.audit()
        self.assertEqual(plan, json.loads((PROJECT / "reports" / "PHASE146_WAITER_INVALIDATION_PLAN.json").read_text(encoding="utf-8")))
        self.assertEqual(validation, json.loads((PROJECT / "reports" / "PHASE146_VALIDATION.json").read_text(encoding="utf-8")))

    def test_session_invalidation_notifies_before_teardown(self):
        body = extract_function(self.source, "ghc_campaign_invalidate_local_session")
        source = self.source.replace(body, body.replace('level notify( "ghc_campaign_session_invalidated" );', "", 1))
        _, validation = self.audit(source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("notify suspended waiters before clearing" in e for e in validation["errors"]))

    def test_trigger_wait_ends_on_session_invalidation(self):
        body = extract_function(self.source, "ghc_campaign_wait_for_owned_trigger")
        source = self.source.replace(body, body.replace('level endon( "ghc_campaign_session_invalidated" );', "", 1))
        _, validation = self.audit(source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("entity-trigger wait must end" in e for e in validation["errors"]))

    def test_command_wait_ends_on_disconnect(self):
        body = extract_function(self.source, "ghc_campaign_wait_for_owned_player_command")
        source = self.source.replace(body, body.replace('player endon( "disconnect" );', "", 1))
        _, validation = self.audit(source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("disconnect, death and explicit cancellation" in e for e in validation["errors"]))

    def test_command_wait_ends_on_death(self):
        body = extract_function(self.source, "ghc_campaign_wait_for_owned_player_command")
        source = self.source.replace(body, body.replace('player endon( "death" );', "", 1))
        _, validation = self.audit(source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("disconnect, death and explicit cancellation" in e for e in validation["errors"]))

if __name__ == "__main__":
    unittest.main()
