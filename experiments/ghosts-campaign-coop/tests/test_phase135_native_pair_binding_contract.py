import copy
import json
import unittest
from pathlib import Path

from tools.verify_phase135_native_pair_binding_contract import (
    audit_native_pair_contract,
    load_inputs,
    sha256_file,
)

PROJECT = Path(__file__).resolve().parents[1]


class Phase135NativePairBindingContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.phase85, cls.phase88, cls.phase134, cls.source, cls.source_path = load_inputs(PROJECT)

    def audit(self, source=None, phase88=None, phase134=None):
        return audit_native_pair_contract(
            self.source if source is None else source,
            phase85=self.phase85,
            phase88=copy.deepcopy(self.phase88) if phase88 is None else phase88,
            phase134=copy.deepcopy(self.phase134) if phase134 is None else phase134,
            source_path="client/ps3/gsc/ghc_campaign_local_session.gsc",
            source_sha256=sha256_file(self.source_path),
        )

    def test_native_pair_binding_contract_is_consistent_but_not_runtime_proven(self):
        plan, validation = self.audit()
        self.assertEqual(validation["status"], "PASS_NATIVE_PAIR_BINDING_CONTRACT_NOT_PROVEN", validation["errors"])
        self.assertEqual(plan["status"], "NATIVE_PAIR_BINDING_CONTRACT_VALIDATED_NOT_PROVEN")
        self.assertEqual(plan["runtime_boundary"]["player_two"], "NOT_PROVEN")
        self.assertFalse(plan["runtime_boundary"]["mission_handler_patch_authorized"])

    def test_checked_in_phase135_plan_and_validation_match_live_source(self):
        plan, validation = self.audit()
        checked_plan = json.loads(
            (PROJECT / "reports" / "PHASE135_NATIVE_PAIR_BINDING_PLAN.json").read_text(encoding="utf-8")
        )
        checked_validation = json.loads(
            (PROJECT / "reports" / "PHASE135_VALIDATION.json").read_text(encoding="utf-8")
        )
        self.assertEqual(plan, checked_plan)
        self.assertEqual(validation, checked_validation)

    def test_bind_must_require_exactly_two_native_players(self):
        source = self.source.replace("if ( var_0 != 2 )", "if ( var_0 < 2 )", 1)
        _, validation = self.audit(source=source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("exactly two" in error for error in validation["errors"]))

    def test_bind_must_reject_duplicate_primary_and_secondary(self):
        source = self.source.replace("level.ghc_campaign_session_status = 4;", "level.ghc_campaign_session_status = 0;", 1)
        _, validation = self.audit(source=source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("duplicate primary" in error for error in validation["errors"]))

    def test_campaign_aliases_must_map_primary_and_secondary_correctly(self):
        source = self.source.replace(
            "level.player = level.ghc_campaign_player_0;\n    level.playengineeffects = level.ghc_campaign_player_1;",
            "level.player = level.ghc_campaign_player_1;\n    level.playengineeffects = level.ghc_campaign_player_0;",
            1,
        )
        _, validation = self.audit(source=source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("Campaign aliases must be assigned" in error for error in validation["errors"]))

    def test_event_lock_must_initialize_before_session_ready(self):
        source = self.source.replace(
            "if ( !ghc_campaign_event_lock_init() )",
            "level.ghc_campaign_session_ready = 1;\n    if ( !ghc_campaign_event_lock_init() )",
            1,
        )
        _, validation = self.audit(source=source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("event-lock initialization must succeed" in error for error in validation["errors"]))

    def test_native_pair_current_must_reenumerate_live_engine_players(self):
        start = self.source.index("ghc_campaign_native_pair_is_current()\n{")
        end = self.source.index("ghc_campaign_player_for_slot(", start)
        body = self.source[start:end].replace(
            'getentarray( "player", "classname" )',
            'getentarray( "other", "classname" )',
            1,
        )
        source = self.source[:start] + body + self.source[end:]
        _, validation = self.audit(source=source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("fresh engine player array" in error for error in validation["errors"]))

    def test_watcher_must_invalidate_stale_pair_after_eight_checks(self):
        source = self.source.replace("var_0 >= 8", "var_0 >= 2", 1)
        _, validation = self.audit(source=source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("eight consecutive stale-pair checks" in error for error in validation["errors"]))

    def test_invalidation_must_clear_event_locks_and_both_drill_slots(self):
        start = self.source.index("ghc_campaign_invalidate_local_session()\n{")
        end = self.source.index("ghc_campaign_native_pair_is_current()\n{", start)
        body = self.source[start:end].replace(
            "ghc_campaign_event_lock_clear_active();",
            "/* lock cleanup omitted */",
            1,
        )
        source = self.source[:start] + body + self.source[end:]
        _, validation = self.audit(source=source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("active event/resource locks" in error for error in validation["errors"]))

    def test_session_cleanup_must_rebuild_original_playerpiggyback(self):
        start = self.source.index("ghc_campaign_clear_session_aliases()\n{")
        end = self.source.index("ghc_campaign_invalidate_local_session()\n{", start)
        body = self.source[start:end].replace(
            "level.playerpiggyback = var_0;",
            "level.playerpiggyback = [];",
            1,
        )
        source = self.source[:start] + body + self.source[end:]
        _, validation = self.audit(source=source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("session alias cleanup must rebuild the original playerpiggyback" in error for error in validation["errors"]))


if __name__ == "__main__":
    unittest.main()
