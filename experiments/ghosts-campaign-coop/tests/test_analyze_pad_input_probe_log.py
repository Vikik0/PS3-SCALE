import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.analyze_pad_input_probe_log import analyze, main
from tools.compare_pad_input_probe_logs import parse_log


def write_log(root: Path, filename: str, mode: str, *, distinct=True, active=True, connected=True, finished=True):
    path = root / filename
    lines = [
        "Ghosts DualShock Input Probe v1", f"MODE={mode}", "READ_ONLY=1",
        "MODE_SOURCE=manual_mode_file", "MODE_LABEL_IS_OPERATOR_SELECTED=1",
        "CALLS=cellPadGetInfo2,cellPadGetData", "NO_CELL_PAD_INIT_END=1",
        "NO_GAME_MEMORY_WRITES=1", "NO_HOOKS=1",
    ]
    previous = {"0": 0, "1": 0}
    for sample in range(30):
        mask = 0x03 if connected else 0x01
        lines.append(
            f"sample={sample} result=OK connected_mask=0x{mask:08x} connected_count={2 if connected else 1} "
            f"read_error_mask=0x00000000 valid_mask=0x00000003 frame_connected_mask=0x{mask:08x}"
        )
        p0_buttons = 0x00000200 if active else 0
        p1_buttons = (0x00000400 if distinct else p0_buttons) if active else 0
        if sample < 4:
            p0_buttons = 0
            p1_buttons = 0
        if not connected:
            p1_buttons = 0
        p0_digital2 = 0x40 if p0_buttons & 0x00000200 else 0
        p1_digital2 = 0x20 if p1_buttons & 0x00000400 else 0x40 if p1_buttons & 0x00000200 else 0
        p0_pressed = p0_buttons & ~previous["0"]
        p0_released = previous["0"] & ~p0_buttons
        p1_pressed = p1_buttons & ~previous["1"]
        p1_released = previous["1"] & ~p1_buttons
        previous["0"] = p0_buttons
        previous["1"] = p1_buttons
        lines.append(
            f"  sample={sample} port=0 connected=1 read_error=0 "
            f"digital1=0x00000000 digital2=0x{p0_digital2:04x} buttons=0x{p0_buttons:08x} "
            f"pressed=0x{p0_pressed:08x} released=0x{p0_released:08x} "
            "left_x=128 left_y=128 right_x=128 right_y=128 "
            "norm_left_x=0 norm_left_y=0 norm_right_x=0 norm_right_y=0 l2_pressure=0 r2_pressure=0"
        )
        lines.append(
            f"  sample={sample} port=1 connected={1 if connected else 0} read_error=0 "
            f"digital1=0x00000000 digital2=0x{p1_digital2:04x} buttons=0x{p1_buttons:08x} "
            f"pressed=0x{p1_pressed:08x} released=0x{p1_released:08x} "
            f"left_x={128 if connected else 0} left_y={128 if connected else 0} "
            "right_x=128 right_y=128 norm_left_x=0 norm_left_y=0 norm_right_x=0 norm_right_y=0 "
            "l2_pressure=0 r2_pressure=0"
        )
    if finished:
        lines.append("Pad input probe finished.")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


class SingleInputProbeAnalyzerTests(unittest.TestCase):
    def test_campaign_passes_with_complete_independent_button_samples(self):
        with tempfile.TemporaryDirectory() as temp:
            result = analyze(parse_log(write_log(Path(temp), "campaign.log", "CAMPAIGN")), "CAMPAIGN")
        self.assertEqual(result["status"], "INDEPENDENT_PORT_INPUT_OBSERVED")
        self.assertTrue(result["passed"])
        self.assertEqual(result["independent_button_samples"], list(range(4, 30)))

    def test_same_buttons_on_both_ports_do_not_prove_independent_input(self):
        with tempfile.TemporaryDirectory() as temp:
            result = analyze(parse_log(write_log(Path(temp), "campaign.log", "CAMPAIGN", distinct=False)), "CAMPAIGN")
        self.assertEqual(result["status"], "INDEPENDENT_INPUT_NOT_PROVEN_SIMULTANEOUSLY")
        self.assertFalse(result["passed"])

    def test_missing_button_activity_does_not_pass(self):
        with tempfile.TemporaryDirectory() as temp:
            result = analyze(parse_log(write_log(Path(temp), "campaign.log", "CAMPAIGN", active=False)), "CAMPAIGN")
        self.assertEqual(result["status"], "BUTTON_ACTIVITY_MISSING_ON_ONE_OR_BOTH_PORTS")

    def test_wrong_mode_label_is_inconclusive(self):
        with tempfile.TemporaryDirectory() as temp:
            result = analyze(parse_log(write_log(Path(temp), "campaign.log", "MULTIPLAYER")), "CAMPAIGN")
        self.assertEqual(result["status"], "INCONCLUSIVE_MODE_LABEL_MISMATCH")

    def test_missing_completion_marker_does_not_pass(self):
        with tempfile.TemporaryDirectory() as temp:
            result = analyze(parse_log(write_log(Path(temp), "campaign.log", "CAMPAIGN", finished=False)), "CAMPAIGN")
        self.assertEqual(result["status"], "INCONCLUSIVE_INCOMPLETE_OR_UNVERIFIED_INPUT_CAPTURE")

    def test_cli_returns_nonzero_for_unproven_independent_input(self):
        with tempfile.TemporaryDirectory() as temp:
            path = write_log(Path(temp), "campaign.log", "CAMPAIGN", distinct=False)
            with patch("sys.stdout", new_callable=io.StringIO):
                status = main([str(path), "--mode", "CAMPAIGN", "--json"])
        self.assertEqual(status, 1)

    def test_cli_returns_zero_for_valid_independent_input(self):
        with tempfile.TemporaryDirectory() as temp:
            path = write_log(Path(temp), "campaign.log", "CAMPAIGN")
            with patch("sys.stdout", new_callable=io.StringIO):
                status = main([str(path), "--mode", "CAMPAIGN", "--json"])
        self.assertEqual(status, 0)


if __name__ == "__main__":
    unittest.main()
