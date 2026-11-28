import json
import tempfile
import unittest
from pathlib import Path

from tools.ps3mapi.build_behavior_samples import build_behavior_capture
from tools.compare_pad_input_probe_logs import _normalize_axis
from tools.ps3mapi.validate_campaign_player_pair_capture import validate_capture


def make_capture() -> dict:
    def player(index: int, primary: bool) -> dict:
        entity = f"entity-{index}"
        base = 0x10000 + index * 0x1000
        return {
            "entity_id": entity,
            "local_client_index": index,
            "controller_port": index,
            "is_splitscreen_player": True,
            "is_primary": primary,
            "gentity_address": f"0x{base:08x}",
            "gclient_address": f"0x{base + 0x100:08x}",
            "player_state_address": f"0x{base + 0x200:08x}",
            "camera_state_address": f"0x{base + 0x300:08x}",
            "hud_state_address": f"0x{base + 0x400:08x}",
            "camera_owner_entity_id": entity,
            "hud_owner_entity_id": entity,
        }

    observations = []
    for index in range(5):
        observations.append({
            "timestamp_ms": index * 250,
            "split_screen": True,
            "player_array_count": 2,
            "level_player_entity_id": "entity-0",
            "playengineeffects_entity_id": "entity-1",
            "players": [player(0, True), player(1, False)],
        })
    return {
        "schema_version": 1,
        "capture_id": "binder-unit-test",
        "title_id": "BLUS31270",
        "title_update": "01.16",
        "mode": "CAMPAIGN",
        "evidence_source": "synthetic-unit-test",
        "campaign_self_sha256": "a" * 64,
        "observations": observations,
    }


def make_measurements(*, include_camera_hud: bool = False) -> dict:
    def player(index: int, active_port: int) -> dict:
        entity = f"entity-{index}"
        record = {
            "entity_id": entity,
            "local_client_index": index,
            "camera_owner_entity_id": entity,
            "camera_local_client_index": index,
            "hud_owner_entity_id": entity,
            "hud_local_client_index": index,
            "viewport": {"x": index * 960, "y": 0, "width": 960, "height": 1080},
        }
        if include_camera_hud:
            before = [float(index * 10), 0.0, 0.0]
            visible = index == active_port
            record.update({
                "camera_origin_before": before,
                "camera_origin_after": [before[0] + (1.0 if index == active_port else 0.0), 0.0, 0.0],
                "hud_prompt_owner_entity_id": entity,
                "hud_prompt_local_client_index": index,
                "hud_prompt_visible": visible,
                "hud_prompt_id": f"prompt-{index}" if visible else None,
            })
        return record

    return {
        "schema_version": 1,
        "mode": "CAMPAIGN",
        "sample_period_ms": 1000,
        "measurement_source": "Synthetic test fixture; not real PS3 data",
        "measurements": [
            {
                "sample": 10,
                "controller_port": 0,
                "usercmd_source": "PS3MAPI",
                "input_forwardmove": 100,
                "input_rightmove": 0,
                "controlled_entity_id": "entity-0",
                "other_entity_id": "entity-1",
                "controlled_origin_before": [0.0, 0.0, 0.0],
                "controlled_origin_after": [1.0, 0.0, 0.0],
                "other_origin_before": [10.0, 0.0, 0.0],
                "other_origin_after": [10.0, 0.0, 0.0],
                "players": [player(0, 0), player(1, 0)],
            },
            {
                "sample": 20,
                "controller_port": 1,
                "usercmd_source": "PS3MAPI",
                "input_forwardmove": -100,
                "input_rightmove": 0,
                "controlled_entity_id": "entity-1",
                "other_entity_id": "entity-0",
                "controlled_origin_before": [10.0, 0.0, 0.0],
                "controlled_origin_after": [11.0, 0.0, 0.0],
                "other_origin_before": [0.0, 0.0, 0.0],
                "other_origin_after": [0.0, 0.0, 0.0],
                "players": [player(0, 1), player(1, 1)],
            },
        ],
    }


def write_probe_log(path: Path, *, mode: str = "CAMPAIGN", both_active_sample=None):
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
    for sample in range(30):
        lines.append(
            f"sample={sample} result=OK connected_mask=0x00000003 connected_count=2 "
            "read_error_mask=0x00000000 valid_mask=0x00000003 frame_connected_mask=0x00000003"
        )
        for port in (0, 1):
            left_y = 128
            if (sample == 10 and port == 0) or (sample == 20 and port == 1) or both_active_sample == sample:
                left_y = 0 if port == 0 else 255
            norm_y = _normalize_axis(left_y)
            lines.append(
                f"  sample={sample} port={port} connected=1 read_error=0 "
                "digital1=0x00000000 digital2=0x00000000 buttons=0x00000000 "
                "pressed=0x00000000 released=0x00000000 "
                f"left_x=128 left_y={left_y} right_x=128 right_y=128 "
                f"norm_left_x=0 norm_left_y={norm_y} norm_right_x=0 norm_right_y=0 "
                "l2_pressure=0 r2_pressure=0"
            )
    lines.append("Pad input probe finished.")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


