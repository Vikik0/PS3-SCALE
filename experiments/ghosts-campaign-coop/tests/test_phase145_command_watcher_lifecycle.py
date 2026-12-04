import json
import unittest
from pathlib import Path
from tools.verify_phase136_rebind_progress_persistence import extract_function
from tools.verify_phase145_command_watcher_lifecycle import audit_command_watcher_lifecycle, sha256_file

PROJECT = Path(__file__).resolve().parents[1]
SOURCE_PATH = PROJECT / "client" / "ps3" / "gsc" / "ghc_campaign_local_session.gsc"
INVENTORY_PATH = PROJECT / "reports" / "PHASE118_TRIGGER_CALLSITE_INVENTORY.json"

class Phase145CommandWatcherLifecycleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SOURCE_PATH.read_text(encoding="utf-8")
        cls.inventory = json.loads(INVENTORY_PATH.read_text(encoding="utf-8"))
        cls.source_hash = sha256_file(SOURCE_PATH)

    def audit(self, source=None, inventory=None):
        return audit_command_watcher_lifecycle(
            self.source if source is None else source,
            self.inventory if inventory is None else inventory,
            source_sha256=self.source_hash,
        )

    def test_watcher_lifecycle_passes_without_claiming_mission_migration(self):
        plan, validation = self.audit()
        self.assertEqual(validation["status"], "PASS_COMMAND_WATCHER_LIFECYCLE_NOT_WIRED", validation["errors"])
        self.assertEqual(plan["mission_migration_boundary"]["migrated_callsites"], 0)
        self.assertEqual(plan["mission_migration_boundary"]["critical_interactions_ready"], "0/4")

    def test_checked_in_phase145_plan_and_validation_match_source(self):
        plan, validation = self.audit()
        self.assertEqual(plan, json.loads((PROJECT / "reports" / "PHASE145_COMMAND_WATCHER_PLAN.json").read_text(encoding="utf-8")))
        checked = json.loads((PROJECT / "reports" / "PHASE145_VALIDATION.json").read_text(encoding="utf-8"))
        self.assertEqual(validation["phase"], checked["phase"])
        self.assertEqual(validation["title"], checked["title"])
        self.assertEqual(validation["checks"], checked["checks"])
        self.assertEqual(validation["coordinator_contract"], checked["coordinator_contract"])
        self.assertEqual(validation["mission_migration_boundary"], checked["mission_migration_boundary"])
        self.assertEqual(validation["errors"], checked["errors"])

    def test_cancellation_endon_must_be_armed_before_wait(self):
        body = extract_function(self.source, "ghc_campaign_wait_for_owned_player_command")
        source = self.source.replace(body, body.replace('player endon( "ghc_campaign_owned_command_watch_cancel" );', "", 1))
        _, validation = self.audit(source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("endon before registering and waiting" in e for e in validation["errors"]))

    def test_coordinator_notification_must_follow_lock_acquire(self):
        body = extract_function(self.source, "ghc_campaign_wait_for_owned_player_command")
        source = self.source.replace(body, body.replace('level notify( "ghc_campaign_owned_player_command_ready", player, event_id );', "", 1))
        _, validation = self.audit(source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("notify the coordinator only after" in e for e in validation["errors"]))

    def test_cancel_helper_must_match_endon_event(self):
        body = extract_function(self.source, "ghc_campaign_cancel_owned_player_command_watch")
        source = self.source.replace(body, body.replace('player notify( "ghc_campaign_owned_command_watch_cancel" );', 'player notify( "wrong_cancel_event" );', 1))
        _, validation = self.audit(source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("same event used by the waiter's endon" in e for e in validation["errors"]))

    def test_watcher_must_not_use_global_player_alias(self):
        body = extract_function(self.source, "ghc_campaign_wait_for_owned_player_command")
        source = self.source.replace(body, body.replace("player waittill( notify_name );", "level.player waittill( notify_name );", 1))
        _, validation = self.audit(source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("global player alias" in e for e in validation["errors"]))

    def test_inventory_cannot_claim_callsite_migration(self):
        inventory = dict(self.inventory)
        inventory["summary"] = dict(inventory["summary"])
        inventory["summary"]["migrated"] = 1
        _, validation = self.audit(inventory=inventory)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("zero migrated" in e for e in validation["errors"]))

if __name__ == "__main__":
    unittest.main()
