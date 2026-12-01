import copy
import json
import unittest
from pathlib import Path

from tools.verify_phase127_resource_profile_parity import load_project, validate_contract

PROJECT = Path(__file__).resolve().parents[1]


class Phase127ResourceProfileParityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = load_project(PROJECT)

    def audit(self, **overrides):
        values = dict(self.inputs)
        values.update(overrides)
        return validate_contract(**values)

    def test_current_gsc_c_model_and_canonical_map_are_in_parity(self):
        report = self.audit()
        self.assertEqual(report["status"], "STATIC_CONTRACT_PARITY_PASS", report["errors"])
        self.assertTrue(all(report["checks"].values()))
        self.assertEqual(
            {item["event_lock_id"]: item["resource_ids"] for item in report["event_resource_map"]},
            {0: [4], 1: [5], 2: [0, 1, 2], 3: [0, 1, 3]},
        )

    def test_gsc_event_resource_mapping_drift_is_rejected(self):
        gsc = self.inputs["gsc_source"].replace(
            "event_id == 0 && resource_id == 4",
            "event_id == 0 && resource_id == 3",
            1,
        )
        report = self.audit(gsc_source=gsc)
        self.assertEqual(report["status"], "FAIL")
        self.assertTrue(any("GSC event-resource mapping differs" in item for item in report["errors"]))

    def test_c_model_event_resource_mapping_drift_is_rejected(self):
        model = self.inputs["c_model_source"].replace(
            "event_id == 0 && resource_id == GHC_CAMPAIGN_RESOURCE_FLARESTACK_TIMELINE",
            "event_id == 0 && resource_id == GHC_CAMPAIGN_RESOURCE_CARRIER_ROPE_STATE",
            1,
        )
        report = self.audit(c_model_source=model)
        self.assertEqual(report["status"], "FAIL")
        self.assertTrue(any("C host-model event-resource mapping differs" in item for item in report["errors"]))

    def test_unsorted_or_duplicate_canonical_resource_sets_are_rejected(self):
        data = copy.deepcopy(self.inputs["resource_map"])
        data["event_resource_map"][2]["resource_ids"] = [1, 0, 2]
        report = self.audit(resource_map=data)
        self.assertEqual(report["status"], "FAIL")
        self.assertTrue(any("sorted and unique" in item for item in report["errors"]))

    def test_non_yielding_gsc_critical_section_is_enforced(self):
        gsc = self.inputs["gsc_source"].replace(
            "/* All checks passed: commit the complete set without yielding. */",
            "wait 0.05;\n    /* All checks passed: commit the complete set without yielding. */",
            1,
        )
        report = self.audit(gsc_source=gsc)
        self.assertEqual(report["status"], "FAIL")
        self.assertTrue(any("GSC acquire critical section must not wait" in item for item in report["errors"]))

    def test_phase126_runtime_claims_cannot_be_promoted_without_evidence(self):
        validation = copy.deepcopy(self.inputs["phase126_validation"])
        validation["runtime_boundary"]["native_campaign_player_two_proven"] = True
        report = self.audit(phase126_validation=validation)
        self.assertEqual(report["status"], "FAIL")
        self.assertTrue(any("runtime boundary must remain explicitly unproven" in item for item in report["errors"]))

    def test_checked_in_phase127_report_matches_live_audit(self):
        expected = json.loads((PROJECT / "reports" / "PHASE127_VALIDATION.json").read_text(encoding="utf-8"))
        self.assertEqual(self.audit(), expected)


if __name__ == "__main__":
    unittest.main()
