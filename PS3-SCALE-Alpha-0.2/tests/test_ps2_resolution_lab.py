import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from ps2_resolution_lab import plan, geometry, compare, VRAM_BYTES

def snapshot(w, h, stride=None, **extra):
    frame = ((stride or ((w + 63) // 64) * 64) // 64) << 16
    scissor = ((w - 1) << 16) | ((h - 1) << 48)
    return dict(serial="TEST_000.00", elf_sha256="a" * 64, scene="scene-1",
                capture_source="synthetic", context=1, frame=hex(frame),
                scissor=hex(scissor), **extra)

class LabTest(unittest.TestCase):
    def test_page_alignment(self):
        p = plan(513, 449, 1)
        self.assertEqual(p["stride_pixels"], 576)
        self.assertEqual(p["color_buffer_bytes"], 9 * 15 * 8192)
        self.assertEqual(p["depth_buffer_bytes"], p["color_buffer_bytes"])
        self.assertEqual(p["total_bytes"] + p["free_bytes"], VRAM_BYTES)
        self.assertFalse(p["validated_on_hardware"])

    def test_24bit_storage(self):
        self.assertEqual(plan(512, 448, 1, "24", "24")["total_bytes"],
                         plan(512, 448, 1)["total_bytes"])

    def test_16bit_pages(self):
        self.assertEqual(plan(512, 448, 1, "16", "16")["color_buffer_bytes"],
                         8 * 7 * 8192)

    def test_budget(self):
        p = plan(640, 448, 2)
        self.assertEqual(p["status"], "exceeds_budget")
        self.assertNotIn("proposed_registers", p)

    def test_custom_target(self):
        p = plan(512, 448, 1, target=(640, 448))
        self.assertEqual(p["status"], "fits_budget")
        self.assertAlmostEqual(p["pixel_multiplier"], 1.25)
        self.assertIsNone(p["scale"])

    def test_register_limit(self):
        self.assertEqual(plan(640, 480, 4)["status"], "register_limit")

    def test_register_roundtrip(self):
        p = plan(320, 224, 2)
        self.assertEqual(p["status"], "fits_budget")
        r = p["proposed_registers"]
        g = geometry({"frame": r["FRAME"][0], "scissor": r["SCISSOR"]})
        self.assertEqual((g["clip_width"], g["clip_height"]), (640, 448))
        self.assertEqual(int(r["FRAME"][1], 16) & 511,
                         p["color_buffer_bytes"] // 8192)
        self.assertEqual(int(r["ZBUF"], 16) & 511,
                         p["color_buffer_bytes"] * 2 // 8192)

    def test_compare_no_false_claim(self):
        out = compare(snapshot(320, 224), snapshot(640, 448))
        self.assertEqual(out["clip_area_ratio"], 4.0)
        self.assertEqual(out["status"], "larger_clip_unverified")
        self.assertFalse(out["true_internal_resolution_verified"])

    def test_stride_only(self):
        out = compare(snapshot(320, 224), snapshot(320, 224, stride=640))
        self.assertEqual(out["status"], "no_larger_clip")

    def test_capture_identity(self):
        a, b = snapshot(320, 224), snapshot(640, 448)
        for field, value in (("scene", "other"), ("context", 2),
                             ("elf_sha256", "b" * 64), ("serial", "other")):
            with self.subTest(field=field), self.assertRaises(ValueError):
                compare(a, dict(b, **{field: value}))

    def test_invalid_register(self):
        with self.assertRaises(ValueError):
            geometry(snapshot(640, 448, stride=320))
        with self.assertRaises(ValueError):
            geometry({"frame": "0x0", "scissor": "0x0"})

    def test_invalid_arguments(self):
        for args in [(0, 480, 1), (640, 480, 9), (True, 480, 1)]:
            with self.assertRaises(ValueError):
                plan(*args)

if __name__ == "__main__":
    unittest.main()
