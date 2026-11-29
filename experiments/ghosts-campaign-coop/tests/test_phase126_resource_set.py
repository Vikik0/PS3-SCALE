import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
GSC = PROJECT / "client" / "ps3" / "gsc" / "ghc_campaign_local_session.gsc"
HEADER = PROJECT / "tests" / "campaign_event_lock_model.h"
MODEL = PROJECT / "tests" / "campaign_event_lock_model.c"
MODEL_TEST = PROJECT / "tests" / "campaign_event_lock_model_test.c"


class Phase126AtomicResourceSetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gsc = GSC.read_text(encoding="utf-8")
        cls.header = HEADER.read_text(encoding="utf-8")
        cls.model = MODEL.read_text(encoding="utf-8")
        cls.model_test = MODEL_TEST.read_text(encoding="utf-8")

    def test_gsc_batch_acquire_and_release_are_available(self):
        self.assertIn("ghc_campaign_event_lock_resource_set_acquire", self.gsc)
        self.assertIn("ghc_campaign_event_lock_resource_set_release", self.gsc)

    def test_gsc_set_apis_require_sorted_unique_bounded_resource_arrays(self):
        for function in (
            "ghc_campaign_event_lock_resource_set_acquire",
            "ghc_campaign_event_lock_resource_set_release",
        ):
            start = self.gsc.index(function + "(")
            body = self.gsc[start:self.gsc.index("\n}\n", start) + 3]
            self.assertIn("resource_ids.size < 1 || resource_ids.size > 6", body)
            self.assertIn("var_2 <= var_3", body)

    def test_c_host_model_exposes_atomic_set_api(self):
        self.assertIn("ghc_campaign_event_lock_model_resource_set_acquire", self.header)
        self.assertIn("ghc_campaign_event_lock_model_resource_set_release", self.header)
        self.assertIn("ghc_campaign_event_lock_model_resource_set_acquire", self.model)
        self.assertIn("ghc_campaign_event_lock_model_resource_set_release", self.model)

    def test_host_tests_cover_all_or_nothing_acquire_and_release(self):
        self.assertIn("test_resource_set_acquire_is_atomic_on_conflict", self.model_test)
        self.assertIn("test_resource_set_release_is_atomic_on_owner_mismatch", self.model_test)
        self.assertIn("Campaign event-lock model tests: 31/31 PASS", self.model_test)

    def test_atomic_set_commit_loops_follow_validation_loops(self):
        acquire_start = self.gsc.index("ghc_campaign_event_lock_resource_set_acquire(")
        acquire_end = self.gsc.index("\n}\n", acquire_start)
        acquire = self.gsc[acquire_start:acquire_end]
        self.assertLess(acquire.index("resource_owner[var_2] != -1"), acquire.index("resource_owner[var_2] = var_0"))
        release_start = self.gsc.index("ghc_campaign_event_lock_resource_set_release(")
        release_end = self.gsc.index("\n}\n", release_start)
        release = self.gsc[release_start:release_end]
        self.assertLess(release.index("resource_owner[var_2] != var_0"), release.index("resource_owner[var_2] = -1"))


if __name__ == "__main__":
    unittest.main()
