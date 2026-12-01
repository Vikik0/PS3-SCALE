import hashlib
import json
import tempfile
import unittest
import uuid
from pathlib import Path

from tools.ps3mapi.build_runtime_evidence_bundle import build_runtime_evidence_bundle


class RuntimeEvidenceBundleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.session_id = str(uuid.uuid4())
        self.campaign_self = self.root / "default.self"
        self.multiplayer_self = self.root / "default_mp.self"
        self.campaign_self.write_bytes(b"campaign-self")
        self.multiplayer_self.write_bytes(b"multiplayer-self")
        self.campaign_dumps = self.root / "campaign-dumps"
        self.multiplayer_dumps = self.root / "multiplayer-dumps"
        self.campaign_dumps.mkdir()
        self.multiplayer_dumps.mkdir()
        (self.campaign_dumps / "GHOSTS_TU116_CAMPAIGN_SEG0.bin").write_bytes(b"campaign-seg0")
        (self.campaign_dumps / "GHOSTS_TU116_CAMPAIGN_SEG1.bin").write_bytes(b"campaign-seg1")
        (self.multiplayer_dumps / "GHOSTS_TU116_MULTIPLAYER_SEG0.bin").write_bytes(b"multiplayer-seg0")
        (self.multiplayer_dumps / "GHOSTS_TU116_MULTIPLAYER_SEG1.bin").write_bytes(b"multiplayer-seg1")
        self.campaign_pad = self.write_pad_log("ghosts_campaign_pad_probe.log", "CAMPAIGN")
        self.multiplayer_pad = self.write_pad_log("ghosts_multiplayer_pad_probe.log", "MULTIPLAYER")
        self.campaign_input = self.write_input_log("ghosts_campaign_pad_input_probe.log", "CAMPAIGN")
        self.multiplayer_input = self.write_input_log("ghosts_multiplayer_pad_input_probe.log", "MULTIPLAYER")
        self.campaign_metadata = self.write_metadata("campaign_capture_metadata.txt", "CAMPAIGN", 1234, "default.self", "2026-12-01 10:00:00")
        self.multiplayer_metadata = self.write_metadata("multiplayer_capture_metadata.txt", "MULTIPLAYER", 2345, "default_mp.self", "2026-12-01 10:30:00")
        self.output = self.root / "bundle.json"

    def tearDown(self):
        self.temp.cleanup()

    def write_metadata(self, filename, mode, pid, process, timestamp, session_id=None):
        path = self.root / filename
        path.write_text("\n".join((
            "profile_title_id=BLUS31270",
            "profile_app_ver=01.16",
            f"capture_session_id={session_id or self.session_id}",
            f"operator_selected_mode={mode}",
            f"capture_date_local={timestamp}",
            f"ps3mapi_current_pid={pid}",
            f"ps3mapi_process_name_verbatim={process}",
            f"pad_probe_log_filename=ghosts_{mode.lower()}_pad_probe.log",
            f"pad_input_probe_log_filename=ghosts_{mode.lower()}_pad_input_probe.log",
            f"segment0_filename=GHOSTS_TU116_{mode}_SEG0.bin",
            f"segment1_filename=GHOSTS_TU116_{mode}_SEG1.bin",
            "notes=synthetic fixture only",
        )) + "\n", encoding="utf-8")
        return path

    def write_pad_log(self, filename, mode, *, complete=True):
        path = self.root / filename
        lines = [
            "Ghosts Campaign Co-op Pad Probe v4",
            "READ_ONLY=1",
            f"MODE={mode}",
            "MODE_SOURCE=manual_mode_file",
            "MODE_LABEL_IS_OPERATOR_SELECTED=1",
        ]
        for sample in (0, 5, 10, 15, 20, 25):
            lines.append(
                f"sample={sample} result=OK max_connect=7 now_connect=2 "
                "system_info=0x00000000 port_mask=0x03"
            )
        lines.extend((
            "port0 status=0x00000001 capability=0x00000011 device_type=0 CONNECTED",
            "port1 status=0x00000001 capability=0x00000011 device_type=0 CONNECTED",
        ))
        if complete:
            lines.append("Pad probe finished.")
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return path

    def write_input_log(self, filename, mode, *, complete=True):
        path = self.root / filename
        lines = [
            "Ghosts DualShock Input Probe v1",
            f"MODE={mode}",
            "READ_ONLY=1",
            "MODE_SOURCE=manual_mode_file",
            "MODE_LABEL_IS_OPERATOR_SELECTED=1",
            "CALLS=cellPadGetInfo2,cellPadGetData",
            "NO_CELL_PAD_INIT_END=1",
            "NO_GAME_MEMORY_WRITES=1",
            "NO_HOOKS=1",
        ]
        previous = {"0": 0, "1": 0}
        for sample in range(30):
            lines.append(
                f"sample={sample} result=OK connected_mask=0x00000003 connected_count=2 "
                "read_error_mask=0x00000000 valid_mask=0x00000003 frame_connected_mask=0x00000003"
            )
            for port, buttons, digital2 in (
                (0, 0x00000200 if sample >= 4 else 0, 0x40 if sample >= 4 else 0),
                (1, 0x00000400 if sample >= 4 else 0, 0x20 if sample >= 4 else 0),
            ):
                pressed = buttons & ~previous[str(port)]
                released = previous[str(port)] & ~buttons
                previous[str(port)] = buttons
                lines.append(
                    f"  sample={sample} port={port} connected=1 read_error=0 "
                    f"digital1=0x00000000 digital2=0x{digital2:04x} "
                    f"buttons=0x{buttons:08x} pressed=0x{pressed:08x} released=0x{released:08x} "
                    "left_x=128 left_y=128 right_x=128 right_y=128 "
                    "norm_left_x=0 norm_left_y=0 norm_right_x=0 norm_right_y=0 "
                    "l2_pressure=0 r2_pressure=0"
                )
        if complete:
            lines.append("Pad input probe finished.")
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return path

    def build(self, **overrides):
        values = {
            "campaign_self": self.campaign_self,
            "campaign_dumps": self.campaign_dumps,
            "multiplayer_self": self.multiplayer_self,
            "multiplayer_dumps": self.multiplayer_dumps,
            "campaign_metadata": self.campaign_metadata,
            "multiplayer_metadata": self.multiplayer_metadata,
            "campaign_pad_log": self.campaign_pad,
            "multiplayer_pad_log": self.multiplayer_pad,
            "campaign_input_log": self.campaign_input,
            "multiplayer_input_log": self.multiplayer_input,
            "output": self.output,
        }
        values.update(overrides)
        return build_runtime_evidence_bundle(**values)

    def test_complete_cross_mode_session_builds_hash_indexed_bundle(self):
        result = self.build()
        self.assertEqual(result["status"], "PASS_SESSION_BUNDLE_INTEGRITY")
        self.assertEqual(result["bundle_id"], self.session_id)
        self.assertEqual(result["session"]["absolute_capture_time_delta_minutes"], 30)
        self.assertEqual(result["pad_probe_comparison"]["status"], "BOTH_CONTROLLERS_SIMULTANEOUSLY_VISIBLE_IN_BOTH")
        self.assertEqual(result["input_probe_comparison"]["status"], "INDEPENDENT_PORT_INPUT_OBSERVED_IN_BOTH_MODES")
        self.assertFalse(result["runtime_gate"]["native_campaign_player_two_proven"])
        self.assertEqual(result["runtime_gate"]["player_two"], "NOT_PROVEN")
        self.assertEqual(len(result["artifacts"]), 12)
        self.assertTrue(self.output.is_file())
        saved = json.loads(self.output.read_text(encoding="utf-8"))
        self.assertEqual(saved, result)
        campaign_self_record = next(item for item in result["artifacts"] if item["kind"] == "campaign_default_self")
        self.assertEqual(campaign_self_record["sha256"], hashlib.sha256(b"campaign-self").hexdigest())

    def test_campaign_and_multiplayer_must_share_uuid_v4(self):
        self.write_metadata(
            "multiplayer_capture_metadata.txt", "MULTIPLAYER", 2345, "default_mp.self",
            "2026-12-01 10:30:00", session_id=str(uuid.uuid4()),
        )
        with self.assertRaisesRegex(ValueError, "capture_session_id values do not match"):
            self.build()

    def test_capture_time_window_is_enforced(self):
        self.write_metadata(
            "multiplayer_capture_metadata.txt", "MULTIPLAYER", 2345, "default_mp.self",
            "2026-12-03 10:00:00",
        )
        with self.assertRaisesRegex(ValueError, "exceed the allowed session time window"):
            self.build()

    def test_non_uuid_or_non_v4_session_ids_are_rejected(self):
        self.write_metadata(
            "campaign_capture_metadata.txt", "CAMPAIGN", 1234, "default.self",
            "2026-12-01 10:00:00", session_id="not-a-uuid",
        )
        with self.assertRaisesRegex(ValueError, "canonical UUID v4"):
            self.build()

    def test_incomplete_pad_probe_is_rejected(self):
        self.write_pad_log("ghosts_campaign_pad_probe.log", "CAMPAIGN", complete=False)
        with self.assertRaisesRegex(ValueError, "Pad Probe log is incomplete"):
            self.build()

    def test_incomplete_dualshock_input_probe_is_rejected(self):
        self.write_input_log("ghosts_campaign_pad_input_probe.log", "CAMPAIGN", complete=False)
        with self.assertRaisesRegex(ValueError, "complete, read-only v1 CAMPAIGN"):
            self.build()

    def test_output_cannot_overwrite_an_input_artifact(self):
        with self.assertRaisesRegex(ValueError, "different from every input artifact"):
            self.build(output=self.campaign_self)

    def test_existing_output_is_preserved_without_explicit_overwrite(self):
        self.output.write_text("keep-me", encoding="utf-8")
        with self.assertRaises(FileExistsError):
            self.build()
        self.assertEqual(self.output.read_text(encoding="utf-8"), "keep-me")


if __name__ == "__main__":
    unittest.main()
