import json
import re
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
MAP = PROJECT / "reports" / "PHASE125_SHARED_RESOURCE_MAP.json"
GSC = PROJECT / "client" / "ps3" / "gsc" / "ghc_campaign_local_session.gsc"
HEADER = PROJECT / "tests" / "campaign_event_lock_model.h"
MODEL = PROJECT / "tests" / "campaign_event_lock_model.c"


class Phase125SharedResourceMapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(MAP.read_text(encoding="utf-8"))
        cls.gsc = GSC.read_text(encoding="utf-8")
        cls.header = HEADER.read_text(encoding="utf-8")
        cls.model = MODEL.read_text(encoding="utf-8")

    def test_resource_ids_are_unique_and_contiguous(self):
        resources = self.data["resources"]
        ids = [item["id"] for item in resources]
        self.assertEqual(ids, list(range(6)))
        self.assertEqual(len(ids), len(set(ids)))

    def test_event_resource_sets_match_phase_90_shared_state_findings(self):
        mapping = {item["event_lock_id"]: item["resource_ids"] for item in self.data["event_resource_map"]}
        self.assertEqual(mapping[0], [4])
        self.assertEqual(mapping[1], [5])
        self.assertEqual(mapping[2], [0, 1, 2])
        self.assertEqual(mapping[3], [0, 1, 3])
        resources = {item["id"]: item for item in self.data["resources"]}
        self.assertIn("weapon_hide", resources[2]["name"])
        self.assertIn("gun_down_trigger", resources[2]["description"])
        self.assertIn("upload flags", resources[3]["description"])

    def test_only_cornered_events_two_and_three_share_resources(self):
        mapping = {item["event_lock_id"]: set(item["resource_ids"]) for item in self.data["event_resource_map"]}
        conflicts = []
        event_ids = sorted(mapping)
        for index, left in enumerate(event_ids):
            for right in event_ids[index + 1:]:
                shared = sorted(mapping[left] & mapping[right])
                if shared:
                    conflicts.append({"events": [left, right], "resource_ids": shared})
        self.assertEqual(conflicts, [{"events": [2, 3], "resource_ids": [0, 1]}])
        self.assertEqual(self.data["conflicts"], conflicts)

    def test_gsc_and_c_model_expose_matching_resource_ids_and_policy(self):
        for resource in self.data["resources"]:
            resource_id = resource["id"]
            self.assertRegex(self.header, rf"RESOURCE_[A-Z_]+ = {resource_id}")
            self.assertIn(f"resource_id == {resource_id}", self.gsc)
            self.assertIn(f"resource_id == GHC_CAMPAIGN_RESOURCE_", self.model)
        self.assertIn("GHC_CAMPAIGN_EVENT_LOCK_RESOURCE_COUNT 6u", self.header)
        self.assertIn("event_id == 2", self.model)
        self.assertIn("event_id == 3", self.model)

    def test_shared_resource_names_are_grounded_in_phase_90_graph(self):
        graph = json.loads((PROJECT / "reports" / "PHASE90_MISSION_EVENT_REFACTOR_GRAPH.json").read_text(encoding="utf-8"))
        event2 = next(item for item in graph["chains"] if item["event_lock_id"] == 2)
        event3 = next(item for item in graph["chains"] if item["event_lock_id"] == 3)
        state2 = " ".join(event2["shared_state"]).lower()
        state3 = " ".join(event3["shared_state"]).lower()
        self.assertIn("ammocounterhide", state2)
        self.assertIn("level.allow_fire", state2)
        self.assertIn("aimaimassistrange", state2.replace("_", ""))
        self.assertIn("ammocounterhide", state3)
        self.assertIn("allow_fire", state3)
        self.assertIn("level.device", state3)
        self.assertIn("virus_dynamic_dof", state3)


if __name__ == "__main__":
    unittest.main()
