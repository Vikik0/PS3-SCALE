import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.analyze_pad_probe_log import analyze, main
from tools.compare_pad_probe_logs import parse_log


CHECKPOINTS = (0, 5, 10, 15, 20, 25)


def write_log(root: Path, name: str, *, mode="CAMPAIGN", mask=0x03, finished=True):
    path = root / name
    lines = [
        "Ghosts Campaign Co-op Pad Probe v4",
        "READ_ONLY=1",
        f"MODE={mode}",
        "MODE_SOURCE=manual_mode_file",
        "MODE_LABEL_IS_OPERATOR_SELECTED=1",
    ]
    for sample in CHECKPOINTS:
        lines.append(
            f"sample={sample} result=OK max_connect=7 now_connect={mask.bit_count()} "
            f"system_info=0x00000000 port_mask=0x{mask:02x}"
        )
    lines.extend([
        "  port0 status=0x00000001 capability=0x00000011 device_type=0 CONNECTED",
        "  port1 status=0x00000001 capability=0x00000011 device_type=0 CONNECTED",
    ])
    if finished:
        lines.append("Pad probe finished.")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


class SinglePadProbeAnalyzerTests(unittest.TestCase):
    def test_campaign_passes_only_with_complete_provenance_and_simultaneous_ports(self):
        with tempfile.TemporaryDirectory() as temp:
            path = write_log(Path(temp), "campaign.log")
            result = analyze(parse_log(path), "CAMPAIGN")
        self.assertEqual(result["status"], "BOTH_CONTROLLERS_SIMULTANEOUSLY_VISIBLE")
        self.assertTrue(result["passed"])
        self.assertEqual(result["simultaneous_samples"], list(CHECKPOINTS))

    def test_port_one_without_simultaneous_port_zero_does_not_pass(self):
        with tempfile.TemporaryDirectory() as temp:
            path = write_log(Path(temp), "campaign.log", mask=0x02)
            result = analyze(parse_log(path), "CAMPAIGN")
        self.assertEqual(result["status"], "SECOND_CONTROLLER_NOT_VISIBLE_SIMULTANEOUSLY")
        self.assertFalse(result["passed"])

    def test_wrong_mode_label_is_inconclusive(self):
        with tempfile.TemporaryDirectory() as temp:
            path = write_log(Path(temp), "campaign.log", mode="MULTIPLAYER")
            result = analyze(parse_log(path), "CAMPAIGN")
        self.assertEqual(result["status"], "INCONCLUSIVE_MODE_LABEL_MISMATCH")

    def test_error_between_periodic_checkpoints_invalidates_capture(self):
        with tempfile.TemporaryDirectory() as temp:
            path = write_log(Path(temp), "campaign.log")
            with path.open("a", encoding="utf-8") as stream:
                stream.write("sample=1 result=ERROR rc=0x80000001\n")
            result = analyze(parse_log(path), "CAMPAIGN")
        self.assertEqual(result["error_count"], 1)
        self.assertEqual(result["status"], "INCONCLUSIVE_INCOMPLETE_CAPTURE")

    def test_missing_completion_marker_does_not_pass(self):
        with tempfile.TemporaryDirectory() as temp:
            path = write_log(Path(temp), "campaign.log", finished=False)
            result = analyze(parse_log(path), "CAMPAIGN")
        self.assertFalse(result["passed"])
        self.assertEqual(result["status"], "INCONCLUSIVE_INCOMPLETE_CAPTURE")

    def test_cli_returns_nonzero_for_a_failed_single_mode_capture(self):
        with tempfile.TemporaryDirectory() as temp:
            path = write_log(Path(temp), "campaign.log", mask=0x01)
            with patch("sys.stdout", new_callable=io.StringIO):
                status = main([str(path), "--mode", "CAMPAIGN", "--json"])
        self.assertEqual(status, 1)

    def test_cli_returns_zero_for_a_valid_single_mode_capture(self):
        with tempfile.TemporaryDirectory() as temp:
            path = write_log(Path(temp), "campaign.log")
            with patch("sys.stdout", new_callable=io.StringIO):
                status = main([str(path), "--mode", "CAMPAIGN", "--json"])
        self.assertEqual(status, 0)


if __name__ == "__main__":
    unittest.main()
