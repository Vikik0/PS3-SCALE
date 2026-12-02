import copy
import json
import unittest
from pathlib import Path

from tools.verify_phase136_rebind_progress_persistence import (
    audit_progress_persistence,
    load_inputs,
    sha256_file,
)

PROJECT = Path(__file__).resolve().parents[1]


class Phase136RebindProgressPersistenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.phase85, cls.phase135, cls.source, cls.source_path = load_inputs(PROJECT)

    def audit(self, source=None, phase135=None):
        return audit_progress_persistence(
            self.source if source is None else source,
            phase85=self.phase85,
            phase135=copy.deepcopy(self.phase135) if phase135 is None else phase135,
            source_path="client/ps3/gsc/ghc_campaign_local_session.gsc",
            source_sha256=sha256_file(self.source_path),
        )

    def test_rebind_preserves_mission_progress_and_clears_transient_ownership(self):
        plan, validation = self.audit()
        self.assertEqual(validation["status"], "PASS_REBIND_PROGRESS_PERSISTENCE_NOT_PROVEN", validation["errors"])
        self.assertEqual(plan["status"], "REBIND_PROGRESS_PERSISTENCE_VALIDATED_NOT_PROVEN")
        self.assertTrue(plan["persistence_contract"]["event_completion_survives_valid_event_lock_reinit"])
        self.assertTrue(plan["persistence_contract"]["session_invalidation_preserves_event_and_drill_completion"])

    def test_checked_in_phase136_plan_and_validation_match_live_source(self):
        plan, validation = self.audit()
        checked_plan = json.loads(
            (PROJECT / "reports" / "PHASE136_REBIND_PROGRESS_PERSISTENCE_PLAN.json").read_text(encoding="utf-8")
        )
        checked_validation = json.loads(
            (PROJECT / "reports" / "PHASE136_VALIDATION.json").read_text(encoding="utf-8")
        )
        self.assertEqual(plan, checked_plan)
        self.assertEqual(validation, checked_validation)

    def test_event_lock_reinit_must_preserve_existing_completion(self):
        source = self.source.replace(
            "return ghc_campaign_event_lock_state_is_valid();",
            "level.ghc_campaign_event_lock_owner = [];\n        return ghc_campaign_event_lock_state_is_valid();",
            1,
        )
        _, validation = self.audit(source=source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("event-lock reinitialization must preserve" in error for error in validation["errors"]))

    def test_event_abort_must_not_clear_completion(self):
        start = self.source.index("ghc_campaign_event_lock_abort_slot( slot )\n{")
        end = self.source.index("ghc_campaign_event_lock_abort_player(", start)
        body = self.source[start:end].replace(
            "level.ghc_campaign_event_lock_active[slot] = -1;",
            "level.ghc_campaign_event_lock_active[slot] = -1;\n    level.ghc_campaign_event_lock_complete[var_0] = 0;",
            1,
        )
        source = self.source[:start] + body + self.source[end:]
        _, validation = self.audit(source=source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("event abort must clear transient ownership" in error for error in validation["errors"]))

    def test_clear_active_must_not_reset_mission_completion(self):
        start = self.source.index("ghc_campaign_event_lock_clear_active()\n{")
        end = self.source.index("ghc_campaign_event_lock_owner(", start)
        body = self.source[start:end].replace(
            "ghc_campaign_event_lock_abort_slot( 1 );",
            "ghc_campaign_event_lock_abort_slot( 1 );\n    level.ghc_campaign_event_lock_complete[0] = 0;",
            1,
        )
        source = self.source[:start] + body + self.source[end:]
        _, validation = self.audit(source=source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("clear-active must preserve" in error for error in validation["errors"]))

    def test_explicit_event_reset_must_refuse_active_owner(self):
        start = self.source.index("ghc_campaign_event_lock_reset( event_id )\n{")
        end = self.source.index("ghc_campaign_event_lock_resource_slot_has_active_for_event(", start)
        body = self.source[start:end].replace(
            "if ( level.ghc_campaign_event_lock_owner[event_id] != -1\n        || level.ghc_campaign_event_lock_active[0] == event_id\n        || level.ghc_campaign_event_lock_active[1] == event_id )",
            "if ( 0 )",
            1,
        )
        source = self.source[:start] + body + self.source[end:]
        _, validation = self.audit(source=source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("event reset must refuse" in error for error in validation["errors"]))

    def test_drill_state_reinit_must_preserve_completion(self):
        source = self.source.replace(
            "if ( isdefined( level.ghc_campaign_drill_state_initialized )\n        && level.ghc_campaign_drill_state_initialized )\n        return;",
            "if ( isdefined( level.ghc_campaign_drill_state_initialized )\n        && level.ghc_campaign_drill_state_initialized )\n        level.ghc_campaign_drill_complete_0 = 0;",
            1,
        )
        _, validation = self.audit(source=source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("drill-state reinitialization must preserve" in error for error in validation["errors"]))

    def test_drill_abort_must_not_clear_completion_flags(self):
        start = self.source.index("ghc_campaign_drill_abort_slot( var_0 )\n{")
        end = self.source.index("ghc_campaign_drill_abort_player(", start)
        body = self.source[start:end].replace(
            "return 1;",
            "level.ghc_campaign_drill_complete_0 = 0;\n    return 1;",
            1,
        )
        source = self.source[:start] + body + self.source[end:]
        _, validation = self.audit(source=source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("drill abort must clear active ownership" in error for error in validation["errors"]))

    def test_session_invalidation_must_preserve_completion_tables(self):
        start = self.source.index("ghc_campaign_invalidate_local_session()\n{")
        end = self.source.index("ghc_campaign_native_pair_is_current()\n{", start)
        body = self.source[start:end].replace(
            "level.ghc_campaign_session_ready = 0;",
            "level.ghc_campaign_event_lock_complete[0] = 0;\n    level.ghc_campaign_session_ready = 0;",
            1,
        )
        source = self.source[:start] + body + self.source[end:]
        _, validation = self.audit(source=source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("session invalidation must not reset mission event completion" in error for error in validation["errors"]))

    def test_native_rebind_must_initialize_state_before_ready(self):
        source = self.source.replace(
            "if ( !ghc_campaign_event_lock_init() )",
            "level.ghc_campaign_session_ready = 1;\n    if ( !ghc_campaign_event_lock_init() )",
            1,
        )
        _, validation = self.audit(source=source)
        self.assertEqual(validation["status"], "FAIL")
        self.assertTrue(any("native pair rebind must restore the lock API" in error for error in validation["errors"]))


if __name__ == "__main__":
    unittest.main()