class BuildBehaviorSamplesTests(unittest.TestCase):
    def _build(self, temp: str, *, mode: str = "CAMPAIGN", measurements=None, both_active_sample=None):
        root = Path(temp)
        log = root / "input.log"
        write_probe_log(log, mode=mode, both_active_sample=both_active_sample)
        data = make_measurements() if measurements is None else measurements
        measurement_path = root / "measurements.json"
        measurement_path.write_text(json.dumps(data), encoding="utf-8")
        return build_behavior_capture(make_capture(), log, data, measurement_path)

    def test_binds_measured_behavior_to_unique_probe_samples(self):
        with tempfile.TemporaryDirectory() as temp:
            capture, summary = self._build(temp)
        self.assertEqual(summary["status"], "PASS_BEHAVIORAL_EVIDENCE_VALIDATION")
        self.assertEqual(summary["sample_indices"], [10, 20])
        self.assertEqual(summary["controller_ports_tested"], [0, 1])
        self.assertEqual(capture["behavior_samples"][0]["timestamp_ms"], 10000)
        self.assertEqual(capture["behavior_samples"][1]["timestamp_ms"], 20000)
        self.assertEqual(capture["behavior_input_binding"]["status"], "PASS_INPUT_PROBE_CORRELATION")
        self.assertEqual(len(capture["behavior_input_binding"]["input_probe_sha256"]), 64)
        validation = validate_capture(capture)
        self.assertFalse(validation["native_campaign_player_two_proven"])
        self.assertEqual(validation["player_two_evidence_status"], "BEHAVIORAL_EVIDENCE_UNAUTHENTICATED")

    def test_rejects_non_campaign_input_log(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaisesRegex(ValueError, "completed, read-only v1 Campaign log"):
                self._build(temp, mode="MULTIPLAYER")

    def test_rejects_other_controller_activity_during_isolation(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaisesRegex(ValueError, "is not neutral"):
                self._build(temp, both_active_sample=10)

    def test_rejects_zero_usercmd_movement(self):
        with tempfile.TemporaryDirectory() as temp:
            measurements = make_measurements()
            measurements["measurements"][0]["input_forwardmove"] = 0
            with self.assertRaisesRegex(ValueError, "no measured user-command movement"):
                self._build(temp, measurements=measurements)

    def test_rejects_duplicate_probe_sample_index(self):
        with tempfile.TemporaryDirectory() as temp:
            measurements = make_measurements()
            measurements["measurements"][1]["sample"] = 10
            with self.assertRaisesRegex(ValueError, "reused"):
                self._build(temp, measurements=measurements)

    def test_rejects_wrong_native_entity_mapping(self):
        with tempfile.TemporaryDirectory() as temp:
            measurements = make_measurements()
            measurements["measurements"][0]["controlled_entity_id"] = "entity-1"
            with self.assertRaisesRegex(ValueError, "must control mapped entity"):
                self._build(temp, measurements=measurements)

    def test_rejects_incomplete_probe_log(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            log = root / "input.log"
            write_probe_log(log)
            log.write_text("\n".join(log.read_text().splitlines()[:-2]) + "\n", encoding="utf-8")
            measurements = make_measurements()
            measurement_path = root / "measurements.json"
            measurement_path.write_text(json.dumps(measurements), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "completed, read-only v1 Campaign log"):
                build_behavior_capture(make_capture(), log, measurements, measurement_path)

    def test_rejects_measurement_source_placeholder(self):
        with tempfile.TemporaryDirectory() as temp:
            measurements = make_measurements()
            measurements["measurement_source"] = "REPLACE_ME"
            with self.assertRaisesRegex(ValueError, "must describe the actual"):
                self._build(temp, measurements=measurements)


    def test_phase124_strict_gate_rejects_missing_camera_hud_measurements(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            log = root / "input.log"
            write_probe_log(log)
            measurements = make_measurements()
            measurement_path = root / "measurements.json"
            measurement_path.write_text(json.dumps(measurements), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Phase 124 camera/HUD runtime validation failed"):
                build_behavior_capture(
                    make_capture(), log, measurements, measurement_path,
                    require_camera_hud_runtime=True,
                )

    def test_phase124_strict_gate_accepts_isolated_camera_and_hud_measurements(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            log = root / "input.log"
            write_probe_log(log)
            measurements = make_measurements(include_camera_hud=True)
            measurement_path = root / "measurements.json"
            measurement_path.write_text(json.dumps(measurements), encoding="utf-8")
            capture, summary = build_behavior_capture(
                make_capture(), log, measurements, measurement_path,
                require_camera_hud_runtime=True,
            )
        self.assertTrue(summary["camera_hud_runtime_behavior_validated"])
        self.assertTrue(summary["independent_camera_motion_validated"])
        self.assertTrue(summary["independent_hud_prompt_behavior_validated"])
        self.assertFalse(validate_capture(capture)["native_campaign_player_two_proven"])


if __name__ == "__main__":
    unittest.main()
