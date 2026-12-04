import json
import unittest
from pathlib import Path

from tools.verify_phase136_rebind_progress_persistence import extract_function
from tools.verify_phase144_runtime_trigger_adapters import audit_runtime_trigger_adapters, sha256_file

PROJECT = Path(__file__).resolve().parents[1]
SOURCE_PATH = PROJECT / "client" / "ps3" / "gsc" / "ghc_campaign_local_session.gsc"
INVENTORY_PATH = PROJECT / "reports" / "PHASE118_TRIGGER_CALLSITE_INVENTORY.json"

class Phase144RuntimeTriggerAdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SOURCE_PATH.read_text(encoding="utf-8")
        cls.inventory = json.loads(INVENTORY_PATH.read_text(encoding="utf-8"))
        cls.source_hash = sha256_file(SOURCE_PATH)

    def audit(self, source=None, inventory=None):
        return audit_runtime_trigger_adapters(
            self.source if source is None else source,
            self.inventory if inventory is None else inventory,
            source_sha256=self.source_hash,
        )

    def test_runtime_adapters_pass_but_mission_migration_remains_blocked(self):
        plan, validation = self.audit()
        self.assertEqual(validation["status"], "PASS_RUNTIME_TRIGGER_ADAPTERS_NOT_WIRED", validation["errors"])
        self.assertEqual(plan["mission_migration_boundary"]["original_generic_trigger_callsites"], 15)
        self.assertEqual(plan["mission_migration_boundary"]["migrated_callsites"], 0)
        self.assertEqual(plan["mission_migration_boundary"]["critical_interactions_ready"], "0/4")

    def test_checked_in_phase144_plan_and_validation_match_source(self):
        plan, validation = self.audit()
        self.assertEqual(plan, json.loads((PROJECT / "reports" / "PHASE144_RUNTIME_TRIGGER_ADAPTER_PLAN.json").read_text(encoding="utf-8")))
        checked = json.loads((PROJECT / "reports" / "PHASE144_VALIDATION.json").read_text(encoding="utf-8"))
        self.assertEqual(validation["phase"], checked["phase"])
        self.assertEqual(validation["title"], checked["title"])
        self.assertEqual(validation["checks"], checked["checks"])
        self.assertEqual(validation["inventory_boundary"], checked["inventory_boundary"])
        self.assertEqual(validation["errors"], checked["errors"])

    def test_trigger_adapter_rechecks_trigger_lifetime_after_wait(self):
        body = extract_function(self.source, "ghc_campaign_wait_for_owned_trigger")
        source = self.source.replace(body, body.replace("!isdefined( trigger_ent ) || !isdefined( activator )", "!isdefined( activator )", 1))
        _, validation = self.audit(source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("trigger and activator lifetime" in error for error in validation["errors"]))

    def test_player_command_adapter_registers_explicit_player_before_wait(self):
        body = extract_function(self.source, "ghc_campaign_wait_for_owned_player_command")
        source = self.source.replace(body, body.replace("player notifyonplayercommand( notify_name, command_string );", "", 1))
        _, validation = self.audit(source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("register notifyonplayercommand" in error for error in validation["errors"]))

    def test_player_command_adapter_cannot_fall_back_to_level_player(self):
        body = extract_function(self.source, "ghc_campaign_wait_for_owned_player_command")
        source = self.source.replace(body, body.replace("player waittill( notify_name );", "level.player waittill( notify_name );", 1))
        _, validation = self.audit(source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("global player alias" in error for error in validation["errors"]))

    def test_release_rejects_non_boolean_completion(self):
        body = extract_function(self.source, "ghc_campaign_release_owned_trigger")
        source = self.source.replace(body, body.replace("( completed != 0 && completed != 1 )", "( completed != 0 )", 1))
        _, validation = self.audit(source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("completion boolean" in error for error in validation["errors"]))

    def test_inventory_cannot_claim_callsite_migration(self):
        inventory = dict(self.inventory)
        inventory["summary"] = dict(inventory["summary"])
        inventory["summary"]["migrated"] = 1
        _, validation = self.audit(inventory=inventory)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("zero migrated" in error for error in validation["errors"]))

if __name__ == "__main__":
    unittest.main()
